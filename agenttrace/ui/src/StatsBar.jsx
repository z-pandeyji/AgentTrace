import React from "react";

export default function StatsBar({ run, onRefresh }) {
  if (!run) {
    return (
      <div
        style={{
          height: 40, background: "#161b22", borderBottom: "1px solid #30363d",
          display: "flex", alignItems: "center", justifyContent: "space-between",
          padding: "0 16px",
        }}
      >
        <span style={{ fontWeight: 700, color: "#58a6ff", fontSize: 13, letterSpacing: 0.5 }}>
          AgentTrace
        </span>
        <button
          onClick={onRefresh}
          title="Refresh run list"
          style={{
            background: "transparent", border: "1px solid #30363d",
            color: "#7d8590", cursor: "pointer", borderRadius: 4,
            padding: "3px 10px", fontSize: 11,
          }}
        >
          ↻ Refresh
        </button>
      </div>
    );
  }

  const statusColor =
    run.status === "error" ? "#f85149" :
    run.status === "success" ? "#3fb950" : "#58a6ff";

  return (
    <div
      style={{
        height: 40, background: "#161b22", borderBottom: "1px solid #30363d",
        display: "flex", alignItems: "center", justifyContent: "space-between",
        padding: "0 16px",
      }}
    >
      {/* Left: run info */}
      <div style={{ display: "flex", alignItems: "center", gap: 20, fontSize: 12, overflow: "hidden" }}>
        <span style={{ fontWeight: 600, color: "#e6edf3", whiteSpace: "nowrap",
                       overflow: "hidden", textOverflow: "ellipsis", maxWidth: 260 }}>
          {run.name}
        </span>
        <span style={{ color: "#7d8590", whiteSpace: "nowrap" }}>
          Status:{" "}
          <span style={{ color: statusColor, fontWeight: 500 }}>{run.status}</span>
        </span>
        <span style={{ color: "#7d8590", whiteSpace: "nowrap" }}>
          Cost: <span style={{ color: "#e6edf3" }}>${(run.total_cost_usd || 0).toFixed(5)}</span>
        </span>
        <span style={{ color: "#7d8590", whiteSpace: "nowrap" }}>
          Steps: <span style={{ color: "#e6edf3" }}>{run.total_steps}</span>
        </span>
        <span style={{ color: "#7d8590", whiteSpace: "nowrap" }}>
          Tokens: <span style={{ color: "#e6edf3" }}>{(run.total_tokens || 0).toLocaleString()}</span>
        </span>
      </div>

      {/* Right: refresh */}
      <button
        onClick={onRefresh}
        title="Refresh run list"
        style={{
          background: "transparent", border: "1px solid #30363d",
          color: "#7d8590", cursor: "pointer", borderRadius: 4,
          padding: "3px 10px", fontSize: 11, flexShrink: 0, marginLeft: 12,
        }}
      >
        ↻ Refresh
      </button>
    </div>
  );
}
