import asyncio
import json
import click
import uvicorn
from agenttrace.config import load_config
from agenttrace.store import init_db, get_runs, get_steps
from agenttrace.server import create_app


@click.group()
def cli():
    """AgentTrace — Chrome DevTools for AI Agents."""


@cli.command()
@click.option("--port", default=8100, help="Port to listen on")
@click.option("--db", default=None, help="Path to SQLite DB")
def serve(port, db):
    """Start trace server and open dashboard."""
    cfg = load_config()
    db_path = db or cfg.get("db_path", "agenttrace.db")
    app = create_app(db_path)
    click.echo(f"AgentTrace running at http://localhost:{port}")
    uvicorn.run(app, host="0.0.0.0", port=port)


@cli.command("runs")
@click.option("--limit", default=10)
@click.option("--status", default=None)
@click.option("--db", default=None)
def list_runs(limit, status, db):
    """List recent runs."""
    cfg = load_config()
    db_path = db or cfg.get("db_path", "agenttrace.db")

    async def _list():
        conn = await init_db(db_path)
        runs = await get_runs(conn, status=status, limit=limit)
        await conn.close()
        return runs

    runs = asyncio.run(_list())
    for r in runs:
        click.echo(
            f"{r['id'][:8]}  {r['status']:8}  ${r['total_cost_usd']:.4f}"
            f"  {r['total_steps']} steps  {r['name']}"
        )


@cli.command("show")
@click.argument("run_id")
@click.option("--db", default=None)
def show_run(run_id, db):
    """Show step timeline for a run."""
    cfg = load_config()
    db_path = db or cfg.get("db_path", "agenttrace.db")

    async def _show():
        conn = await init_db(db_path)
        steps = await get_steps(conn, run_id)
        await conn.close()
        return steps

    steps = asyncio.run(_show())
    click.echo(f"Run: {run_id} — {len(steps)} steps")
    click.echo("─" * 60)
    for s in steps:
        status_icon = "✓" if s["status"] == "success" else "✗"
        click.echo(
            f"  {s['step_index']:3}  {s['type']:12}  "
            f"{(s.get('model') or ''):30}  "
            f"{s['tokens_in']+s['tokens_out']:6} tok  "
            f"{s['latency_ms']:6.0f}ms  ${s['cost_usd']:.5f}  {status_icon}"
        )


@cli.command("export")
@click.argument("run_id")
@click.option("--output", "-o", default=None)
@click.option("--db", default=None)
def export_run(run_id, output, db):
    """Export a run as JSON."""
    cfg = load_config()
    db_path = db or cfg.get("db_path", "agenttrace.db")

    async def _export():
        conn = await init_db(db_path)
        steps = await get_steps(conn, run_id)
        await conn.close()
        return steps

    steps = asyncio.run(_export())
    data = json.dumps({"run_id": run_id, "steps": steps}, indent=2)
    if output:
        with open(output, "w") as f:
            f.write(data)
        click.echo(f"Exported to {output}")
    else:
        click.echo(data)


@cli.command("prune")
@click.option("--older-than", default="7d", help="e.g. 7d, 30d")
@click.option("--db", default=None)
def prune(older_than, db):
    """Delete runs older than N days."""
    import re
    from datetime import datetime, timedelta, timezone
    cfg = load_config()
    db_path = db or cfg.get("db_path", "agenttrace.db")
    days = int(re.match(r"(\d+)d", older_than).group(1))
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()

    async def _prune():
        conn = await init_db(db_path)
        await conn.execute(
            "DELETE FROM steps WHERE run_id IN"
            " (SELECT id FROM runs WHERE started_at < ?)", (cutoff,)
        )
        await conn.execute("DELETE FROM runs WHERE started_at < ?", (cutoff,))
        await conn.commit()
        await conn.close()

    asyncio.run(_prune())
    click.echo(f"Pruned runs older than {older_than}")
