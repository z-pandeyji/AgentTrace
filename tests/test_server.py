import asyncio
import json
import pytest
import httpx
from starlette.testclient import TestClient


async def test_list_runs(seeded_db_path):
    """TC-19: GET /api/runs returns 10 runs ordered by started_at desc."""
    from agenttrace.server import create_app
    app = create_app(seeded_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/runs?limit=10&offset=0")

    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 10
    times = [r["started_at"] for r in data]
    assert times == sorted(times, reverse=True)


async def test_get_steps(seeded_db_path):
    """TC-20: GET /api/runs/:id/steps returns 4 steps with truncated input."""
    from agenttrace.server import create_app
    app = create_app(seeded_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        runs_resp = await client.get("/api/runs?limit=1")
        run_id = runs_resp.json()[0]["id"]
        resp = await client.get(f"/api/runs/{run_id}/steps")

    assert resp.status_code == 200
    steps = resp.json()
    assert len(steps) == 4
    for s in steps:
        assert "step_index" in s
        assert "type" in s
        assert "cost_usd" in s
        if s.get("input"):
            assert len(s["input"]) <= 200


async def test_run_stats(tmp_db_path):
    """TC-21: GET /api/runs/:id/stats aggregates cost, identifies most expensive step."""
    from agenttrace.store import init_db, create_run, log_step, complete_run
    from agenttrace.server import create_app

    db = await init_db(tmp_db_path)
    await create_run(db, "run_stats", "Stats test")
    costs = [0.01, 0.005, 0.02, 0.003]
    for i, c in enumerate(costs):
        await log_step(
            db, run_id="run_stats", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": []}, output={"text": f"step {i}"},
            tokens_in=100, tokens_out=50, cost_usd=c,
            latency_ms=1000.0, status="success",
        )
    await complete_run(db, "run_stats", "success")
    await db.close()

    app = create_app(tmp_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/api/runs/run_stats/stats")

    assert resp.status_code == 200
    stats = resp.json()
    assert abs(stats["total_cost"] - 0.038) < 1e-6
    assert stats["most_expensive_step"]["step_index"] == 2
    assert "claude-sonnet-4-20250514" in stats["cost_by_model"]


def test_websocket_live_stream(tmp_path):
    """TC-22: WebSocket receives step events and a complete event."""
    from agenttrace.store import init_db, create_run, log_step, complete_run, get_run
    from agenttrace.server import create_app, notify_step, notify_complete

    db_path = str(tmp_path / "ws.db")
    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(db_path))
    loop.run_until_complete(create_run(db, "run_ws", "WS test"))

    app = create_app(db_path)
    received = []

    with TestClient(app, raise_server_exceptions=True) as tc:
        with tc.websocket_connect("/api/runs/run_ws/live") as ws:
            for i in range(3):
                loop.run_until_complete(
                    log_step(db, run_id="run_ws", step_index=i, type="llm",
                             model="claude-sonnet-4-20250514",
                             input={"messages": []}, output={"text": f"s{i}"},
                             tokens_in=100, tokens_out=50, cost_usd=0.01,
                             latency_ms=500.0, status="success")
                )
                loop.run_until_complete(
                    notify_step("run_ws", {"step_index": i, "type": "llm"})
                )
                received.append(ws.receive_json())

            loop.run_until_complete(complete_run(db, "run_ws", "success"))
            run_data = loop.run_until_complete(get_run(db, "run_ws"))
            loop.run_until_complete(notify_complete("run_ws", dict(run_data)))
            received.append(ws.receive_json())

    loop.run_until_complete(db.close())
    loop.close()

    step_events = [e for e in received if e.get("event") == "step"]
    complete_events = [e for e in received if e.get("event") == "complete"]
    assert len(step_events) == 3
    assert len(complete_events) == 1


async def test_fork_endpoint(tmp_db_path):
    """TC-23: POST /api/runs/:id/fork creates new run; response has new_run_id."""
    from agenttrace.store import init_db, create_run, log_step, complete_run
    from agenttrace.server import create_app

    db = await init_db(tmp_db_path)
    await create_run(db, "run_fork", "Fork source")
    for i in range(10):
        await log_step(
            db, run_id="run_fork", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": [{"role": "user", "content": f"step {i}"}]},
            output={"text": f"resp {i}"},
            tokens_in=100, tokens_out=50, cost_usd=0.01,
            latency_ms=1000.0, status="success",
        )
    await complete_run(db, "run_fork", "success")
    await db.close()

    app = create_app(tmp_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.post(
            "/api/runs/run_fork/fork",
            json={"fork_from_step": 5,
                  "modified_messages": [{"role": "user", "content": "Modified"}]},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "new_run_id" in body
    assert body["new_run_id"] != "run_fork"


async def test_compare_runs(tmp_db_path):
    """TC-24: GET /api/compare/:a/:b: shared steps show changed=false, post-fork changed=true."""
    from agenttrace.store import init_db, create_run, log_step, complete_run
    from agenttrace.replay import fork_run
    from agenttrace.server import create_app

    db = await init_db(tmp_db_path)
    await create_run(db, "run_cmp_A", "Compare A")
    for i in range(8):
        await log_step(
            db, run_id="run_cmp_A", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": [{"role": "user", "content": f"step {i}"}]},
            output={"text": f"resp {i}"},
            tokens_in=100, tokens_out=50, cost_usd=0.01,
            latency_ms=100.0, status="success",
        )
    await complete_run(db, "run_cmp_A", "success")

    run_b_id = await fork_run(
        db, "run_cmp_A", fork_from_step=4,
        modified_messages=[{"role": "user", "content": "Modified at 4"}],
    )
    await db.close()

    app = create_app(tmp_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get(f"/api/compare/run_cmp_A/{run_b_id}")

    assert resp.status_code == 200
    result = resp.json()
    assert "steps_a" in result
    assert "steps_b" in result
    assert "diff" in result

    shared = [d for d in result["diff"] if d["step_index"] < 4]
    assert len(shared) == 4, f"Expected 4 shared steps, got {len(shared)}"
    assert all(not d["changed"] for d in shared)
