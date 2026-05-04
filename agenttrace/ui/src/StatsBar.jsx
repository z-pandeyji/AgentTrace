import React from "react";

export default function StatsBar({ run }) {
  if (!run) {
    return (
      <div style={{ height: 36, background: "#161b22",
                    borderBottom: "1px solid #30363d",
                    display: "flex", alignItems: "center",
                    padding: "0 16px", color: "#7d8590", fontSize: 12,
                    fontWeight: 600 }}>
        AgentTrace
      </div>
    );
  }
  const statusColor = run.status === "error" ? "#f85149"
    : run.status === "success" ? "#3fb950" : "#58a6ff";
  return (
    <div style={{ height: 36, background: "#161b22",
                  borderBottom: "1px solid #30363d",
                  display: "flex", alignItems: "center",
                  padding: "0 16px", gap: 24, fontSize: 12 }}>
      <span style={{ fontWeight: 600, color: "#e6edf3" }}>{run.name}</span>
      <span style={{ color: "#7d8590" }}>
        Status: <span style={{ color: statusColor }}>{run.status}</span>
      </span>
      <span style={{ color: "#7d8590" }}>
        Cost: ${(run.total_cost_usd || 0).toFixed(4)}
      </span>
      <span style={{ color: "#7d8590" }}>Steps: {run.total_steps}</span>
    </div>
  );
}
