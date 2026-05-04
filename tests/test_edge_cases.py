import pytest
from unittest.mock import MagicMock


async def test_large_prompt_stored(trace_db):
    """TC-27: 100K-char prompt stored and retrieved without truncation."""
    from agenttrace.store import create_run, log_step, get_step_full

    await create_run(trace_db, "run_027", "Large prompt")
    large_input = {"messages": [{"role": "user", "content": "x" * 100_000}]}
    await log_step(
        trace_db, run_id="run_027", step_index=0, type="llm",
        model="claude-sonnet-4-20250514",
        input=large_input, output={"text": "ok"},
        tokens_in=25_000, tokens_out=5, cost_usd=0.075,
        latency_ms=5000.0, status="success",
    )

    full = await get_step_full(trace_db, "run_027", 0)
    assert full is not None, "get_step_full returned None"
    import json
    stored_input = json.loads(full["input"])
    assert len(stored_input["messages"][0]["content"]) == 100_000


async def test_empty_run(trace_db):
    """TC-28: Run with zero steps has total_steps=0 and exists in DB."""
    from agenttrace.store import create_run, complete_run, get_run

    await create_run(trace_db, "run_028", "Empty run")
    await complete_run(trace_db, "run_028", "success")
    run = await get_run(trace_db, "run_028")
    assert run["total_steps"] == 0
    assert run["status"] == "success"


def test_rapid_fire_calls(tmp_db_path_sync, monkeypatch):
    """TC-29: 100 rapid calls all logged — none dropped by the async queue."""
    import asyncio
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run, get_steps

    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(tmp_db_path_sync))
    loop.run_until_complete(create_run(db, "run_029", "Rapid fire"))

    cap.setup(tmp_db_path_sync)
    cap.patch_anthropic()
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: MagicMock(
                            model="claude-sonnet-4-20250514",
                            content=[MagicMock(type="text", text="ok")],
                            usage=MagicMock(input_tokens=10, output_tokens=5),
                        ))

    ctx.start_run("run_029")
    client = anthropic.Anthropic(api_key="sk-ant-test")
    for _ in range(100):
        client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}],
        )
    ctx.end_run("run_029")
    cap.flush()

    try:
        steps = loop.run_until_complete(get_steps(db, "run_029"))
        assert len(steps) == 100, f"Expected 100 steps, got {len(steps)}"
    finally:
        loop.run_until_complete(db.close())
        loop.close()
        cap.reset()


def test_db_auto_created(tmp_path):
    """TC-30: init_db creates the file + schema if it doesn't exist."""
    import asyncio
    from agenttrace.store import init_db, get_runs
    import os

    db_path = str(tmp_path / "new_db.db")
    assert not os.path.exists(db_path)

    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(db_path))
    runs = loop.run_until_complete(get_runs(db))
    loop.run_until_complete(db.close())
    loop.close()

    assert os.path.exists(db_path)
    assert runs == []


def test_disk_full_graceful(tmp_db_path_sync, monkeypatch, caplog):
    """TC-31: Disk-full during write → agent call still succeeds; warning logged."""
    import logging
    import asyncio
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run

    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(tmp_db_path_sync))
    loop.run_until_complete(create_run(db, "run_031", "Disk full"))
    loop.run_until_complete(db.close())
    loop.close()

    def raise_disk_full(conn, item):
        raise OSError("No space left on device")

    cap.setup(tmp_db_path_sync)
    cap.patch_anthropic()
    monkeypatch.setattr(cap, "_do_write", raise_disk_full)
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: MagicMock(
                            model="claude-sonnet-4-20250514",
                            content=[MagicMock(type="text", text="ok")],
                            usage=MagicMock(input_tokens=10, output_tokens=5),
                        ))

    ctx.start_run("run_031")
    client = anthropic.Anthropic(api_key="sk-ant-test")

    with caplog.at_level(logging.WARNING, logger="agenttrace.capture"):
        response = client.messages.create(
            model="claude-sonnet-4-20250514", max_tokens=10,
            messages=[{"role": "user", "content": "Hi"}],
        )

    ctx.end_run("run_031")
    cap.flush()

    assert response is not None, "LLM call must succeed even if write fails"
    assert any(
        r.name == "agenttrace.capture"
        and ("space" in r.message.lower() or "oserror" in r.message.lower()
             or "error" in r.message.lower())
        for r in caplog.records
    ), "Warning must be logged on write failure from agenttrace.capture"

    cap.reset()


def test_double_import_safe(tmp_db_path_sync, monkeypatch):
    """TC-32: Calling patch_anthropic() twice → only 1 write per LLM call (no double-patch)."""
    import asyncio
    import anthropic
    import agenttrace.capture as cap
    import agenttrace.context as ctx
    from agenttrace.store import init_db, create_run, get_steps

    loop = asyncio.new_event_loop()
    db = loop.run_until_complete(init_db(tmp_db_path_sync))
    loop.run_until_complete(create_run(db, "run_032", "Double import"))

    cap.setup(tmp_db_path_sync)
    cap.patch_anthropic()
    cap.patch_anthropic()  # second call — must be a no-op

    original_do_write = cap._do_write
    write_count = [0]

    def counting_write(conn, item):
        write_count[0] += 1
        original_do_write(conn, item)

    monkeypatch.setattr(cap, "_do_write", counting_write)
    monkeypatch.setattr(cap, "_original_anthropic_create",
                        lambda *a, **kw: MagicMock(
                            model="claude-sonnet-4-20250514",
                            content=[MagicMock(type="text", text="ok")],
                            usage=MagicMock(input_tokens=10, output_tokens=5),
                        ))

    ctx.start_run("run_032")
    client = anthropic.Anthropic(api_key="sk-ant-test")
    client.messages.create(
        model="claude-sonnet-4-20250514", max_tokens=10,
        messages=[{"role": "user", "content": "Hi"}],
    )
    ctx.end_run("run_032")
    cap.flush()

    try:
        assert write_count[0] == 1, f"Expected 1 write, got {write_count[0]} (double-patching?)"
    finally:
        loop.run_until_complete(db.close())
        loop.close()
        cap.reset()
