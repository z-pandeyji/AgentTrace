import json
import uuid
from datetime import datetime, timezone
import aiosqlite

_SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;

CREATE TABLE IF NOT EXISTS runs (
    id              TEXT PRIMARY KEY,
    name            TEXT,
    status          TEXT CHECK(status IN ('running','success','error','forked')),
    source_fork_id  TEXT,
    fork_step_index INTEGER,
    total_cost_usd  REAL DEFAULT 0,
    total_tokens    INTEGER DEFAULT 0,
    total_steps     INTEGER DEFAULT 0,
    started_at      TEXT NOT NULL,
    ended_at        TEXT,
    metadata        TEXT
);

CREATE TABLE IF NOT EXISTS steps (
    id              TEXT PRIMARY KEY,
    run_id          TEXT NOT NULL REFERENCES runs(id),
    parent_step_id  TEXT REFERENCES steps(id),
    step_index      INTEGER NOT NULL,
    type            TEXT CHECK(type IN ('llm','tool_call','tool_result','decision','error')),
    model           TEXT,
    input           TEXT,
    output          TEXT,
    tokens_in       INTEGER DEFAULT 0,
    tokens_out      INTEGER DEFAULT 0,
    cost_usd        REAL DEFAULT 0,
    latency_ms      REAL DEFAULT 0,
    status          TEXT CHECK(status IN ('success','error','skipped','replayed')),
    error_message   TEXT,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS forks (
    id              TEXT PRIMARY KEY,
    source_run_id   TEXT NOT NULL REFERENCES runs(id),
    fork_step_index INTEGER NOT NULL,
    new_run_id      TEXT NOT NULL REFERENCES runs(id),
    modified_prompt TEXT,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_steps_run ON steps(run_id, step_index);
CREATE INDEX IF NOT EXISTS idx_runs_status ON runs(status);
"""


async def init_db(db_path: str = "agenttrace.db") -> aiosqlite.Connection:
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.executescript(_SCHEMA)
    await db.commit()
    return db


async def create_run(db: aiosqlite.Connection, run_id: str, name: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "INSERT INTO runs (id, name, status, started_at) VALUES (?, ?, 'running', ?)",
        (run_id, name, now),
    )
    await db.commit()


async def complete_run(db: aiosqlite.Connection, run_id: str, status: str) -> None:
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "UPDATE runs SET status=?, ended_at=? WHERE id=?",
        (status, now, run_id),
    )
    await db.commit()


async def log_step(
    db: aiosqlite.Connection,
    run_id: str,
    step_index: int,
    type: str,
    model: str = None,
    input: dict = None,
    output: dict = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
    cost_usd: float = 0.0,
    latency_ms: float = 0.0,
    status: str = "success",
    error_message: str = None,
    parent_step_id: str = None,
) -> str:
    step_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        """INSERT INTO steps
           (id, run_id, parent_step_id, step_index, type, model,
            input, output, tokens_in, tokens_out, cost_usd, latency_ms,
            status, error_message, created_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            step_id, run_id, parent_step_id, step_index, type, model,
            json.dumps(input) if input is not None else None,
            json.dumps(output) if output is not None else None,
            tokens_in, tokens_out, cost_usd, latency_ms,
            status, error_message, now,
        ),
    )
    await db.execute(
        """UPDATE runs SET
               total_steps = total_steps + 1,
               total_cost_usd = total_cost_usd + ?,
               total_tokens = total_tokens + ?
           WHERE id = ?""",
        (cost_usd, tokens_in + tokens_out, run_id),
    )
    await db.commit()
    return step_id


async def get_runs(
    db: aiosqlite.Connection,
    status: str = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict]:
    q = "SELECT * FROM runs"
    params: list = []
    if status:
        q += " WHERE status=?"
        params.append(status)
    q += " ORDER BY started_at DESC LIMIT ? OFFSET ?"
    params += [limit, offset]
    async with db.execute(q, params) as cur:
        return [dict(row) for row in await cur.fetchall()]


async def get_run(db: aiosqlite.Connection, run_id: str) -> dict:
    async with db.execute("SELECT * FROM runs WHERE id=?", (run_id,)) as cur:
        row = await cur.fetchone()
        return dict(row) if row else None


async def get_steps(db: aiosqlite.Connection, run_id: str) -> list[dict]:
    async with db.execute(
        "SELECT * FROM steps WHERE run_id=? ORDER BY step_index ASC", (run_id,)
    ) as cur:
        return [dict(row) for row in await cur.fetchall()]


async def get_step_full(db: aiosqlite.Connection, run_id: str, step_index: int) -> dict:
    async with db.execute(
        "SELECT * FROM steps WHERE run_id=? AND step_index=?", (run_id, step_index)
    ) as cur:
        row = await cur.fetchone()
        return dict(row) if row else None


async def get_stats(db: aiosqlite.Connection, run_id: str) -> dict:
    async with db.execute(
        "SELECT SUM(cost_usd) as total, SUM(tokens_in+tokens_out) as tokens,"
        " SUM(latency_ms) as duration FROM steps WHERE run_id=?",
        (run_id,),
    ) as cur:
        row = dict(await cur.fetchone())

    async with db.execute(
        "SELECT step_index, cost_usd FROM steps WHERE run_id=?"
        " ORDER BY cost_usd DESC LIMIT 1",
        (run_id,),
    ) as cur:
        top = dict(await cur.fetchone() or {})

    async with db.execute(
        "SELECT model, SUM(cost_usd) as cost FROM steps"
        " WHERE run_id=? AND model IS NOT NULL GROUP BY model",
        (run_id,),
    ) as cur:
        by_model = {r["model"]: r["cost"] for r in await cur.fetchall()}

    return {
        "total_cost": row.get("total") or 0.0,
        "total_tokens": row.get("tokens") or 0,
        "total_duration_ms": row.get("duration") or 0.0,
        "cost_by_model": by_model,
        "most_expensive_step": {
            "step_index": top.get("step_index"),
            "cost_usd": top.get("cost_usd"),
        },
    }


async def copy_steps_for_fork(
    db: aiosqlite.Connection,
    source_run_id: str,
    new_run_id: str,
    up_to_index: int,
) -> None:
    async with db.execute(
        "SELECT * FROM steps WHERE run_id=? AND step_index<? ORDER BY step_index ASC",
        (source_run_id, up_to_index),
    ) as cur:
        steps = [dict(r) for r in await cur.fetchall()]
    for s in steps:
        new_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        await db.execute(
            """INSERT INTO steps
               (id, run_id, parent_step_id, step_index, type, model,
                input, output, tokens_in, tokens_out, cost_usd, latency_ms,
                status, error_message, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                new_id, new_run_id, s.get("parent_step_id"), s["step_index"],
                s["type"], s.get("model"), s.get("input"), s.get("output"),
                s.get("tokens_in", 0), s.get("tokens_out", 0),
                s.get("cost_usd", 0.0), s.get("latency_ms", 0.0),
                "replayed", s.get("error_message"), now,
            ),
        )
        await db.execute(
            "UPDATE runs SET total_steps=total_steps+1 WHERE id=?", (new_run_id,)
        )
    await db.commit()


async def create_fork_record(
    db: aiosqlite.Connection,
    source_run_id: str,
    fork_step_index: int,
    new_run_id: str,
    modified_prompt: dict,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    await db.execute(
        "INSERT INTO forks"
        " (id, source_run_id, fork_step_index, new_run_id, modified_prompt, created_at)"
        " VALUES (?,?,?,?,?,?)",
        (str(uuid.uuid4()), source_run_id, fork_step_index, new_run_id,
         json.dumps(modified_prompt), now),
    )
    await db.commit()
