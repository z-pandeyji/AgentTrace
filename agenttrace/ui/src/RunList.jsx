import React, { useState } from "react";

const STATUS_COLOR = {
  error: "#f85149",
  success: "#3fb950",
  running: "#58a6ff",
  forked: "#8957e5",
};

export default function RunList({ runs, selected, onSelect, compareRun, onSetCompare }) {
  const [hoverId, setHoverId] = useState(null);

  return (
    <div
      style={{
        width: 230, borderRight: "1px solid #30363d",
        overflowY: "auto", display: "flex", flexDirection: "column",
      }}
    >
      {/* Header */}
      <div style={{
        padding: "10px 12px 6px", fontWeight: 600, color: "#7d8590",
        fontSize: 10, textTransform: "uppercase", letterSpacing: 1,
        borderBottom: "1px solid #21262d", flexShrink: 0,
      }}>
        Runs ({runs.length})
      </div>

      {/* Run items */}
      {runs.length === 0 && (
        <div style={{ padding: 14, color: "#7d8590", fontSize: 12 }}>
          No runs yet.
        </div>
      )}

      {runs.map((r) => {
        const isSelected = selected?.id === r.id;
        const isCompare = compareRun?.id === r.id;
        const isHovered = hoverId === r.id;

        return (
          <div
            key={r.id}
            onClick={() => onSelect(r)}
            onMouseEnter={() => setHoverId(r.id)}
            onMouseLeave={() => setHoverId(null)}
            style={{
              padding: "8px 10px 8px 12px",
              cursor: "pointer",
              background: isSelected
                ? "#161b22"
                : isHovered ? "rgba(255,255,255,0.03)"
                : "transparent",
              borderLeft: `3px solid ${STATUS_COLOR[r.status] || "#58a6ff"}`,
              borderBottom: "1px solid #21262d",
              position: "relative",
            }}
          >
            {/* Compare indicator */}
            {isCompare && (
              <div style={{
                position: "absolute", top: 4, right: 6,
                fontSize: 9, color: "#8957e5", fontWeight: 600,
                background: "rgba(137,87,229,0.15)", padding: "1px 5px", borderRadius: 3,
              }}>
                B
              </div>
            )}

            {/* Run name */}
            <div style={{
              fontWeight: 500, fontSize: 12, color: isSelected ? "#e6edf3" : "#c9d1d9",
              overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
              paddingRight: isCompare ? 24 : 0,
            }}>
              {r.name || r.id.slice(0, 12)}
            </div>

            {/* Metadata */}
            <div style={{ color: "#7d8590", fontSize: 11, marginTop: 2 }}>
              <span style={{ color: STATUS_COLOR[r.status] || "#7d8590" }}>
                {r.status}
              </span>
              {" · "}${(r.total_cost_usd || 0).toFixed(4)}
              {" · "}{r.total_steps} steps
            </div>

            {/* Pin as compare button (shown on hover for non-selected runs) */}
            {isHovered && !isSelected && (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onSetCompare?.(isCompare ? null : r);
                }}
                style={{
                  marginTop: 4, fontSize: 10, padding: "1px 6px",
                  background: isCompare ? "rgba(137,87,229,0.15)" : "transparent",
                  border: `1px solid ${isCompare ? "#8957e5" : "#30363d"}`,
                  color: isCompare ? "#8957e5" : "#7d8590",
                  cursor: "pointer", borderRadius: 3,
                }}
              >
                {isCompare ? "Unpin compare" : "Pin as B"}
              </button>
            )}
          </div>
        );
      })}
    </div>
  );
}
