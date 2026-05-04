import React from "react";
export default function ForkModal({ step, runId, onClose }) {
  return (
    <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.7)",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  zIndex: 100 }}>
      <div style={{ background: "#161b22", border: "1px solid #30363d",
                    borderRadius: 8, padding: 24, width: 400, color: "#e6edf3" }}>
        <div style={{ fontWeight: 600, marginBottom: 12 }}>
          Fork from step {step.step_index}
        </div>
        <button onClick={onClose}
          style={{ padding: "6px 14px", background: "#238636",
                   border: "none", color: "#fff", cursor: "pointer",
                   borderRadius: 4 }}>
          Close
        </button>
      </div>
    </div>
  );
}
