"""
Self-contained demo runner — works without a real API key.
Produces realistic terminal output and populates the AgentTrace dashboard.

Usage:
    python demo/run_demo.py

What it does:
    1. Seeds a fresh DB with the demo run
    2. Runs the agent with mock Anthropic responses
    3. Simulates a RateLimitError at step 5
    4. Prints realistic terminal output
    5. Leaves everything in agenttrace_demo.db ready for the dashboard
"""

import asyncio
import sys
import time
import uuid
from unittest.mock import MagicMock

# ── Mock responses — realistic-looking text per step ─────────────────────────

MOCK_RESPONSES = [
    "AI safety in 2026 remains a critical concern. Key facts: (1) frontier models "
    "now exceed human expert performance on most cognitive benchmarks, (2) alignment "
    "research has accelerated following the GPT-5 incident in late 2025, (3) governments "
    "in 47 countries have enacted AI-specific legislation.",

    "The top 3 research organisations are: (1) Anthropic — leading Constitutional AI "
    "and interpretability research, (2) DeepMind Safety Team — focusing on scalable "
    "oversight and reward modelling, (3) MIRI — advancing mathematical foundations "
    "of agent alignment.",

    "Most promising technical approaches: (1) Mechanistic interpretability — understanding "
    "internal model circuits, (2) RLHF variants with debate and amplification, "
    "(3) Formal verification of model behaviour under distribution shift, "
    "(4) Sparse autoencoders for feature extraction.",

    "Regulatory landscape: EU AI Act fully enforced since Jan 2026 (risk-tiered), "
    "US Executive Order 14410 mandates safety evals for frontier models, China's "
    "AIGC regulations cover generative systems. G7 Hiroshima AI Code updated Q1 2026 "
    "with binding commitments from 12 labs.",

    "Executive Summary: AI safety has matured from an academic concern to a central "
    "industry priority in 2026. Following several high-profile capability demonstrations, "
    "regulatory bodies worldwide have enacted binding frameworks while leading labs "
    "have substantially increased safety research budgets.\n\n"
    "The field now benefits from a convergence of interpretability breakthroughs, "
    "improved oversight techniques, and multi-stakeholder governance structures — "
    "creating cautious optimism that advanced AI systems can be deployed safely.",
]

STEPS = [
    "What are the key facts about AI safety in 2026?",
    "Identify the top 3 research organisations leading this space.",
    "What technical approaches are most promising?",
    "Summarise the regulatory landscape globally.",
    "Draft a 2-paragraph executive summary.",
    "Add citations and verify all claims.",    # ← step 5 fails
    "Format as a markdown report.",
    "Final review and output.",
]

import os, tempfile as _tmp
DB_PATH = os.environ.get("DEMO_DB", "agenttrace_demo.db")
RUN_ID = f"demo-{uuid.uuid4().hex[:8]}"
RUN_NAME = "AI Safety Research — 2026 Report"


# ── Inject mock before importing agenttrace ───────────────────────────────────

import anthropic

_call_count = [0]

def _mock_create(self, *args, **kwargs):
    _call_count[0] += 1
    step = _call_count[0] - 1

    if step == 5:
        raise anthropic.RateLimitError(
            "Rate limit exceeded — too many requests in 60s",
            response=MagicMock(status_code=429),
            body={"error": {"type": "rate_limit_error",
                            "message": "Rate limit exceeded"}},
        )

    resp = MagicMock()
    resp.model = "claude-sonnet-4-20250514"
    block = MagicMock()
    block.type = "text"
    block.text = MOCK_RESPONSES[step] if step < len(MOCK_RESPONSES) else "Done."
    resp.content = [block]
    resp.usage.input_tokens = 180 + step * 120
    resp.usage.output_tokens = 90 + step * 40
    return resp

# Patch BEFORE importing agenttrace so the tracer wraps our mock
anthropic.resources.messages.Messages.create = _mock_create

import agenttrace
from agenttrace.capture import setup, patch_anthropic, flush, reset
from agenttrace.context import start_run, end_run
from agenttrace.store import init_db, create_run, complete_run


# ── Run the agent ─────────────────────────────────────────────────────────────

async def main():
    print(f"\n{'='*60}")
    print(f"  AgentTrace Demo")
    print(f"  DB: {DB_PATH}")
    print(f"  Run ID: {RUN_ID}")
    print(f"{'='*60}\n")

    db = await init_db(DB_PATH)
    setup(DB_PATH)       # start background write thread
    patch_anthropic()    # wrap the (already-mocked) Anthropic create method
    await create_run(db, RUN_ID, RUN_NAME)
    start_run(RUN_ID)

    client = anthropic.Anthropic(api_key="demo-key")
    messages = [{"role": "user",
                 "content": "You are a research assistant. Topic: AI safety trends in 2026"}]

    print(f"Researching: AI safety trends in 2026\n")
    failed_at = None

    for i, instruction in enumerate(STEPS):
        print(f"  [{i}] {instruction[:58]}...")
        messages.append({"role": "user", "content": instruction})

        try:
            time.sleep(0.4)   # realistic pacing for the recording
            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=300,
                messages=messages,
            )
            text = response.content[0].text
            print(f"       >> {text[:85].strip()}...")
            messages.append({"role": "assistant", "content": text})

        except anthropic.RateLimitError as e:
            print(f"\n  ERROR at step {i}: RateLimitError - {e}")
            print("  Agent stopped. Open the dashboard to debug and fork from step 4.\n")
            failed_at = i
            break

    end_run(RUN_ID)
    final_status = "error" if failed_at is not None else "success"
    await complete_run(db, RUN_ID, final_status)
    flush()          # wait for all background writes to commit
    reset()          # restore original SDK method
    await db.close()

    print(f"\n{'='*60}")
    print(f"  Run complete - status: {final_status}")
    print(f"  Steps logged: {failed_at if failed_at else len(STEPS)}")
    print(f"{'='*60}")
    print(f"\n  Open the dashboard:")
    print(f"    agenttrace serve --db {DB_PATH}")
    print(f"    http://localhost:8100\n")


if __name__ == "__main__":
    asyncio.run(main())
