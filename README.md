# AgentTrace

**Chrome DevTools for AI Agents**  
Record. Replay. Fork. Fix.

---

## 🚀 Why

LLM agents are expensive to debug and iterate.

- One change → re-run everything  
- One bug → dig through logs  
- One experiment → pay full cost again  

**AgentTrace lets you re-run only what changed.**

---

## ⚡ Key Idea

> Don’t recompute what you already paid for.

---

## ⚡ Quick Start

```bash
pip install agenttrace
# In your python code: import agenttrace
python my_agent.py
agenttrace serve
```

Open → `http://localhost:8100`

## 🔥 What You Get

- Full trace of every LLM + tool call
- Step-by-step timeline (tokens, cost, latency)
- Fork from any step and re-run
- Compare runs side-by-side
- Live streaming execution

## 🎯 Example

- Formatter step: 1200+ tokens
- Changed one instruction
- Re-ran one step

**Result:**
- 65% cost reduction
- $0.028 → $0.002
- Same pipeline. Less cost

## ⚡ Before vs After

| Problem | Before | After |
| :--- | :--- | :--- |
| **Debugging** | Logs | Visual timeline |
| **Cost analysis** | Guesswork | Per-step cost |
| **Prompt testing** | Full re-run | Fork + replay |

## 🎥 Demo

[https://youtu.be/zOZUBSrUubg](https://youtu.be/zOZUBSrUubg)

## 🧩 Supports

- OpenAI
- Anthropic
- Any Python agent

## 📜 License
MIT
