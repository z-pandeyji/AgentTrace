import json
import pytest


async def test_fork_creates_replayed_steps(trace_db):
    """TC-15: fork_run copies steps 0..fork-1 as replayed; original unchanged."""
    from agenttrace.store import create_run, log_step, complete_run, get_run, get_steps
    from agenttrace.replay import fork_run

    await create_run(trace_db, "run_A", "Source")
    for i in range(10):
        await log_step(
            trace_db, run_id="run_A", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": [{"role": "user", "content": f"step {i}"}]},
            output={"text": f"resp {i}"},
            tokens_in=100, tokens_out=50, cost_usd=0.01,
            latency_ms=1000.0, status="success",
        )
    await complete_run(trace_db, "run_A", "success")

    new_id = await fork_run(
        trace_db, "run_A", fork_from_step=5,
        modified_messages=[{"role": "user", "content": "Modified at step 5"}],
    )

    assert new_id and new_id != "run_A"

    orig_steps = await get_steps(trace_db, "run_A")
    new_steps = await get_steps(trace_db, new_id)

    replayed = [s for s in new_steps if s["status"] == "replayed"]
    assert len(replayed) == 5

    for i, rs in enumerate(replayed):
        assert rs["step_index"] == i
        assert rs["tokens_in"] == orig_steps[i]["tokens_in"]
        assert rs["tokens_out"] == orig_steps[i]["tokens_out"]

    orig_run = await get_run(trace_db, "run_A")
    assert orig_run["status"] == "success"
    assert orig_run["total_steps"] == 10


async def test_replayed_tools_not_executed(trace_db):
    """TC-16: Tool at step 3 (before fork point 4) is replayed; tool output preserved."""
    from agenttrace.store import create_run, log_step, complete_run, get_steps
    from agenttrace.replay import fork_run

    await create_run(trace_db, "run_A", "Tools source")
    for i in range(5):
        if i == 3:
            await log_step(
                trace_db, run_id="run_A", step_index=i, type="tool_call",
                input={"tool_name": "create_ticket", "tool_input": {"title": "Bug"}},
                output={"ticket_id": "PROJ-1234"},
                tokens_in=0, tokens_out=0, cost_usd=0.0,
                latency_ms=800.0, status="success",
            )
        else:
            await log_step(
                trace_db, run_id="run_A", step_index=i, type="llm",
                model="claude-sonnet-4-20250514",
                input={"messages": [{"role": "user", "content": f"step {i}"}]},
                output={"text": f"resp {i}"},
                tokens_in=100, tokens_out=50, cost_usd=0.01,
                latency_ms=500.0, status="success",
            )
    await complete_run(trace_db, "run_A", "success")

    new_id = await fork_run(
        trace_db, "run_A", fork_from_step=4,
        modified_messages=[{"role": "user", "content": "Continue after ticket"}],
    )

    new_steps = await get_steps(trace_db, new_id)
    tool_steps = [s for s in new_steps if s["type"] == "tool_call"]

    assert len(tool_steps) == 1
    assert tool_steps[0]["status"] == "replayed"
    assert json.loads(tool_steps[0]["output"])["ticket_id"] == "PROJ-1234"


async def test_fork_no_changes(trace_db):
    """TC-17: Fork from failed step 7 (same prompt = retry); steps 0-6 replayed."""
    from agenttrace.store import create_run, log_step, complete_run, get_steps, get_run
    from agenttrace.replay import fork_run

    await create_run(trace_db, "run_A", "Failed run")
    for i in range(8):
        status = "error" if i == 7 else "success"
        await log_step(
            trace_db, run_id="run_A", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": [{"role": "user", "content": f"step {i}"}]},
            output=None if i == 7 else {"text": f"resp {i}"},
            tokens_in=100, tokens_out=0 if i == 7 else 50,
            cost_usd=0.0 if i == 7 else 0.01,
            latency_ms=100.0, status=status,
            error_message="RateLimitError" if i == 7 else None,
        )
    await complete_run(trace_db, "run_A", "error")

    new_id = await fork_run(
        trace_db, "run_A", fork_from_step=7,
        modified_messages=[{"role": "user", "content": "step 7"}],
    )

    new_steps = await get_steps(trace_db, new_id)
    replayed = [s for s in new_steps if s["status"] == "replayed"]
    assert len(replayed) == 7

    new_run = await get_run(trace_db, new_id)
    assert new_run["source_fork_id"] == "run_A"
    assert new_run["fork_step_index"] == 7


async def test_replay_state_machine(trace_db):
    """TC-18: After fork from step 5: steps 0-4 replayed, step 5 not pre-created."""
    from agenttrace.store import create_run, log_step, complete_run, get_steps, get_run
    from agenttrace.replay import fork_run

    await create_run(trace_db, "run_A", "State machine")
    for i in range(8):
        await log_step(
            trace_db, run_id="run_A", step_index=i, type="llm",
            model="claude-sonnet-4-20250514",
            input={"messages": []}, output={"text": f"resp {i}"},
            tokens_in=100, tokens_out=50, cost_usd=0.01,
            latency_ms=100.0, status="success",
        )
    await complete_run(trace_db, "run_A", "success")

    new_id = await fork_run(
        trace_db, "run_A", fork_from_step=5,
        modified_messages=[{"role": "user", "content": "Modified"}],
    )

    new_steps = await get_steps(trace_db, new_id)
    replayed = [s for s in new_steps if s["status"] == "replayed"]
    assert len(replayed) == 5
    assert all(s["step_index"] < 5 for s in replayed)

    live = [s for s in new_steps if s["step_index"] >= 5]
    assert len(live) == 0, "Fork point step must not be pre-created"

    run = await get_run(trace_db, new_id)
    assert run["fork_step_index"] == 5
