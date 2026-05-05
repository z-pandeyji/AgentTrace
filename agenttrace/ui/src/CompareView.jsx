import React, { useState, useEffect } from "react";

export default function CompareView({ runA, runB }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!runA || !runB) { setData(null); return; }
    setLoading(true);
    setError(null);
    fetch(`/api/compare/${runA}/${runB}`)
      .then((r) => r.json())
      .then((d) => { setData(d); setLoading(false); })
      .catch((e) => { setError(e.message); setLoading(false); });
  }, [runA, runB]);

  if (loading) {
    return (
      <div style={{ padding: 16, color: "#7d8590", fontSize: 12 }}>
        Loading comparison...
      </div>
    );
  }
  if (error) {
    return (
      <div style={{ padding: 16, color: "#f85149", fontSize: 12 }}>
        Error: {error}
      </div>
    );
  }
  if (!data) return null;

  const totalA = data.steps_a.reduce((s, x) => s + (x.cost_usd || 0), 0);
  const totalB = data.steps_b.reduce((s, x) => s + (x.cost_usd || 0), 0);
  const replayedB = data.steps_b.filter((s) => s.status === "replayed");
  const savedCost = replayedB.reduce((s, x) => s + (x.cost_usd || 0), 0);

  const STATUS_COLOR = { success: "#3fb950", error: "#f85149",
                         replayed: "#58a6ff", skipped: "#7d8590" };

  return (
    <div style={{ padding: 14, fontSize: 12 }}>
      {/* Summary */}
      <div style={{
        background: "#0d1117", border: "1px solid #21262d",
        borderRadius: 6, padding: "10px 12px", marginBottom: 12,
      }}>
        <div style={{ color: "#7d8590", marginBottom: 4 }}>Comparison summary</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          <div style={{ color: "#e6edf3" }}>
            Run A cost: <span style={{ color: "#f85149" }}>${totalA.toFixed(5)}</span>
          </div>
          <div style={{ color: "#e6edf3" }}>
            Run B cost: <span style={{ color: "#3fb950" }}>${totalB.toFixed(5)}</span>
          </div>
          <div style={{ color: "#e6edf3" }}>
            Replayed (free): <span style={{ color: "#58a6ff" }}>
              {replayedB.length} steps · ${savedCost.toFixed(5)} saved
            </span>
          </div>
        </div>
      </div>

      {/* Side-by-side diff */}
      <div style={{ display: "flex", gap: 8 }}>
        {/* Column A */}
        <div style={{ flex: 1 }}>
          <div style={{ color: "#7d8590", marginBottom: 6, fontWeight: 600 }}>
            Run A ({data.steps_a.length} steps)
          </div>
          {data.steps_a.map((s) => {
            const diff = data.diff.find((d) => d.step_index === s.step_index);
            return (
              <div key={s.step_index}
                style={{
                  padding: "5px 7px", marginBottom: 2, borderRadius: 3,
                  border: "1px solid",
                  borderColor: diff?.changed ? "rgba(248,81,73,0.3)" : "rgba(63,185,80,0.2)",
                  background: diff?.changed ? "rgba(248,81,73,0.06)" : "rgba(63,185,80,0.04)",
                }}
              >
                <span style={{ color: "#7d8590", fontSize: 10 }}>#{s.step_index}</span>
                {" "}
                <span style={{ color: "#e6edf3" }}>{s.type}</span>
                <div style={{ color: "#7d8590", fontSize: 10, marginTop: 1 }}>
                  ${(s.cost_usd || 0).toFixed(4)}
                  {" · "}
                  <span style={{ color: STATUS_COLOR[s.status] || "#7d8590" }}>{s.status}</span>
                </div>
              </div>
            );
          })}
        </div>

        {/* Column B */}
        <div style={{ flex: 1 }}>
          <div style={{ color: "#7d8590", marginBottom: 6, fontWeight: 600 }}>
            Run B ({data.steps_b.length} steps)
          </div>
          {data.steps_b.map((s) => {
            const diff = data.diff.find((d) => d.step_index === s.step_index);
            const isReplayed = s.status === "replayed";
            return (
              <div key={s.step_index}
                style={{
                  padding: "5px 7px", marginBottom: 2, borderRadius: 3,
                  border: "1px solid",
                  borderColor: isReplayed
                    ? "rgba(88,166,255,0.3)"
                    : diff?.changed
                    ? "rgba(63,185,80,0.3)"
                    : "rgba(63,185,80,0.2)",
                  background: isReplayed
                    ? "rgba(88,166,255,0.06)"
                    : diff?.changed
                    ? "rgba(63,185,80,0.08)"
                    : "rgba(63,185,80,0.04)",
                }}
              >
                <span style={{ color: "#7d8590", fontSize: 10 }}>#{s.step_index}</span>
                {" "}
                <span style={{ color: "#e6edf3" }}>{s.type}</span>
                {isReplayed && (
                  <span style={{ color: "#58a6ff", fontSize: 10, marginLeft: 4 }}>
                    replayed
                  </span>
                )}
                <div style={{ color: "#7d8590", fontSize: 10, marginTop: 1 }}>
                  ${(s.cost_usd || 0).toFixed(4)}
                  {isReplayed && (
                    <span style={{ color: "#58a6ff" }}> (free)</span>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
