import React from "react";

export default function RunList({ runs, selected, onSelect }) {
  return (
    <div style={{ width: 220, borderRight: "1px solid #30363d",
                  overflowY: "auto", padding: "8px 0" }}>
      <div style={{ padding: "8px 12px", fontWeight: 600, color: "#7d8590",
                    fontSize: 11, textTransform: "uppercase", letterSpacing: 1 }}>
        Runs
      </div>
      {runs.map((r) => (
        <div key={r.id} onClick={() => onSelect(r)}
          style={{
            padding: "8px 12px", cursor: "pointer",
            background: selected?.id === r.id ? "#161b22" : "transparent",
            borderLeft: `3px solid ${r.status === "error" ? "#f85149" :
                          r.status === "success" ? "#3fb950" : "#58a6ff"}`,
          }}>
          <div style={{ fontWeight: 500, overflow: "hidden",
                        textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
            {r.name?.slice(0, 22) || r.id.slice(0, 8)}
          </div>
          <div style={{ color: "#7d8590", fontSize: 11, marginTop: 2 }}>
            ${(r.total_cost_usd || 0).toFixed(4)} · {r.total_steps} steps
          </div>
        </div>
      ))}
      {runs.length === 0 && (
        <div style={{ padding: "12px", color: "#7d8590", fontSize: 12 }}>
          No runs yet. Import agenttrace and run an agent.
        </div>
      )}
    </div>
  );
}
