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
      .catch((e) => { setError(String(e)); setLoading(false); });
  }, [runA, runB]);

  if (loading) return <Msg>Loading comparison...</Msg>;
  if (error)   return <Msg color="#f85149">Error: {error}</Msg>;
  if (!data)   return null;

  const { steps_a, steps_b, diff, fork_step_index, summary } = data;

  return (
    <div style={{ padding: 14, fontSize: 12, display: "flex", flexDirection: "column", gap: 12 }}>

      {/* ── Summary banner ── */}
      <div style={{
        background: "#0d1117", border: "1px solid #21262d",
        borderRadius: 6, padding: "10px 14px",
      }}>
        <div style={{ color: "#7d8590", fontSize: 11, marginBottom: 6, fontWeight: 600,
                      textTransform: "uppercase", letterSpacing: 0.5 }}>
          Cost comparison
        </div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "4px 20px" }}>
          <Stat label="Run A total" value={`$${summary.cost_a.toFixed(5)}`} color="#f85149" />
          <Stat label="Run B total" value={`$${summary.cost_b.toFixed(5)}`} color="#3fb950" />
          <Stat label="Replayed free"
            value={`${summary.replayed_steps} steps · $${summary.replayed_cost_saved.toFixed(5)} saved`}
            color="#58a6ff" />
          <Stat
            label="Net delta"
            value={`${summary.cost_delta >= 0 ? "+" : ""}$${summary.cost_delta.toFixed(5)}`}
            color={summary.cost_delta < 0 ? "#3fb950" : "#f85149"}
          />
        </div>
      </div>

      {/* ── Fork point marker ── */}
      {fork_step_index != null && (
        <div style={{
          background: "rgba(137,87,229,0.1)", border: "1px solid rgba(137,87,229,0.35)",
          borderRadius: 4, padding: "5px 10px", color: "#8957e5", fontSize: 11,
        }}>
          Fork point: step #{fork_step_index} — steps before are replayed (free),
          steps at and after are new live execution.
        </div>
      )}

      {/* ── Side-by-side diff ── */}
      <div style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
        <Col title={`Run A  (${steps_a.length} steps)`}>
          {steps_a.map((s) => {
            const d = diff.find((d) => d.step_index === s.step_index);
            return <StepRow key={s.step_index} step={s} changed={d?.changed} side="a"
                            forkAt={fork_step_index} />;
          })}
        </Col>
        <Col title={`Run B  (${steps_b.length} steps)`}>
          {steps_b.map((s) => {
            const d = diff.find((d) => d.step_index === s.step_index);
            return <StepRow key={s.step_index} step={s} changed={d?.changed} side="b"
                            replayed={d?.replayed} forkAt={fork_step_index} />;
          })}
        </Col>
      </div>
    </div>
  );
}

// ── Sub-components ────────────────────────────────────────────────────────────

function Msg({ children, color = "#7d8590" }) {
  return <div style={{ padding: 16, color, fontSize: 12 }}>{children}</div>;
}

function Stat({ label, value, color }) {
  return (
    <div>
      <span style={{ color: "#7d8590" }}>{label}: </span>
      <span style={{ color, fontWeight: 500 }}>{value}</span>
    </div>
  );
}

function Col({ title, children }) {
  return (
    <div style={{ flex: 1, minWidth: 0 }}>
      <div style={{ color: "#7d8590", marginBottom: 6, fontWeight: 600, fontSize: 11 }}>
        {title}
      </div>
      {children}
    </div>
  );
}

function StepRow({ step, changed, side, replayed, forkAt }) {
  const isLive = side === "b" && forkAt != null && step.step_index >= forkAt && !replayed;
  const isSame = !changed && !replayed;

  let bg, border, labelEl;

  if (replayed) {
    bg = "rgba(88,166,255,0.05)";
    border = "rgba(88,166,255,0.2)";
    labelEl = <Badge color="#58a6ff">replayed · free</Badge>;
  } else if (isLive) {
    bg = "rgba(63,185,80,0.07)";
    border = "rgba(63,185,80,0.35)";
    labelEl = <Badge color="#3fb950">new · live</Badge>;
  } else if (changed) {
    bg = "rgba(248,81,73,0.06)";
    border = "rgba(248,81,73,0.3)";
    labelEl = <Badge color="#f85149">changed</Badge>;
  } else {
    bg = "rgba(255,255,255,0.02)";
    border = "#21262d";
    labelEl = null;
  }

  const tokenCount = (step.tokens_in || 0) + (step.tokens_out || 0);

  return (
    <div style={{
      padding: "5px 8px", marginBottom: 2, borderRadius: 4,
      background: bg, border: `1px solid ${border}`,
    }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
        <span style={{ color: "#e6edf3" }}>
          <span style={{ color: "#7d8590", fontSize: 10 }}>#{step.step_index} </span>
          {step.type}
        </span>
        <span style={{ color: "#7d8590", fontSize: 10 }}>${(step.cost_usd || 0).toFixed(4)}</span>
      </div>
      <div style={{ color: "#7d8590", fontSize: 10, marginTop: 2 }}>
        {tokenCount > 0 ? `${tokenCount} tok · ` : ""}
        {(step.latency_ms || 0).toFixed(0)}ms
        {labelEl && <span style={{ marginLeft: 6 }}>{labelEl}</span>}
      </div>
    </div>
  );
}

function Badge({ color, children }) {
  return (
    <span style={{
      display: "inline-block", padding: "1px 5px", borderRadius: 3,
      background: `${color}22`, color, fontSize: 10, fontWeight: 500,
    }}>
      {children}
    </span>
  );
}
