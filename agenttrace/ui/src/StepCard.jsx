import React, { useState } from "react";

const TYPE_STYLE = {
  llm:         { border: "#185FA5", icon: "🧠" },
  tool_call:   { border: "#639922", icon: "🔧" },
  tool_result: { border: "#854F0B", icon: "📦" },
  decision:    { border: "#8957e5", icon: "🔀" },
  error:       { border: "#A32D2D", icon: "✗"  },
};

const SHORT_MODEL = (m) => {
  if (!m) return "";
  // "claude-sonnet-4-20250514" → "claude-sonnet-4"
  // "gpt-4o" → "gpt-4o"
  const parts = m.split("-");
  return parts.length > 3 ? parts.slice(0, 3).join("-") : m;
};

export default function StepCard({ step, isSelected, onSelect, onFork }) {
  const [hover, setHover] = useState(false);
  const styleKey = step.status === "error" ? "error" : step.type;
  const s = TYPE_STYLE[styleKey] || TYPE_STYLE.llm;

  const bg = isSelected
    ? "rgba(88,166,255,0.08)"
    : hover
    ? "rgba(255,255,255,0.04)"
    : "transparent";

  return (
    <div
      onClick={() => onSelect(step)}
      onMouseEnter={() => setHover(true)}
      onMouseLeave={() => setHover(false)}
      style={{
        borderLeft: `3px solid ${s.border}`,
        background: bg,
        padding: "9px 12px",
        marginBottom: 2,
        borderRadius: "0 6px 6px 0",
        cursor: "pointer",
        opacity: step.status === "replayed" ? 0.55 : 1,
        transition: "background 0.1s",
      }}
    >
      {/* Row 1: step index + type + model + cost */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ color: "#e6edf3", fontSize: 12 }}>
          <span style={{ color: "#7d8590", fontSize: 10, marginRight: 6 }}>
            #{step.step_index}
          </span>
          {s.icon} {step.type}
          {step.model && (
            <span style={{ color: "#7d8590", fontSize: 11 }}>
              {" "}· {SHORT_MODEL(step.model)}
            </span>
          )}
          {step.status === "replayed" && (
            <span style={{ color: "#58a6ff", fontSize: 10, marginLeft: 6 }}>
              [replayed]
            </span>
          )}
        </span>
        <span style={{ color: "#7d8590", fontSize: 11, flexShrink: 0, marginLeft: 8 }}>
          ${(step.cost_usd || 0).toFixed(4)}
        </span>
      </div>

      {/* Row 2: tokens + latency */}
      <div style={{ fontSize: 11, color: "#7d8590", marginTop: 3 }}>
        {(step.tokens_in || 0) + (step.tokens_out || 0)} tok
        {step.tokens_in ? ` (${step.tokens_in}↑ ${step.tokens_out}↓)` : ""}
        {" · "}
        {(step.latency_ms || 0).toFixed(0)}ms
      </div>

      {/* Error message inline */}
      {step.status === "error" && step.error_message && (
        <div style={{ color: "#f85149", fontSize: 11, marginTop: 3,
                      overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {step.error_message}
        </div>
      )}

      {/* Fork button */}
      <button
        onClick={(e) => { e.stopPropagation(); onFork(step); }}
        style={{
          marginTop: 5, fontSize: 10, padding: "2px 8px",
          background: "transparent",
          border: "1px solid #30363d",
          color: "#58a6ff",
          cursor: "pointer",
          borderRadius: 3,
          transition: "border-color 0.15s, background 0.15s",
        }}
        onMouseEnter={(e) => {
          e.currentTarget.style.borderColor = "#58a6ff";
          e.currentTarget.style.background = "rgba(88,166,255,0.1)";
        }}
        onMouseLeave={(e) => {
          e.currentTarget.style.borderColor = "#30363d";
          e.currentTarget.style.background = "transparent";
        }}
      >
        Fork ↗
      </button>
    </div>
  );
}
