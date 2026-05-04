import asyncio
import pytest
import aiosqlite
from unittest.mock import MagicMock


@pytest.fixture(params=["asyncio"])
def anyio_backend(request):
    return request.param


# ─── DB fixtures ──────────────────────────────────────────────────────────────

@pytest.fixture
async def tmp_db_path(tmp_path):
    """Initialise schema, return path string."""
    from agenttrace.store import init_db
    db_path = str(tmp_path / "test.db")
    db = await init_db(db_path)
    await db.close()
    return db_path


@pytest.fixture
def tmp_db_path_sync(tmp_path):
    """Sync fixture: initialise schema, return path string. For use by sync tests."""
    import asyncio
    from agenttrace.store import init_db

    db_path = str(tmp_path / "test.db")

    async def _init():
        db = await init_db(db_path)
        await db.close()

    asyncio.run(_init())
    return db_path


@pytest.fixture
async def trace_db(tmp_db_path):
    """Open aiosqlite connection to a fresh DB."""
    db = await aiosqlite.connect(tmp_db_path)
    db.row_factory = aiosqlite.Row
    yield db
    await db.close()


@pytest.fixture
def seeded_db_path(tmp_path):
    """Sync fixture: seed 25 runs (every 5th is error), 4 steps each."""
    from agenttrace.store import init_db, create_run, log_step, complete_run

    db_path = str(tmp_path / "seeded.db")

    async def _seed():
        db = await init_db(db_path)
        for i in range(25):
            run_id = f"run_{i:03d}"
            status = "error" if i % 5 == 0 else "success"
            await create_run(db, run_id, f"Test Run {i}")
            for j in range(4):
                await log_step(
                    db, run_id=run_id, step_index=j, type="llm",
                    model="claude-sonnet-4-20250514",
                    input={"messages": [{"role": "user", "content": f"msg {j}"}]},
                    output={"text": f"resp {j}"},
                    tokens_in=100, tokens_out=50, cost_usd=0.01,
                    latency_ms=1000.0, status="success",
                )
            await complete_run(db, run_id, status)
        await db.close()

    asyncio.run(_seed())
    return db_path


# ─── Capture fixtures ─────────────────────────────────────────────────────────

@pytest.fixture
async def patched_capture(tmp_db_path):
    """
    Yields (cap_module, db).
    cap_module has patch_anthropic + patch_openai applied.
    Tests mock via: monkeypatch.setattr(cap, "_original_anthropic_create", fn)
    Teardown: flush() + reset().
    """
    import agenttrace.capture as cap

    cap.setup(tmp_db_path)
    cap.patch_anthropic()
    cap.patch_openai()

    db = await aiosqlite.connect(tmp_db_path)
    db.row_factory = aiosqlite.Row

    yield cap, db

    cap.flush()
    cap.reset()
    await db.close()


# ─── Mock response helpers ────────────────────────────────────────────────────

def make_anthropic_response(tokens_in=100, tokens_out=50,
                             model="claude-sonnet-4-20250514", text="Hello!"):
    resp = MagicMock()
    resp.model = model
    block = MagicMock()
    block.type = "text"
    block.text = text
    resp.content = [block]
    resp.usage.input_tokens = tokens_in
    resp.usage.output_tokens = tokens_out
    return resp


def make_stream_events(tokens_in=150, chunks=("Hello", ", ", "world", "!"), tokens_out=25):
    events = [
        MagicMock(type="message_start",
                  message=MagicMock(usage=MagicMock(input_tokens=tokens_in))),
    ]
    for text in chunks:
        e = MagicMock(type="content_block_delta")
        e.delta.text = text
        events.append(e)
    events.append(
        MagicMock(type="message_delta", usage=MagicMock(output_tokens=tokens_out))
    )
    return events


def make_tool_response(tools, tokens_in=200, tokens_out=100,
                       model="claude-sonnet-4-20250514"):
    resp = MagicMock()
    resp.model = model
    blocks = []
    for name, inp in tools:
        b = MagicMock()
        b.type = "tool_use"
        b.name = name
        b.input = inp
        b.id = f"tool_{name}"
        blocks.append(b)
    resp.content = blocks
    resp.usage.input_tokens = tokens_in
    resp.usage.output_tokens = tokens_out
    return resp


def make_openai_response(tokens_in=80, tokens_out=40, model="gpt-4o", text="Hi from GPT"):
    resp = MagicMock()
    resp.model = model
    choice = MagicMock()
    choice.message.content = text
    choice.message.tool_calls = None
    resp.choices = [choice]
    resp.usage.prompt_tokens = tokens_in
    resp.usage.completion_tokens = tokens_out
    return resp
