import React, { useState } from "react";

export default function CompareView({ runA, runB }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  if (!runA || !runB) return null;

  const load = async () => {
    setLoading(true);
    try {
      const r = await fetch(`/api/compare/${runA}/${runB}`);
      setData(await r.json());
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 16 }}>
      <button onClick={load} disabled={loading}
        style={{ padding: "6px 14px", background: "#21262d",
                 border: "1px solid #30363d", color: "#e6edf3",
                 cursor: "pointer", borderRadius: 4, marginBottom: 12 }}>
        {loading ? "Loading…" : "Compare runs"}
      </button>
      {data && (
        <div style={{ display: "flex", gap: 16, fontSize: 12 }}>
          <div style={{ flex: 1 }}>
            <div style={{ color: "#7d8590", marginBottom: 4 }}>Run A</div>
            {data.steps_a.map((s) => {
              const d = data.diff.find((d) => d.step_index === s.step_index);
              return (
                <div key={s.step_index}
                  style={{ padding: "4px 8px", marginBottom: 2, borderRadius: 3,
                           background: d?.changed
                             ? "rgba(248,81,73,0.1)" : "rgba(63,185,80,0.05)" }}>
                  {s.step_index} · {s.type} · ${(s.cost_usd || 0).toFixed(4)}
                </div>
              );
            })}
          </div>
          <div style={{ flex: 1 }}>
            <div style={{ color: "#7d8590", marginBottom: 4 }}>Run B</div>
            {data.steps_b.map((s) => (
              <div key={s.step_index}
                style={{ padding: "4px 8px", marginBottom: 2, borderRadius: 3,
                         background: s.status === "replayed"
                           ? "rgba(88,166,255,0.08)"
                           : "rgba(63,185,80,0.05)" }}>
                {s.step_index} · {s.type}
                {s.status === "replayed" && " [replayed]"}
                {" "}· ${(s.cost_usd || 0).toFixed(4)}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
