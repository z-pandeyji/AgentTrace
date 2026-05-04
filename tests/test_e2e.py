import json
import pytest
from unittest.mock import MagicMock


async def test_full_lifecycle(tmp_db_path, monkeypatch):
    """TC-25: Trace → view → fork → compare full cycle."""
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run, complete_run
    from agenttrace.server import create_app

    db = await init_db(tmp_db_path)
    cap.setup(tmp_db_path)
    cap.patch_anthropic()

    call_count = [0]

    def mock_create(*a, **kw):
        call_count[0] += 1
        resp = MagicMock()
        resp.model = "claude-sonnet-4-20250514"
        if call_count[0] == 5:
            raise anthropic.RateLimitError(
                "Rate limited",
                response=MagicMock(status_code=429),
                body={"error": {"type": "rate_limit_error"}},
            )
        block = MagicMock(type="text", text=f"response {call_count[0]}")
        resp.content = [block]
        resp.usage.input_tokens = 100
        resp.usage.output_tokens = 50
        return resp

    monkeypatch.setattr(cap, "_original_anthropic_create", mock_create)

    run_id = "e2e_run_25"
    await create_run(db, run_id, "E2E TC-25")
    ctx.start_run(run_id)

    import anthropic as _ant
    client = _ant.Anthropic(api_key="sk-ant-test")
    for _ in range(4):
        client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=100,
            messages=[{"role": "user", "content": "step"}],
        )
    try:
        client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=100,
            messages=[{"role": "user", "content": "step 5"}],
        )
    except _ant.RateLimitError:
        pass

    ctx.end_run(run_id)
    await complete_run(db, run_id, "error")
    cap.flush()
    await db.close()

    import httpx
    app = create_app(tmp_db_path)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http:
        runs_resp = await http.get("/api/runs")
        assert runs_resp.status_code == 200
        assert any(r["id"] == run_id for r in runs_resp.json())

        steps_resp = await http.get(f"/api/runs/{run_id}/steps")
        assert steps_resp.status_code == 200
        assert len(steps_resp.json()) == 5

        fork_resp = await http.post(
            f"/api/runs/{run_id}/fork",
            json={"fork_from_step": 4,
                  "modified_messages": [{"role": "user", "content": "retry step 5"}]},
        )
        assert fork_resp.status_code == 200
        new_run_id = fork_resp.json()["new_run_id"]

        cmp_resp = await http.get(f"/api/compare/{run_id}/{new_run_id}")
        assert cmp_resp.status_code == 200
        assert "diff" in cmp_resp.json()

    cap.reset()


async def test_tool_chain_tracing(tmp_db_path, monkeypatch):
    """TC-26: LLM→tool_call→tool_result→LLM chain produces correct 4-step trace."""
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run, complete_run, get_steps, log_step

    db = await init_db(tmp_db_path)
    cap.setup(tmp_db_path)
    cap.patch_anthropic()

    call_num = [0]

    def mock_create(*a, **kw):
        call_num[0] += 1
        resp = MagicMock()
        resp.model = "claude-sonnet-4-20250514"
        resp.usage.input_tokens = 100
        resp.usage.output_tokens = 50
        if call_num[0] == 1:
            tool_block = MagicMock(type="tool_use", name="web_search",
                                   input={"query": "AI"}, id="t1")
            resp.content = [tool_block]
        else:
            text_block = MagicMock(type="text", text="Final answer")
            resp.content = [text_block]
        return resp

    monkeypatch.setattr(cap, "_original_anthropic_create", mock_create)

    run_id = "e2e_tc26"
    await create_run(db, run_id, "Tool chain")
    ctx.start_run(run_id)

    import anthropic as _ant
    client = _ant.Anthropic(api_key="sk-ant-test")

    # Step 0: LLM requests tool; capture also logs step 1 as tool_call
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Search for AI news"}],
    )
    cap.flush()

    existing = await get_steps(db, run_id)
    tool_step = next((s for s in existing if s["type"] == "tool_call"), None)
    tool_step_id = tool_step["id"] if tool_step else None

    # Step 2: log tool_result manually
    await log_step(
        db, run_id=run_id, step_index=len(existing), type="tool_result",
        input={"tool_use_id": "t1", "result": "Here are AI news..."},
        output={"content": "Here are AI news..."},
        tokens_in=0, tokens_out=0, cost_usd=0.0, latency_ms=300.0,
        status="success", parent_step_id=tool_step_id,
    )

    # Step 3: LLM final answer
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Search for AI news"}],
    )
    ctx.end_run(run_id)
    await complete_run(db, run_id, "success")
    cap.flush()

    steps = await get_steps(db, run_id)
    assert len(steps) == 4, f"Expected 4 steps, got {len(steps)}: {[s['type'] for s in steps]}"

    types = [s["type"] for s in steps]
    assert types[0] == "llm"
    assert types[1] == "tool_call"
    assert types[2] == "tool_result"
    assert types[3] == "llm"
    assert steps[1]["parent_step_id"] == steps[0]["id"]

    await db.close()
    cap.reset()
