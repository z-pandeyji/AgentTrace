import asyncio
import os
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from agenttrace.store import (
    init_db, get_runs, get_run, get_steps, get_step_full,
    get_stats, complete_run,
)
from agenttrace.replay import fork_run

_subscribers: dict[str, list[asyncio.Queue]] = {}


async def notify_step(run_id: str, step: dict) -> None:
    for q in list(_subscribers.get(run_id, [])):
        await q.put({"event": "step", "data": step})


async def notify_complete(run_id: str, run: dict) -> None:
    for q in list(_subscribers.get(run_id, [])):
        await q.put({"event": "complete", "data": run})
        await q.put(None)


class ForkRequest(BaseModel):
    fork_from_step: int
    modified_messages: list[Any]


def create_app(db_path: str) -> FastAPI:
    # Cache the DB connection lazily so the app works without lifespan triggering
    _db_cache: dict[str, Any] = {}

    async def get_db():
        if "conn" not in _db_cache:
            _db_cache["conn"] = await init_db(db_path)
        return _db_cache["conn"]

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = await init_db(db_path)
        _db_cache["conn"] = app.state.db
        yield
        await app.state.db.close()
        _db_cache.clear()

    app = FastAPI(title="AgentTrace", lifespan=lifespan)

    @app.get("/api/runs")
    async def list_runs(status: str = None, limit: int = 20, offset: int = 0):
        db = await get_db()
        return await get_runs(db, status=status, limit=limit, offset=offset)

    @app.get("/api/runs/{run_id}")
    async def get_run_detail(run_id: str):
        db = await get_db()
        run = await get_run(db, run_id)
        if not run:
            return JSONResponse({"error": "not found"}, status_code=404)
        return run

    @app.get("/api/runs/{run_id}/steps")
    async def list_steps(run_id: str):
        db = await get_db()
        steps = await get_steps(db, run_id)
        result = []
        for s in steps:
            s = dict(s)
            if s.get("input") and len(s["input"]) > 200:
                s["input"] = s["input"][:200]
            if s.get("output") and len(s["output"]) > 200:
                s["output"] = s["output"][:200]
            result.append(s)
        return result

    @app.get("/api/runs/{run_id}/steps/{step_index}/full")
    async def get_step_detail(run_id: str, step_index: int):
        db = await get_db()
        step = await get_step_full(db, run_id, step_index)
        if not step:
            return JSONResponse({"error": "not found"}, status_code=404)
        return step

    @app.get("/api/runs/{run_id}/stats")
    async def run_stats(run_id: str):
        db = await get_db()
        return await get_stats(db, run_id)

    @app.post("/api/runs/{run_id}/fork")
    async def fork_endpoint(run_id: str, body: ForkRequest):
        db = await get_db()
        new_run_id = await fork_run(
            db, run_id,
            fork_from_step=body.fork_from_step,
            modified_messages=body.modified_messages,
        )
        return {"new_run_id": new_run_id, "status": "running"}

    @app.get("/api/compare/{run_a}/{run_b}")
    async def compare_runs(run_a: str, run_b: str):
        db = await get_db()
        steps_a = await get_steps(db, run_a)
        steps_b = await get_steps(db, run_b)
        run_b_meta = await get_run(db, run_b)

        # If run_b is a fork of run_a, steps before the fork point are identical
        # replayed copies — mark them unchanged; steps at or after fork_step_index
        # are genuinely new (different prompt / output).
        fork_step_index = run_b_meta.get("fork_step_index") if run_b_meta else None
        is_fork_of_a = (
            run_b_meta.get("source_fork_id") == run_a if run_b_meta else False
        )

        max_idx = max(
            (s["step_index"] for s in steps_a + steps_b), default=-1
        )

        diff = []
        for i in range(max_idx + 1):
            a = next((s for s in steps_a if s["step_index"] == i), None)
            b = next((s for s in steps_b if s["step_index"] == i), None)

            if is_fork_of_a and fork_step_index is not None:
                # Pre-fork: replayed copies are always identical to original
                # At/after fork: always different (new prompt, new output)
                changed = i >= fork_step_index
            elif a is None or b is None:
                changed = True
            else:
                # Treat 'replayed' same as 'success' for generic comparison
                def _norm(s): return "success" if s in ("success", "replayed") else s
                changed = _norm(a["status"]) != _norm(b["status"])

            diff.append({
                "step_index": i,
                "changed": changed,
                "replayed": b is not None and b.get("status") == "replayed",
            })

        cost_a = sum(s.get("cost_usd", 0) for s in steps_a)
        cost_b = sum(s.get("cost_usd", 0) for s in steps_b)
        replayed_cost = sum(
            s.get("cost_usd", 0) for s in steps_b if s.get("status") == "replayed"
        )

        return {
            "steps_a": steps_a,
            "steps_b": steps_b,
            "diff": diff,
            "fork_step_index": fork_step_index,
            "summary": {
                "cost_a": round(cost_a, 6),
                "cost_b": round(cost_b, 6),
                "replayed_steps": len([d for d in diff if d["replayed"]]),
                "replayed_cost_saved": round(replayed_cost, 6),
                "cost_delta": round(cost_b - cost_a, 6),
            },
        }

    @app.websocket("/api/runs/{run_id}/live")
    async def ws_live(websocket: WebSocket, run_id: str):
        await websocket.accept()
        q: asyncio.Queue = asyncio.Queue()
        _subscribers.setdefault(run_id, []).append(q)
        try:
            while True:
                item = await q.get()
                if item is None:
                    break
                await websocket.send_json(item)
        except WebSocketDisconnect:
            pass
        finally:
            if run_id in _subscribers:
                _subscribers[run_id] = [
                    x for x in _subscribers[run_id] if x is not q
                ]

    _ui_dist = os.path.join(os.path.dirname(__file__), "ui_dist")
    if os.path.isdir(_ui_dist):
        app.mount("/", StaticFiles(directory=_ui_dist, html=True), name="ui")

    return app
