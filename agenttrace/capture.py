import json
import logging
import queue
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone

import agenttrace.context as ctx
from agenttrace.cost import compute_cost

logger = logging.getLogger(__name__)

_PATCHED_ANTHROPIC = False
_PATCHED_OPENAI = False
_original_anthropic_create = None
_original_openai_create = None

_db_path: str | None = None
_write_queue: queue.Queue = queue.Queue()
_bg_thread: threading.Thread | None = None


# ─── Setup / teardown ─────────────────────────────────────────────────────────

def setup(db_path: str) -> None:
    global _db_path, _bg_thread
    _db_path = db_path
    if _bg_thread and _bg_thread.is_alive():
        _write_queue.put(None)
        _bg_thread.join(timeout=2.0)
    _bg_thread = threading.Thread(target=_writer_loop, daemon=True)
    _bg_thread.start()


def flush() -> None:
    _write_queue.join()


def reset() -> None:
    global _PATCHED_ANTHROPIC, _PATCHED_OPENAI, _bg_thread, _db_path
    if _bg_thread and _bg_thread.is_alive():
        _write_queue.put(None)
        _bg_thread.join(timeout=2.0)
    _bg_thread = None
    _db_path = None
    if _PATCHED_ANTHROPIC and _original_anthropic_create is not None:
        try:
            import anthropic
            anthropic.resources.messages.Messages.create = _original_anthropic_create
        except Exception:
            pass
        _PATCHED_ANTHROPIC = False
    if _PATCHED_OPENAI and _original_openai_create is not None:
        try:
            import openai
            openai.resources.chat.completions.Completions.create = _original_openai_create
        except Exception:
            pass
        _PATCHED_OPENAI = False


# ─── Background writer ────────────────────────────────────────────────────────

def _writer_loop() -> None:
    conn = sqlite3.connect(_db_path, timeout=10.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=10000")
    while True:
        try:
            item = _write_queue.get(timeout=0.1)
            if item is None:
                _write_queue.task_done()
                break
            try:
                _do_write(conn, item)
                conn.commit()
            except Exception as e:
                logger.warning("agenttrace write error: %s", e)
                try:
                    conn.rollback()
                except Exception:
                    pass
            _write_queue.task_done()
        except queue.Empty:
            continue
    conn.close()


def _safe_json(obj):
    """json.dumps with a fallback str() for non-serializable values."""
    try:
        return json.dumps(obj)
    except (TypeError, ValueError):
        return json.dumps(obj, default=str)


def _do_write(conn: sqlite3.Connection, item: dict) -> None:
    step_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """INSERT INTO steps
           (id, run_id, parent_step_id, step_index, type, model,
            input, output, tokens_in, tokens_out, cost_usd, latency_ms,
            status, error_message, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            step_id,
            item["run_id"],
            item.get("parent_step_id"),
            item["step_index"],
            item["type"],
            item.get("model"),
            _safe_json(item["input"]) if item.get("input") is not None else None,
            _safe_json(item["output"]) if item.get("output") is not None else None,
            item.get("tokens_in", 0),
            item.get("tokens_out", 0),
            item.get("cost_usd", 0.0),
            item.get("latency_ms", 0.0),
            item.get("status", "success"),
            item.get("error_message"),
            now,
        ),
    )
    conn.execute(
        "UPDATE runs SET total_steps=total_steps+1,"
        " total_cost_usd=total_cost_usd+?, total_tokens=total_tokens+? WHERE id=?",
        (item.get("cost_usd", 0.0),
         item.get("tokens_in", 0) + item.get("tokens_out", 0),
         item["run_id"]),
    )
    for child in item.get("_tool_calls", []):
        child_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO steps
               (id, run_id, parent_step_id, step_index, type,
                input, tokens_in, tokens_out, cost_usd, latency_ms,
                status, created_at)
               VALUES (?,?,?,?,?,?,0,0,0,0,'success',?)""",
            (child_id, item["run_id"], step_id,
             child["step_index"], "tool_call",
             _safe_json(child["input"]), now),
        )
        conn.execute(
            "UPDATE runs SET total_steps=total_steps+1 WHERE id=?",
            (item["run_id"],),
        )


def _enqueue(item: dict) -> None:
    _write_queue.put(item)


# ─── Anthropic patch ──────────────────────────────────────────────────────────

def patch_anthropic() -> None:
    global _PATCHED_ANTHROPIC, _original_anthropic_create
    if _PATCHED_ANTHROPIC:
        return
    import anthropic as _ant
    _original_anthropic_create = _ant.resources.messages.Messages.create

    def traced_create(self, *args, **kwargs):
        run_id = ctx.get_current_run_id()
        step_index = ctx.next_step_index(run_id) if run_id else 0

        if kwargs.get("stream", False):
            return _traced_stream_anthropic(run_id, step_index, args, kwargs)

        start = time.perf_counter()
        try:
            response = _original_anthropic_create(self, *args, **kwargs)
            latency = (time.perf_counter() - start) * 1000
            if run_id:
                tool_calls = []
                for i, b in enumerate(response.content):
                    if b.type == "tool_use":
                        tool_calls.append({
                            "step_index": step_index + 1 + i,
                            "input": {"tool_name": b.name, "tool_input": b.input},
                        })
                for _ in tool_calls:
                    ctx.next_step_index(run_id)
                _enqueue({
                    "run_id": run_id,
                    "step_index": step_index,
                    "type": "llm",
                    "model": response.model,
                    "input": kwargs.get("messages"),
                    "output": [
                        {"type": b.type, "text": b.text if b.type == "text" else None}
                        for b in response.content
                    ],
                    "tokens_in": response.usage.input_tokens,
                    "tokens_out": response.usage.output_tokens,
                    "cost_usd": compute_cost(
                        response.model,
                        response.usage.input_tokens,
                        response.usage.output_tokens,
                    ),
                    "latency_ms": latency,
                    "status": "success",
                    "_tool_calls": tool_calls,
                })
            return response
        except Exception as e:
            if run_id:
                _enqueue({
                    "run_id": run_id,
                    "step_index": step_index,
                    "type": "llm",
                    "input": kwargs.get("messages"),
                    "latency_ms": (time.perf_counter() - start) * 1000,
                    "status": "error",
                    "error_message": type(e).__name__ + ": " + str(e),
                })
            raise

    _ant.resources.messages.Messages.create = traced_create
    _PATCHED_ANTHROPIC = True


def _traced_stream_anthropic(run_id, step_index, args, kwargs):
    start = time.perf_counter()
    original_stream = _original_anthropic_create(None, *args, **kwargs)
    accumulated_text = ""
    tokens_in = 0
    tokens_out = 0
    model = kwargs.get("model", "")

    try:
        for event in original_stream:
            yield event
            t = getattr(event, "type", None)
            if t == "message_start":
                tokens_in = event.message.usage.input_tokens
                _m = getattr(event.message, "model", None)
                if isinstance(_m, str):
                    model = _m
            elif t == "content_block_delta":
                accumulated_text += event.delta.text
            elif t == "message_delta":
                tokens_out = event.usage.output_tokens
        if run_id:
            _enqueue({
                "run_id": run_id,
                "step_index": step_index,
                "type": "llm",
                "model": model,
                "input": kwargs.get("messages"),
                "output": {"text": accumulated_text},
                "tokens_in": tokens_in,
                "tokens_out": tokens_out,
                "cost_usd": compute_cost(model, tokens_in, tokens_out),
                "latency_ms": (time.perf_counter() - start) * 1000,
                "status": "success",
            })
    except Exception as e:
        if run_id:
            _enqueue({
                "run_id": run_id,
                "step_index": step_index,
                "type": "llm",
                "latency_ms": (time.perf_counter() - start) * 1000,
                "status": "error",
                "error_message": type(e).__name__ + ": " + str(e),
            })
        raise


# ─── OpenAI patch ─────────────────────────────────────────────────────────────

def patch_openai() -> None:
    global _PATCHED_OPENAI, _original_openai_create
    if _PATCHED_OPENAI:
        return
    import openai as _oai
    _original_openai_create = _oai.resources.chat.completions.Completions.create

    def traced_create(self, *args, **kwargs):
        run_id = ctx.get_current_run_id()
        step_index = ctx.next_step_index(run_id) if run_id else 0
        start = time.perf_counter()
        try:
            response = _original_openai_create(self, *args, **kwargs)
            latency = (time.perf_counter() - start) * 1000
            if run_id:
                msg = response.choices[0].message
                tool_calls = []
                if msg.tool_calls:
                    for i, tc in enumerate(msg.tool_calls):
                        tool_calls.append({
                            "step_index": step_index + 1 + i,
                            "input": {
                                "tool_name": tc.function.name,
                                "tool_input": json.loads(tc.function.arguments),
                            },
                        })
                    for _ in tool_calls:
                        ctx.next_step_index(run_id)
                _enqueue({
                    "run_id": run_id,
                    "step_index": step_index,
                    "type": "llm",
                    "model": response.model,
                    "input": kwargs.get("messages"),
                    "output": {"content": msg.content},
                    "tokens_in": response.usage.prompt_tokens,
                    "tokens_out": response.usage.completion_tokens,
                    "cost_usd": compute_cost(
                        response.model,
                        response.usage.prompt_tokens,
                        response.usage.completion_tokens,
                    ),
                    "latency_ms": latency,
                    "status": "success",
                    "_tool_calls": tool_calls,
                })
            return response
        except Exception as e:
            if run_id:
                _enqueue({
                    "run_id": run_id,
                    "step_index": step_index,
                    "type": "llm",
                    "latency_ms": (time.perf_counter() - start) * 1000,
                    "status": "error",
                    "error_message": type(e).__name__ + ": " + str(e),
                })
            raise

    _oai.resources.chat.completions.Completions.create = traced_create
    _PATCHED_OPENAI = True
