import time
import threading
import pytest
from unittest.mock import MagicMock
from tests.conftest import (
    make_anthropic_response, make_stream_events,
    make_tool_response, make_openai_response,
)


async def test_basic_call_traced(patched_capture, monkeypatch):
    """TC-01: Non-streaming Anthropic call is logged with correct tokens and cost."""
    import anthropic
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps

    cap, db = patched_capture
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: make_anthropic_response())

    run_id = "tc01"
    await create_run(db, run_id, "TC-01")
    ctx.start_run(run_id)

    client = anthropic.Anthropic(api_key="sk-ant-test")
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Hello"}],
    )
    ctx.end_run(run_id)
    cap.flush()

    steps = await get_steps(db, run_id)
    assert len(steps) == 1
    s = steps[0]
    assert s["type"] == "llm"
    assert s["model"] == "claude-sonnet-4-20250514"
    assert s["tokens_in"] == 100
    assert s["tokens_out"] == 50
    assert s["cost_usd"] > 0
    assert s["latency_ms"] > 0
    assert s["status"] == "success"


async def test_streaming_call_traced(patched_capture, monkeypatch):
    """TC-02: Streaming call accumulates tokens; caller receives all chunks."""
    import anthropic
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps

    cap, db = patched_capture
    events = make_stream_events()
    monkeypatch.setattr(cap, "_original_anthropic_create", lambda *a, **kw: iter(events))

    run_id = "tc02"
    await create_run(db, run_id, "TC-02")
    ctx.start_run(run_id)

    client = anthropic.Anthropic(api_key="sk-ant-test")
    stream = client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Hello"}],
        stream=True,
    )
    received = list(stream)
    ctx.end_run(run_id)
    cap.flush()

    assert len(received) == len(events), "Caller must receive every chunk"

    steps = await get_steps(db, run_id)
    assert len(steps) == 1
    s = steps[0]
    assert s["type"] == "llm"
    assert s["tokens_in"] == 150
    assert s["tokens_out"] == 25
    assert s["status"] == "success"


async def test_error_call_traced(patched_capture, monkeypatch):
    """TC-03: Failed call logs error step; original exception is re-raised."""
    import anthropic
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps

    cap, db = patched_capture

    def raise_rate_limit(*a, **kw):
        raise anthropic.RateLimitError(
            "Rate limited",
            response=MagicMock(status_code=429),
            body={"error": {"type": "rate_limit_error"}},
        )

    monkeypatch.setattr(cap, "_original_anthropic_create", raise_rate_limit)

    run_id = "tc03"
    await create_run(db, run_id, "TC-03")
    ctx.start_run(run_id)

    client = anthropic.Anthropic(api_key="sk-ant-test")
    with pytest.raises(anthropic.RateLimitError):
        client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=100,
            messages=[{"role": "user", "content": "Hello"}],
        )
    ctx.end_run(run_id)
    cap.flush()

    steps = await get_steps(db, run_id)
    assert len(steps) == 1
    assert steps[0]["status"] == "error"
    assert "RateLimitError" in steps[0]["error_message"]


async def test_tool_calls_detected(patched_capture, monkeypatch):
    """TC-04: LLM response with 2 tool_use blocks → 3 steps logged (1 LLM + 2 tool_call)."""
    import json
    import anthropic
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps

    cap, db = patched_capture
    mock_resp = make_tool_response([
        ("web_search", {"query": "AI news"}),
        ("read_file", {"path": "/tmp/test.txt"}),
    ])
    monkeypatch.setattr(cap, "_original_anthropic_create", lambda *a, **kw: mock_resp)

    run_id = "tc04"
    await create_run(db, run_id, "TC-04")
    ctx.start_run(run_id)

    client = anthropic.Anthropic(api_key="sk-ant-test")
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Search for news"}],
    )
    ctx.end_run(run_id)
    cap.flush()

    steps = await get_steps(db, run_id)
    assert len(steps) == 3

    llm_steps = [s for s in steps if s["type"] == "llm"]
    tool_steps = [s for s in steps if s["type"] == "tool_call"]
    assert len(llm_steps) == 1
    assert len(tool_steps) == 2

    llm_id = llm_steps[0]["id"]
    for ts in tool_steps:
        assert ts["parent_step_id"] == llm_id

    tool_names = {json.loads(s["input"])["tool_name"] for s in tool_steps}
    assert tool_names == {"web_search", "read_file"}


async def test_async_write_no_blocking(tmp_db_path, monkeypatch):
    """TC-05: LLM call returns in <100ms even when DB write takes 0.5s."""
    import aiosqlite
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps, init_db

    original_do_write = cap._do_write

    def slow_write(conn, item):
        time.sleep(0.5)
        original_do_write(conn, item)

    db = await init_db(tmp_db_path)
    cap.setup(tmp_db_path)
    cap.patch_anthropic()
    monkeypatch.setattr(cap, "_do_write", slow_write)
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: make_anthropic_response())

    run_id = "tc05"
    await create_run(db, run_id, "TC-05")
    ctx.start_run(run_id)

    import anthropic
    client = anthropic.Anthropic(api_key="sk-ant-test")
    t0 = time.perf_counter()
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=100,
        messages=[{"role": "user", "content": "Hello"}],
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000
    ctx.end_run(run_id)

    assert elapsed_ms < 100, f"Call took {elapsed_ms:.1f}ms — should be <100ms"

    cap.flush()
    steps = await get_steps(db, run_id)
    assert len(steps) == 1

    await db.close()
    cap.reset()


def test_concurrent_runs_isolated(tmp_db_path_sync, monkeypatch):
    """TC-06: Two agent threads each make 5 calls; no step cross-contaminates run_id."""
    import asyncio
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run, get_steps

    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(tmp_db_path_sync))
    loop.run_until_complete(create_run(db, "run_A", "Thread A"))
    loop.run_until_complete(create_run(db, "run_B", "Thread B"))

    cap.setup(tmp_db_path_sync)
    cap.patch_anthropic()
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: make_anthropic_response(tokens_in=10, tokens_out=5))

    errors = []

    def agent(run_id, n):
        try:
            ctx.start_run(run_id)
            client = anthropic.Anthropic(api_key="sk-ant-test")
            for _ in range(n):
                client.messages.create(
                    model="claude-sonnet-4-20250514", max_tokens=10,
                    messages=[{"role": "user", "content": "Hi"}],
                )
            ctx.end_run(run_id)
        except Exception as e:
            errors.append(e)

    t1 = threading.Thread(target=agent, args=("run_A", 5))
    t2 = threading.Thread(target=agent, args=("run_B", 5))
    t1.start(); t2.start()
    t1.join(); t2.join()

    cap.flush()
    assert not errors

    steps_A = loop.run_until_complete(get_steps(db, "run_A"))
    steps_B = loop.run_until_complete(get_steps(db, "run_B"))

    assert len(steps_A) == 5, f"run_A: expected 5 steps, got {len(steps_A)}"
    assert len(steps_B) == 5, f"run_B: expected 5 steps, got {len(steps_B)}"
    for s in steps_A:
        assert s["run_id"] == "run_A"
    for s in steps_B:
        assert s["run_id"] == "run_B"

    loop.run_until_complete(db.close())
    loop.close()
    cap.reset()


async def test_openai_patched(patched_capture, monkeypatch):
    """TC-07: OpenAI client.chat.completions.create is traced when agenttrace is imported."""
    import openai
    import agenttrace.context as ctx
    from agenttrace.store import create_run, get_steps

    cap, db = patched_capture
    monkeypatch.setattr(cap, "_original_openai_create",
                        lambda *a, **kw: make_openai_response())

    run_id = "tc07"
    await create_run(db, run_id, "TC-07")
    ctx.start_run(run_id)

    client = openai.OpenAI(api_key="sk-test")
    client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": "Hello"}],
    )
    ctx.end_run(run_id)
    cap.flush()

    steps = await get_steps(db, run_id)
    assert len(steps) == 1
    s = steps[0]
    assert s["type"] == "llm"
    assert s["model"] == "gpt-4o"
    assert s["tokens_in"] == 80
    assert s["tokens_out"] == 40
    assert s["status"] == "success"
