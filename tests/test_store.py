import asyncio
import pytest


async def test_run_lifecycle(trace_db):
    """TC-11: create→log steps→complete updates totals and ended_at."""
    from agenttrace.store import create_run, log_step, complete_run, get_run

    await create_run(trace_db, "run_011", "Lifecycle test")
    run = await get_run(trace_db, "run_011")
    assert run["status"] == "running"
    assert run["total_steps"] == 0

    for i in range(3):
        await log_step(
            trace_db, run_id="run_011", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": [{"role": "user", "content": f"msg {i}"}]},
            output={"text": f"resp {i}"},
            tokens_in=100, tokens_out=50, cost_usd=0.01,
            latency_ms=1000.0, status="success",
        )

    await complete_run(trace_db, "run_011", "success")
    run = await get_run(trace_db, "run_011")

    assert run["status"] == "success"
    assert run["total_steps"] == 3
    assert abs(run["total_cost_usd"] - 0.03) < 1e-9
    assert run["ended_at"] is not None


async def test_step_ordering(trace_db):
    """TC-12: get_steps returns steps ordered by step_index ascending."""
    from agenttrace.store import create_run, log_step, get_steps

    await create_run(trace_db, "run_012", "Ordering test")
    for i in [9, 3, 7, 1, 5, 0, 8, 2, 6, 4]:
        await log_step(
            trace_db, run_id="run_012", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": []}, output={"text": f"step {i}"},
            tokens_in=10, tokens_out=5, cost_usd=0.001,
            latency_ms=100.0, status="success",
        )

    steps = await get_steps(trace_db, "run_012")
    assert len(steps) == 10
    for idx, step in enumerate(steps):
        assert step["step_index"] == idx


async def test_nested_steps(trace_db):
    """TC-13: tool_call step's parent_step_id links to its LLM step."""
    from agenttrace.store import create_run, log_step, get_steps

    await create_run(trace_db, "run_013", "Nested steps")

    llm_id = await log_step(
        trace_db, run_id="run_013", step_index=3, type="llm",
        model="claude-sonnet-4-20250514",
        input={"messages": [{"role": "user", "content": "Search"}]},
        output={"text": "I will search"},
        tokens_in=100, tokens_out=20, cost_usd=0.001, latency_ms=500.0,
        status="success",
    )
    await log_step(
        trace_db, run_id="run_013", step_index=4, type="tool_call",
        input={"tool_name": "web_search", "tool_input": {"query": "AI news"}},
        output=None,
        tokens_in=0, tokens_out=0, cost_usd=0.0, latency_ms=800.0,
        status="success", parent_step_id=llm_id,
    )

    steps = await get_steps(trace_db, "run_013")
    tool_steps = [s for s in steps if s["type"] == "tool_call"]
    assert len(tool_steps) == 1
    assert tool_steps[0]["parent_step_id"] == llm_id


async def test_concurrent_read_write(trace_db):
    """TC-14: WAL mode allows reads during concurrent writes, no SQLITE_BUSY."""
    import asyncio
    from agenttrace.store import create_run, log_step, get_runs

    await create_run(trace_db, "run_014", "WAL test")
    read_errors = []

    async def writer():
        for i in range(10):
            await log_step(
                trace_db, run_id="run_014", step_index=i, type="llm",
                model="claude-sonnet-4-20250514",
                input={"messages": []}, output={"text": f"step {i}"},
                tokens_in=10, tokens_out=5, cost_usd=0.001,
                latency_ms=50.0, status="success",
            )
            await asyncio.sleep(0.005)

    async def reader():
        for _ in range(8):
            try:
                runs = await get_runs(trace_db)
                assert isinstance(runs, list)
            except Exception as e:
                read_errors.append(str(e))
            await asyncio.sleep(0.01)

    await asyncio.gather(writer(), reader())
    assert not read_errors, f"Read errors during concurrent write: {read_errors}"
