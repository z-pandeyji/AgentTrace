import React from "react";
export default function StepDetail({ step }) {
  if (!step) return (
    <div style={{ width: 320, borderLeft: "1px solid #30363d",
                  padding: 16, color: "#7d8590" }}>
      Click a step to inspect it.
    </div>
  );
  return (
    <div style={{ width: 320, borderLeft: "1px solid #30363d",
                  overflowY: "auto", padding: 16, fontSize: 12 }}>
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 8 }}>
        Step {step.step_index} — {step.type}
      </div>
      <div style={{ color: "#7d8590" }}>Model: {step.model || "—"}</div>
      <div style={{ color: "#7d8590" }}>
        Tokens: {step.tokens_in} in / {step.tokens_out} out
      </div>
      <div style={{ color: "#7d8590" }}>
        Cost: ${(step.cost_usd || 0).toFixed(6)}
      </div>
    </div>
  );
}
