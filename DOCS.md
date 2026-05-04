# AgentTrace — Project Documentation

> Chrome DevTools for AI Agents. Record. Replay. Fork. Fix.

---

## Table of Contents

1. [What It Does](#what-it-does)
2. [Quick Start](#quick-start)
3. [Installation](#installation)
4. [Running the Project](#running-the-project)
5. [Using AgentTrace in Your Agent](#using-agenttrace-in-your-agent)
6. [CLI Reference](#cli-reference)
7. [REST API Reference](#rest-api-reference)
8. [Module Reference](#module-reference)
9. [Database Schema](#database-schema)
10. [Running Tests](#running-tests)
11. [Project Structure](#project-structure)

---

## What It Does

AgentTrace captures every LLM call and tool invocation your AI agent makes — automatically, with one import line. It stores everything in a local SQLite database and gives you:

- **Visual timeline** — see every step of every run, with cost, tokens, and latency per step
- **Fork & replay** — click any step in a failed run, edit the prompt, re-run from that point. Previous steps are replayed from the log (no API calls, no side effects)
- **Cost attribution** — cost-per-step, not just cost-per-run. Immediately see which step is burning tokens
- **Live streaming** — watch steps appear in real time via WebSocket as your agent runs
- **Run comparison** — A/B test two runs side by side

---

## Quick Start

```bash
# Install
pip install -e ".[dev]"

# Add ONE line to your agent
import agenttrace

# Run your agent normally — everything is traced automatically
python my_agent.py

# Open the dashboard
agenttrace serve
# → AgentTrace running at http://localhost:8100
```

---

## Installation

**Requirements:** Python 3.13+, Node.js 18+ (for UI build only)

```bash
# Clone / navigate to the project
cd E:/2026-/Part-7

# Install Python package with dev dependencies
pip install -e ".[dev]"

# (Optional) Build the React UI
cd agenttrace/ui
npm install
npm run build
cd ../..
```

The UI build output goes to `agenttrace/ui_dist/` and is served automatically by the FastAPI server.

---

## Running the Project

### Start the dashboard server

```bash
agenttrace serve
# or with options:
agenttrace serve --port 8100 --db ./traces.db
```

Opens at **http://localhost:8100**

### Run with a custom DB path

```bash
agenttrace serve --db /path/to/my_traces.db
```

Default DB path is `agenttrace.db` in the current directory (configured in `config.yaml`).

### Development mode (UI hot-reload)

```bash
# Terminal 1: start the API server
agenttrace serve --port 8100

# Terminal 2: start the Vite dev server
cd agenttrace/ui
npm run dev
# → http://localhost:5173 (proxies /api to :8100)
```

---

## Using AgentTrace in Your Agent

### Basic usage — zero code changes

```python
import agenttrace  # one line activates tracing

import anthropic

client = anthropic.Anthropic()
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    messages=[{"role": "user", "content": "Hello!"}]
)
# This call is automatically traced — tokens, cost, latency, prompt, response all logged
```

### With run context (recommended)

```python
import agenttrace
from agenttrace.capture import setup, flush
from agenttrace.context import start_run, end_run
from agenttrace.store import init_db, create_run, complete_run
import asyncio

async def run_my_agent():
    db = await init_db("agenttrace.db")
    setup("agenttrace.db")

    run_id = "my-run-001"
    await create_run(db, run_id, "My agent run")
    start_run(run_id)

    # ... your agent code here ...
    import anthropic
    client = anthropic.Anthropic()
    client.messages.create(...)

    end_run(run_id)
    await complete_run(db, run_id, "success")
    flush()        # wait for all writes to finish
    await db.close()

asyncio.run(run_my_agent())
```

### OpenAI agents

```python
import agenttrace  # patches OpenAI SDK automatically too

import openai
client = openai.OpenAI()
client.chat.completions.create(model="gpt-4o", messages=[...])
# Traced automatically
```

---

## CLI Reference

All commands accept `--db <path>` to override the default database path.

| Command | Description | Options |
|---------|-------------|---------|
| `agenttrace serve` | Start the web dashboard + API server | `--port` (default 8100), `--db` |
| `agenttrace runs` | List recent runs | `--limit` (default 10), `--status` (running/success/error), `--db` |
| `agenttrace show <run_id>` | Print step timeline for a run | `--db` |
| `agenttrace export <run_id>` | Export run as JSON | `--output/-o <file>`, `--db` |
| `agenttrace prune` | Delete old runs | `--older-than` (default `7d`), `--db` |

### Examples

```bash
# List last 5 failed runs
agenttrace runs --limit 5 --status error

# Show timeline for a specific run
agenttrace show abc12345

# Export to file
agenttrace export abc12345 --output trace.json

# Clean up runs older than 30 days
agenttrace prune --older-than 30d
```

### `agenttrace show` output format

```
Run: abc12345 — 8 steps
────────────────────────────────────────────────────────────
    0  llm           claude-sonnet-4-20250514        2340 tok    1247ms  $0.01200  ✓
    1  tool_call                                        0 tok     823ms  $0.00000  ✓
    2  llm           claude-sonnet-4-20250514        1890 tok     934ms  $0.00970  ✓
```

---

## REST API Reference

Base URL: `http://localhost:8100`

### Runs

| Method | Endpoint | Description | Query params |
|--------|----------|-------------|--------------|
| `GET` | `/api/runs` | List all runs, newest first | `status`, `limit` (default 20), `offset` |
| `GET` | `/api/runs/:id` | Single run metadata | — |
| `GET` | `/api/runs/:id/steps` | Step timeline (inputs/outputs truncated to 200 chars) | — |
| `GET` | `/api/runs/:id/steps/:step_index/full` | Full prompt + response for one step | — |
| `GET` | `/api/runs/:id/stats` | Aggregated cost, tokens, most expensive step | — |
| `POST` | `/api/runs/:id/fork` | Fork run from a step | body: `{fork_from_step, modified_messages}` |
| `GET` | `/api/compare/:run_a/:run_b` | Side-by-side diff of two runs | — |
| `WS` | `/api/runs/:id/live` | Stream steps in real time | — |

### Response shapes

**Run object:**
```json
{
  "id": "abc12345",
  "name": "My agent run",
  "status": "success",
  "source_fork_id": null,
  "fork_step_index": null,
  "total_cost_usd": 0.043,
  "total_tokens": 5230,
  "total_steps": 8,
  "started_at": "2026-05-04T10:00:00Z",
  "ended_at": "2026-05-04T10:00:42Z"
}
```

**Step object:**
```json
{
  "id": "step-uuid",
  "run_id": "abc12345",
  "step_index": 3,
  "type": "llm",
  "model": "claude-sonnet-4-20250514",
  "input": "{\"messages\": [...]}",
  "output": "{\"text\": \"...\"}",
  "tokens_in": 1240,
  "tokens_out": 380,
  "cost_usd": 0.00943,
  "latency_ms": 1247.3,
  "status": "success",
  "error_message": null,
  "parent_step_id": null
}
```

**Stats object:**
```json
{
  "total_cost": 0.043,
  "total_tokens": 5230,
  "total_duration_ms": 12400.0,
  "cost_by_model": {"claude-sonnet-4-20250514": 0.038, "gpt-4o": 0.005},
  "most_expensive_step": {"step_index": 2, "cost_usd": 0.018}
}
```

**Fork request body:**
```json
{
  "fork_from_step": 5,
  "modified_messages": [{"role": "user", "content": "Try again with more context"}]
}
```

**Compare response:**
```json
{
  "steps_a": [...],
  "steps_b": [...],
  "diff": [
    {"step_index": 0, "changed": false},
    {"step_index": 5, "changed": true}
  ]
}
```

**WebSocket events:**
```json
{"event": "step", "data": {"step_index": 3, "type": "llm", ...}}
{"event": "complete", "data": {"id": "abc12345", "status": "success", ...}}
```

---

## Module Reference

### `agenttrace` (top-level `__init__.py`)

Re-exports the capture API for convenience.

```python
from agenttrace import setup, patch_anthropic, patch_openai, flush, reset
```

---

### `agenttrace.capture`

Monkey-patches the Anthropic and OpenAI SDKs. Writes traces to SQLite in a background thread (never blocks the agent).

| Function | Signature | Description |
|----------|-----------|-------------|
| `setup` | `setup(db_path: str) -> None` | Point the capture module at a SQLite file. Starts the background write thread. Call before `patch_*`. |
| `patch_anthropic` | `patch_anthropic() -> None` | Wraps `anthropic.resources.messages.Messages.create`. Idempotent — safe to call multiple times. |
| `patch_openai` | `patch_openai() -> None` | Wraps `openai.resources.chat.completions.Completions.create`. Idempotent. |
| `flush` | `flush() -> None` | Block until all pending DB writes are committed. Use after your agent finishes to ensure nothing is lost. |
| `reset` | `reset() -> None` | Restore original SDK methods and stop the background thread. Primarily for test teardown. |

**Internal (testable via monkeypatch):**

| Name | Type | Description |
|------|------|-------------|
| `_do_write` | `function(conn, item)` | Performs the actual SQLite INSERT for one step. Raises on error; the writer loop catches it and logs a warning. |
| `_original_anthropic_create` | module-level ref | Saved reference to the real Anthropic `create` method before patching. |
| `_original_openai_create` | module-level ref | Saved reference to the real OpenAI `create` method before patching. |
| `_PATCHED_ANTHROPIC` | `bool` | True if Anthropic SDK is currently patched. |
| `_PATCHED_OPENAI` | `bool` | True if OpenAI SDK is currently patched. |

**How capture works:**

```
Agent calls client.messages.create()
    → traced_create() intercepts
    → calls _original_anthropic_create() (the real SDK)
    → receives response
    → puts step dict onto _write_queue (non-blocking)
    → returns response to agent immediately

Background thread (_writer_loop):
    → picks item off _write_queue
    → calls _do_write(conn, item) → INSERT INTO steps
    → conn.commit()
    → signals task_done()
```

If `_do_write` raises (e.g. disk full), the exception is caught, a `WARNING` is logged to `agenttrace.capture`, and the agent call is unaffected.

---

### `agenttrace.context`

Thread-local run and step-index tracking. Each thread has an independent run stack and step counters, so concurrent agent threads don't interfere.

| Function | Signature | Description |
|----------|-----------|-------------|
| `start_run` | `start_run(run_id: str) -> None` | Push `run_id` onto this thread's run stack. Resets step counter for this run to 0. |
| `end_run` | `end_run(run_id: str) -> None` | Pop `run_id` from this thread's run stack. Clears its step counter. |
| `get_current_run_id` | `get_current_run_id() -> str \| None` | Return the most recently started run ID for this thread, or `None` if no run is active. |
| `next_step_index` | `next_step_index(run_id: str) -> int` | Return the current step index for `run_id` and increment it. Used internally by capture to assign sequential step numbers. |

**Example — concurrent threads:**
```python
import threading
from agenttrace.context import start_run, end_run

def agent_thread(run_id):
    start_run(run_id)
    # ... make LLM calls — they are logged under run_id for this thread only
    end_run(run_id)

t1 = threading.Thread(target=agent_thread, args=("run_A",))
t2 = threading.Thread(target=agent_thread, args=("run_B",))
t1.start(); t2.start()
# run_A and run_B steps stay isolated
```

---

### `agenttrace.store`

All async database operations. Uses `aiosqlite` with WAL mode for concurrent reads during writes.

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `init_db` | `init_db(db_path="agenttrace.db")` | `aiosqlite.Connection` | Create/open the database, apply schema (WAL mode, all tables + indexes). Safe to call on existing DB. |
| `create_run` | `create_run(db, run_id, name)` | `None` | Insert a new run with `status="running"`. |
| `complete_run` | `complete_run(db, run_id, status)` | `None` | Set `status` and `ended_at` on a run. `status` must be `"success"`, `"error"`, or `"forked"`. |
| `log_step` | `log_step(db, run_id, step_index, type, ...)` | `str` (step_id) | Insert a step and update run totals (`total_steps`, `total_cost_usd`, `total_tokens`). Returns the new step's UUID. |
| `get_runs` | `get_runs(db, status=None, limit=20, offset=0)` | `list[dict]` | List runs ordered by `started_at DESC`. Filter by status if given. |
| `get_run` | `get_run(db, run_id)` | `dict \| None` | Single run by ID. |
| `get_steps` | `get_steps(db, run_id)` | `list[dict]` | All steps for a run, ordered by `step_index ASC`. Full input/output (no truncation). |
| `get_step_full` | `get_step_full(db, run_id, step_index)` | `dict \| None` | Single step by run ID + step index. |
| `get_stats` | `get_stats(db, run_id)` | `dict` | Aggregated stats: `total_cost`, `total_tokens`, `total_duration_ms`, `cost_by_model`, `most_expensive_step`. |
| `copy_steps_for_fork` | `copy_steps_for_fork(db, source_run_id, new_run_id, up_to_index)` | `None` | Copy steps `0..up_to_index-1` from source run into new run with `status="replayed"`. |
| `create_fork_record` | `create_fork_record(db, source_run_id, fork_step_index, new_run_id, modified_prompt)` | `None` | Write a row to the `forks` table linking source → new run. |

**`log_step` parameter reference:**

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `run_id` | `str` | required | Which run this step belongs to |
| `step_index` | `int` | required | Sequential position (0-based) |
| `type` | `str` | required | `"llm"`, `"tool_call"`, `"tool_result"`, `"decision"`, or `"error"` |
| `model` | `str` | `None` | Model name (e.g. `"claude-sonnet-4-20250514"`) |
| `input` | `dict` | `None` | Full prompt/tool input — stored as JSON |
| `output` | `dict` | `None` | Full response/tool output — stored as JSON |
| `tokens_in` | `int` | `0` | Input token count |
| `tokens_out` | `int` | `0` | Output token count |
| `cost_usd` | `float` | `0.0` | Cost in USD |
| `latency_ms` | `float` | `0.0` | Wall-clock time in milliseconds |
| `status` | `str` | `"success"` | `"success"`, `"error"`, `"skipped"`, or `"replayed"` |
| `error_message` | `str` | `None` | Error details if status is `"error"` |
| `parent_step_id` | `str` | `None` | UUID of parent step (used to link tool_call → its LLM step) |

---

### `agenttrace.cost`

Pure functions for computing LLM call costs. No I/O.

| Function / Variable | Signature | Description |
|---------------------|-----------|-------------|
| `PRICES` | `dict[str, dict[str, float]]` | Built-in price map loaded from `config.yaml` at import time. Keys are model names; values are `{"input": $/M, "output": $/M}`. |
| `compute_cost` | `compute_cost(model, tokens_in, tokens_out, prices=None) -> float` | Compute cost in USD. Uses `PRICES` unless `prices` dict is passed. Returns `0.0` with a `warnings.warn` for unknown models. |
| `load_prices` | `load_prices(config_path: str) -> dict` | Load a custom price map from a YAML file. Pass the result to `compute_cost(..., prices=custom)`. |

**Built-in prices (from `config.yaml`):**

| Model | Input ($/1M tokens) | Output ($/1M tokens) |
|-------|--------------------|--------------------|
| `claude-sonnet-4-20250514` | $3.00 | $15.00 |
| `claude-haiku-4-5-20251001` | $0.80 | $4.00 |
| `gpt-4o` | $2.50 | $10.00 |
| `gpt-4o-mini` | $0.15 | $0.60 |

**Example:**
```python
from agenttrace.cost import compute_cost, load_prices

# Built-in prices
cost = compute_cost("claude-sonnet-4-20250514", tokens_in=1000, tokens_out=500)
# → 0.0105 USD

# Custom prices
custom = load_prices("my_prices.yaml")
cost = compute_cost("my-model", 1000, 500, prices=custom)
```

---

### `agenttrace.replay`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `fork_run` | `fork_run(db, source_run_id, fork_from_step, modified_messages) -> str` | `new_run_id` | Create a new run forked from `source_run_id`. Steps `0..fork_from_step-1` are copied with `status="replayed"`. The fork point itself is not pre-created — execution resumes from there externally. Records a row in the `forks` table. |

**Fork state machine:**

```
REPLAYING   steps 0 .. fork_from_step-1
            Copied from source run. No API calls, no tool re-execution.

DIVERGED    step at fork_from_step
            First live call. Uses modified_messages as the prompt.

LIVE        steps after fork_from_step
            Normal execution. Everything logged as new steps.
```

**Example:**
```python
from agenttrace.replay import fork_run
import asyncio

async def retry_from_step_5(db, failed_run_id):
    new_run_id = await fork_run(
        db,
        source_run_id=failed_run_id,
        fork_from_step=5,
        modified_messages=[{"role": "user", "content": "Try again with more context"}]
    )
    print(f"New run created: {new_run_id}")
    # Steps 0-4 are already copied as "replayed".
    # Now run your agent starting from step 5 with the new_run_id context.
```

---

### `agenttrace.server`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `create_app` | `create_app(db_path: str) -> FastAPI` | `FastAPI` app | Create the FastAPI application. Manages its own DB connection via lifespan. Serves the React UI from `agenttrace/ui_dist/` if the directory exists. |
| `notify_step` | `notify_step(run_id: str, step: dict) -> None` | `None` (async) | Push a `step` event to all WebSocket clients watching `run_id`. |
| `notify_complete` | `notify_complete(run_id: str, run: dict) -> None` | `None` (async) | Push a `complete` event to all WebSocket clients and close their connections. |

---

### `agenttrace.config`

| Function | Signature | Returns | Description |
|----------|-----------|---------|-------------|
| `load_config` | `load_config(config_path=None) -> dict` | `dict` | Load YAML config. Defaults to `config.yaml` in the project root. |

---

## Database Schema

Three tables in `agenttrace.db` (SQLite, WAL mode):

### `runs`

| Column | Type | Description |
|--------|------|-------------|
| `id` | TEXT PK | User-supplied or UUID run identifier |
| `name` | TEXT | Human-readable run name |
| `status` | TEXT | `running` / `success` / `error` / `forked` |
| `source_fork_id` | TEXT | If forked: the original run's ID |
| `fork_step_index` | INTEGER | Step index where this fork diverges |
| `total_cost_usd` | REAL | Accumulated cost across all steps |
| `total_tokens` | INTEGER | Accumulated token count |
| `total_steps` | INTEGER | Number of logged steps |
| `started_at` | TEXT | ISO 8601 UTC timestamp |
| `ended_at` | TEXT | ISO 8601 UTC timestamp (null if still running) |
| `metadata` | TEXT | JSON blob for custom tags |

### `steps`

| Column | Type | Description |
|--------|------|-------------|
| `id` | TEXT PK | UUID |
| `run_id` | TEXT FK | References `runs.id` |
| `parent_step_id` | TEXT FK | For tool_call steps: references their LLM step |
| `step_index` | INTEGER | 0-based sequential index within the run |
| `type` | TEXT | `llm` / `tool_call` / `tool_result` / `decision` / `error` |
| `model` | TEXT | Model name (null for tool steps) |
| `input` | TEXT | JSON-serialized prompt or tool input |
| `output` | TEXT | JSON-serialized response or tool output |
| `tokens_in` | INTEGER | Input tokens |
| `tokens_out` | INTEGER | Output tokens |
| `cost_usd` | REAL | Cost for this step |
| `latency_ms` | REAL | Wall-clock time |
| `status` | TEXT | `success` / `error` / `skipped` / `replayed` |
| `error_message` | TEXT | Error details (null on success) |
| `created_at` | TEXT | ISO 8601 UTC timestamp |

### `forks`

| Column | Type | Description |
|--------|------|-------------|
| `id` | TEXT PK | UUID |
| `source_run_id` | TEXT FK | Original run |
| `fork_step_index` | INTEGER | Step where fork diverges |
| `new_run_id` | TEXT FK | The forked run |
| `modified_prompt` | TEXT | JSON: `{"messages": [...]}` |
| `created_at` | TEXT | ISO 8601 UTC timestamp |

---

## Running Tests

```bash
# Run all 32 tests
pytest tests/ -v

# Run specific test file
pytest tests/test_capture.py -v
pytest tests/test_store.py -v
pytest tests/test_replay.py -v
pytest tests/test_server.py -v
pytest tests/test_edge_cases.py -v
pytest tests/test_e2e.py -v

# Run a single test
pytest tests/test_capture.py::test_basic_call_traced -v

# Quick pass/fail
pytest tests/ -q
```

**Expected output:**
```
32 passed in 10.xx s
```

**Test coverage by file:**

| File | Test cases | What's tested |
|------|-----------|---------------|
| `test_cost.py` | TC-08,09,10 | Cost computation, unknown model warning, custom price map |
| `test_store.py` | TC-11,12,13,14 | Run lifecycle, step ordering, parent-child links, WAL concurrency |
| `test_capture.py` | TC-01..07 | Basic trace, streaming, errors, tool detection, async write latency, thread isolation, OpenAI |
| `test_replay.py` | TC-15..18 | Fork creates replayed steps, tools not re-executed, retry fork, state machine |
| `test_server.py` | TC-19..24 | List/get runs, stats, WebSocket, fork endpoint, compare |
| `test_edge_cases.py` | TC-27..32 | Large prompt, empty run, 100 rapid calls, DB auto-create, disk-full graceful, double-patch guard |
| `test_e2e.py` | TC-25,26 | Full lifecycle end-to-end, tool chain tracing |

---

## Project Structure

```
E:/2026-/Part-7/
├── agenttrace/
│   ├── __init__.py       — re-exports setup, patch_*, flush, reset
│   ├── capture.py        — SDK monkey-patching + background write queue
│   ├── store.py          — SQLite schema + all async CRUD functions
│   ├── cost.py           — compute_cost(), load_prices(), PRICES map
│   ├── context.py        — thread-local run/step context
│   ├── replay.py         — fork_run() state machine
│   ├── server.py         — FastAPI app, REST endpoints, WebSocket
│   ├── cli.py            — Click CLI (serve/runs/show/export/prune)
│   ├── config.py         — YAML config loader
│   ├── ui/               — React 18 + Vite source
│   │   ├── src/
│   │   │   ├── App.jsx
│   │   │   ├── RunList.jsx
│   │   │   ├── Timeline.jsx
│   │   │   ├── StepCard.jsx
│   │   │   ├── StepDetail.jsx
│   │   │   ├── ForkModal.jsx
│   │   │   ├── CompareView.jsx
│   │   │   └── StatsBar.jsx
│   │   ├── package.json
│   │   └── vite.config.js
│   └── ui_dist/          — built React app (served by FastAPI)
├── tests/
│   ├── conftest.py       — all shared fixtures
│   ├── test_cost.py
│   ├── test_store.py
│   ├── test_capture.py
│   ├── test_replay.py
│   ├── test_server.py
│   ├── test_edge_cases.py
│   └── test_e2e.py
├── config.yaml           — model prices + default DB path + server port
├── pyproject.toml        — package definition + dependencies
└── DOCS.md               — this file
```
