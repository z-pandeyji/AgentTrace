"""
Research agent — shown to camera during demo recording.
This is the "before" view: a normal agent script with ONE addition.
"""
import agenttrace                          # ← the only new line

import anthropic

client = anthropic.Anthropic()

STEPS = [
    "What are the key facts about AI safety in 2026?",
    "Identify the top 3 research organisations leading this space.",
    "What technical approaches are most promising?",
    "Summarise the regulatory landscape globally.",
    "Draft a 2-paragraph executive summary.",
    "Add citations and verify all claims.",    # step 5 — will fail
    "Format as a markdown report.",
    "Final review and output.",
]


def research_agent(topic: str) -> None:
    print(f"\nResearching: {topic}\n")
    messages = [{"role": "user", "content": f"You are a research assistant. Topic: {topic}"}]

    for i, instruction in enumerate(STEPS):
        print(f"  [{i}] {instruction[:55]}...")
        messages.append({"role": "user", "content": instruction})
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=300,
            messages=messages,
        )
        text = response.content[0].text
        print(f"       → {text[:80]}...")
        messages.append({"role": "assistant", "content": text})

    print("\nDone.")


if __name__ == "__main__":
    research_agent("AI safety trends in 2026")
