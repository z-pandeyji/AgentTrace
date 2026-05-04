import React from "react";

const TYPE_STYLE = {
  llm:         { bg: "#E6F1FB", border: "#185FA5", icon: "🧠" },
  tool_call:   { bg: "#EAF3DE", border: "#639922", icon: "🔧" },
  tool_result: { bg: "#FAEEDA", border: "#854F0B", icon: "📦" },
  error:       { bg: "#FCEBEB", border: "#A32D2D", icon: "✗"  },
};

export default function StepCard({ step, isSelected, onSelect, onFork }) {
  const key = step.status === "error" ? "error" : step.type;
  const style = TYPE_STYLE[key] || TYPE_STYLE.llm;
  return (
    <div onClick={() => onSelect(step)}
      style={{
        borderLeft: `3px solid ${style.border}`,
        background: isSelected ? style.bg : "rgba(255,255,255,0.02)",
        padding: "10px 14px", marginBottom: 2,
        borderRadius: "0 6px 6px 0", cursor: "pointer",
        opacity: step.status === "replayed" ? 0.5 : 1,
        transition: "background 0.1s",
      }}>
      <div style={{ display: "flex", justifyContent: "space-between",
                    alignItems: "center" }}>
        <span style={{ color: "#e6edf3" }}>
          {style.icon} {step.type}
          {step.model ? ` — ${step.model.split("-").slice(0, 2).join("-")}` : ""}
          {step.status === "replayed" && (
            <span style={{ color: "#7d8590", fontSize: 10 }}> [replayed]</span>
          )}
        </span>
        <span style={{ color: "#7d8590", fontSize: 11 }}>
          ${(step.cost_usd || 0).toFixed(4)}
        </span>
      </div>
      <div style={{ fontSize: 11, color: "#7d8590", marginTop: 3 }}>
        {(step.tokens_in || 0) + (step.tokens_out || 0)} tok ·{" "}
        {(step.latency_ms || 0).toFixed(0)}ms
      </div>
      {step.status === "error" && (
        <div style={{ color: "#f85149", fontSize: 11, marginTop: 3 }}>
          {step.error_message}
        </div>
      )}
      <button
        onClick={(e) => { e.stopPropagation(); onFork(step); }}
        style={{ marginTop: 4, fontSize: 10, padding: "2px 6px",
                 background: "transparent", border: "1px solid #30363d",
                 color: "#58a6ff", cursor: "pointer", borderRadius: 3 }}>
        Fork ↗
      </button>
    </div>
  );
}
