import React from "react";

export default function StepDetail({ step }) {
  if (!step) {
    return (
      <div style={{ width: 320, borderLeft: "1px solid #30363d",
                    padding: 16, color: "#7d8590", fontSize: 12 }}>
        Click a step to inspect it.
      </div>
    );
  }
  const fmt = (v) => {
    if (v == null) return "—";
    try { return JSON.stringify(JSON.parse(v), null, 2); } catch { return String(v); }
  };
  return (
    <div style={{ width: 320, borderLeft: "1px solid #30363d",
                  overflowY: "auto", padding: 16, fontSize: 12 }}>
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 12 }}>
        Step {step.step_index} — {step.type}
      </div>
      <div style={{ color: "#7d8590", marginBottom: 4 }}>
        Model: {step.model || "—"}
      </div>
      <div style={{ color: "#7d8590", marginBottom: 4 }}>
        Tokens: {step.tokens_in} in / {step.tokens_out} out
      </div>
      <div style={{ color: "#7d8590", marginBottom: 12 }}>
        Cost: ${(step.cost_usd || 0).toFixed(6)} ·{" "}
        Latency: {(step.latency_ms || 0).toFixed(0)}ms
      </div>
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 4 }}>
        Prompt
      </div>
      <pre style={{ background: "#161b22", padding: 8, borderRadius: 4,
                    overflowX: "auto", whiteSpace: "pre-wrap",
                    marginBottom: 12, color: "#e6edf3", fontSize: 11 }}>
        {fmt(step.input)}
      </pre>
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 4 }}>
        Response
      </div>
      <pre style={{ background: "#161b22", padding: 8, borderRadius: 4,
                    overflowX: "auto", whiteSpace: "pre-wrap",
                    color: "#e6edf3", fontSize: 11 }}>
        {fmt(step.output)}
      </pre>
    </div>
  );
}
