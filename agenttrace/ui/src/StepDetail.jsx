import React, { useState, useEffect } from "react";

export default function StepDetail({ step, runId }) {
  const [full, setFull] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!step || !runId) { setFull(null); return; }
    setLoading(true);
    fetch(`/api/runs/${runId}/steps/${step.step_index}/full`)
      .then((r) => r.json())
      .then((data) => { setFull(data); setLoading(false); })
      .catch(() => { setFull(step); setLoading(false); });
  }, [step?.id, runId]);

  if (!step) {
    return (
      <div style={{
        width: 340, borderLeft: "1px solid #30363d",
        padding: 16, color: "#7d8590", fontSize: 12
      }}>
        Click a step to inspect it.
      </div>
    );
  }

  const data = full || step;

  const fmt = (v) => {
    if (v == null) return "—";
    try {
      const parsed = JSON.parse(v);
      return JSON.stringify(parsed, null, 2);
    } catch {
      return String(v);
    }
  };

  return (
    <div style={{
      width: 340, borderLeft: "1px solid #30363d",
      overflowY: "auto", padding: 16, fontSize: 12,
      display: "flex", flexDirection: "column", gap: 0,
    }}>
      {/* Header */}
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 12, fontSize: 13 }}>
        Step {data.step_index} — {data.type}
        {loading && (
          <span style={{ color: "#7d8590", fontWeight: 400, fontSize: 11, marginLeft: 8 }}>
            loading...
          </span>
        )}
      </div>

      {/* Metadata row */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: "4px 16px",
                    color: "#7d8590", marginBottom: 12 }}>
        {data.model && <span>Model: <span style={{ color: "#e6edf3" }}>{data.model}</span></span>}
        <span>In: <span style={{ color: "#e6edf3" }}>{data.tokens_in ?? 0}</span> tok</span>
        <span>Out: <span style={{ color: "#e6edf3" }}>{data.tokens_out ?? 0}</span> tok</span>
        <span>Cost: <span style={{ color: "#e6edf3" }}>${(data.cost_usd || 0).toFixed(6)}</span></span>
        <span>Latency: <span style={{ color: "#e6edf3" }}>{(data.latency_ms || 0).toFixed(0)}ms</span></span>
        <span>Status: <span style={{
          color: data.status === "error" ? "#f85149"
               : data.status === "replayed" ? "#58a6ff" : "#3fb950"
        }}>{data.status}</span></span>
      </div>

      {/* Error message */}
      {data.error_message && (
        <div style={{ background: "rgba(248,81,73,0.1)", border: "1px solid #f85149",
                      borderRadius: 4, padding: "6px 8px", marginBottom: 12,
                      color: "#f85149", fontSize: 11 }}>
          {data.error_message}
        </div>
      )}

      {/* Prompt */}
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 4 }}>Prompt</div>
      <pre style={{
        background: "#0d1117", padding: 10, borderRadius: 4,
        overflowX: "auto", whiteSpace: "pre-wrap", wordBreak: "break-word",
        marginBottom: 12, color: "#e6edf3", fontSize: 11,
        border: "1px solid #21262d", maxHeight: 280, overflowY: "auto",
        flex: "none",
      }}>
        {fmt(data.input)}
      </pre>

      {/* Response */}
      <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 4 }}>Response</div>
      <pre style={{
        background: "#0d1117", padding: 10, borderRadius: 4,
        overflowX: "auto", whiteSpace: "pre-wrap", wordBreak: "break-word",
        color: "#e6edf3", fontSize: 11,
        border: "1px solid #21262d", maxHeight: 280, overflowY: "auto",
        flex: "none",
      }}>
        {fmt(data.output)}
      </pre>
    </div>
  );
}
