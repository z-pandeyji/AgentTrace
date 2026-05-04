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
        max_idx = max(
            (s["step_index"] for s in steps_a + steps_b), default=-1
        )
        def _norm_status(status):
            # Treat 'replayed' (copied fork steps) as equivalent to 'success'
            return "success" if status == "replayed" else status

        diff = []
        for i in range(max_idx + 1):
            a = next((s for s in steps_a if s["step_index"] == i), None)
            b = next((s for s in steps_b if s["step_index"] == i), None)
            if a is None or b is None:
                changed = True
            else:
                changed = _norm_status(a["status"]) != _norm_status(b["status"])
            diff.append({"step_index": i, "changed": changed})
        return {"steps_a": steps_a, "steps_b": steps_b, "diff": diff}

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
