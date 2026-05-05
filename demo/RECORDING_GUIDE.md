# AgentTrace Demo Recording Guide
## 60-90 second LinkedIn video

---

## Before You Start Recording

### One-time setup (do this BEFORE opening screen recorder)

**Terminal 1 — prepare the demo DB:**
```
cd E:/2026-/Part-7
del agenttrace_demo.db      # (Windows — delete any old demo DB)
python demo/run_demo.py     # runs the agent, fails at step 5, seeds the DB
```

You should see 5 steps succeed and step 5 fail with RateLimitError. The DB is now seeded.

**Terminal 2 — start the dashboard:**
```
agenttrace serve --db agenttrace_demo.db
```

Browser opens → go to http://localhost:8100 — you should see one failed run listed.

**Editor — open demo/agent.py** in VS Code (or any editor with a clean dark theme).

### Recording setup checklist
- [ ] Screen recorder open (OBS / Loom / Camtasia)
- [ ] Terminal font size: 16+ (readable on mobile)
- [ ] Browser zoom: 110%
- [ ] VS Code font size: 16
- [ ] Close all notifications (Slack, email, etc.)
- [ ] Hide taskbar (fullscreen or auto-hide)
- [ ] Microphone test done

---

## Shot-by-Shot Script

---

### 0:00 – 0:10 | Show the agent code

**Screen:** VS Code with `demo/agent.py` open

**Narration (voice or caption):**
> "This is a normal research agent. 15 lines of Python. The only thing I added was this one line — `import agenttrace`. That's it. Everything is traced automatically."

**What to show:**
- Scroll slowly from top to bottom of `agent.py`
- Pause on line 4: `import agenttrace  # ← the only new line`
- Hover over the STEPS list briefly

---

### 0:10 – 0:25 | Run the agent — it fails

**Screen:** Switch to Terminal 1 (already has the demo run output from setup)

Or run it live:
```
python demo/run_demo.py
```

**Narration:**
> "The agent runs 8 steps. Watch — it gets to step 5 and hits a rate limit. Steps 0-4 completed fine. Step 5 crashes. I have no idea what happened at step 2."

**What to show:**
- Terminal output scrolling: steps 0–4 showing `>>` responses
- Step 5 showing the ERROR line
- Let it sit there for a moment — "this is where most developers are stuck"

---

### 0:25 – 0:40 | Open the dashboard, inspect the timeline

**Screen:** Switch to browser at http://localhost:8100

**Narration:**
> "I open AgentTrace. One click — I can see every step."

**What to show:**
1. Run list on the left — red dot, the failed run
2. Click the run → timeline appears in the middle panel
3. Steps 0–4: green cards. Step 5: red card.
4. Slow scroll down the timeline
5. Click step 5 (the red one) → right panel shows full prompt + error message

**Key line to say:**
> "I can see the exact prompt that caused the failure, the tokens used per step, and the cost of each step. Not just the total — per step."

---

### 0:40 – 0:55 | Fork from step 4 — edit the prompt

**Screen:** Still in the dashboard, step 4 card visible

**Narration:**
> "Instead of re-running the whole thing from scratch — wasting 5 API calls and 2 minutes — I fork from step 4. I edit just that one prompt."

**What to show:**
1. Click "Fork ↗" on step 4's card → ForkModal opens
2. The textarea shows the original prompt: `"Add citations and verify all claims."`
3. Edit it — type something like: `"Add citations and verify claims. Be concise — max 3 citations."`
4. Click "Re-run from here"

---

### 0:55 – 1:10 | Watch the replay — steps 0–3 instant, step 4+ live

**Screen:** A new run appears in the run list on the left (might need to click refresh or wait)

**Narration:**
> "Watch this. Steps 0 to 3 — replayed instantly from the log. No API calls. Zero cost. Step 4 onwards — live execution, with the new prompt."

**What to show:**
- The new run selected — steps 0–3 appear grayed out / dimmed with "[replayed]" badge
- Steps 4+ appear in normal green
- The run completes with status: success (green dot in run list)

---

### 1:10 – 1:20 | Compare the two runs

**Screen:** Dashboard, both runs visible in run list

**Narration:**
> "I compare the original vs the forked run. Steps 0-3: identical cost, identical output. Step 4 onwards: different path. I paid zero dollars to re-run steps 0-3."

**What to show:**
- Click the compare icon (or use CompareView if wired up)
- Two columns: original steps vs forked steps
- First 4 rows: green (unchanged), step 4 onwards: orange/different

---

### 1:20 – 1:30 | Stats view + CLI — wrap up

**Screen:** Switch to the stats for the forked run (click the stats area or show the terminal)

**Narration:**
> "One more thing — cost per step. This bar is step 3. It used 3x the tokens of any other step. That's the one to optimise. And if you prefer the terminal—"

Switch to terminal:
```
agenttrace runs --db agenttrace_demo.db
agenttrace show <run_id> --db agenttrace_demo.db
```

**Narration:**
> "— full CLI. AgentTrace. One import. Every run. No restarts."

**End frame:** Terminal showing the step table with costs, then cut.

---

## Tips for the Recording

### Pacing
- Speak slower than you think you need to
- Pause 1 second after every key action before speaking
- The fork moment (0:40–0:55) is the hero — slow down there

### Captions (recommended)
Add 3-4 text captions on screen at key moments:
- `import agenttrace  # the only change` → 0:05
- `Step 5: RateLimitError` → 0:20
- `Fork from step 4 → $0.00 for steps 0-3` → 1:15
- `One import. Every run traced.` → end card

### Background music
Subtle lo-fi at 15% volume. Cut it out during the fork moment.

### Thumbnail
- Split screen: left = messy terminal with error, right = clean dashboard timeline
- Text: "Debug AI agents in 30 seconds"
- Red highlight on the error step

---

## LinkedIn Post Template

```
What I built last week — Part 7

Debugging an AI agent that fails at step 14 of 20:
- Re-run from scratch: $0.40, 3 minutes, guessing
- With AgentTrace: click step 13, fork, re-run from there: $0.03, 5 seconds

One import. Zero code changes. Every LLM call traced.

Three things that made it work:

1. Monkey-patch, don't wrap.
Developers won't refactor their code to use your tool.
AgentTrace patches the Anthropic and OpenAI SDKs at import time.
`import agenttrace` — done.

2. Fork replays tool results, doesn't re-execute them.
When you fork from step 8, steps 0-7 come from the log.
Tools don't re-run. No duplicate emails, no duplicate API calls.
Only the new LLM path executes.

3. Cost-per-step changes debugging entirely.
Most runs have 2-3 steps that burn 80% of tokens.
The dashboard shows it instantly.
You see the problem before you re-run.

Also: WebSocket live streaming, CLI, run comparison, SQLite history.

Repo: [link]

Looking for Software Developer roles (Backend / AI / Full Stack).
```

---

## Quick Reference — Commands During Recording

```bash
# Seed the demo DB (run before recording)
python demo/run_demo.py

# Start dashboard
agenttrace serve --db agenttrace_demo.db

# CLI shots (at the end of recording)
agenttrace runs --db agenttrace_demo.db
agenttrace show <paste-run-id> --db agenttrace_demo.db
```
