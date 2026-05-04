import React, { useState } from "react";

export default function ForkModal({ step, runId, onClose }) {
  const [prompt, setPrompt] = useState(() => {
    try {
      return JSON.stringify(JSON.parse(step.input), null, 2);
    } catch {
      return step.input || "";
    }
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const handleFork = async () => {
    setLoading(true);
    setError(null);
    try {
      const messages = JSON.parse(prompt);
      const resp = await fetch(`/api/runs/${runId}/fork`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          fork_from_step: step.step_index,
          modified_messages: Array.isArray(messages) ? messages : [messages],
        }),
      });
      if (!resp.ok) throw new Error(`Server error ${resp.status}`);
      const data = await resp.json();
      alert(`Forked! New run: ${data.new_run_id}`);
      onClose();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ position: "fixed", inset: 0, background: "rgba(0,0,0,0.7)",
                  display: "flex", alignItems: "center", justifyContent: "center",
                  zIndex: 100 }}>
      <div style={{ background: "#161b22", border: "1px solid #30363d",
                    borderRadius: 8, padding: 24, width: 560 }}>
        <div style={{ fontWeight: 600, color: "#e6edf3", marginBottom: 8 }}>
          Fork from step {step.step_index}
        </div>
        <div style={{ color: "#7d8590", fontSize: 12, marginBottom: 8 }}>
          Edit the prompt, then re-run from this point.
        </div>
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          style={{ width: "100%", height: 200, background: "#0d1117",
                   border: "1px solid #30363d", borderRadius: 4,
                   color: "#e6edf3", padding: 8, fontFamily: "inherit",
                   fontSize: 12, resize: "vertical" }}
        />
        {error && (
          <div style={{ color: "#f85149", fontSize: 11, marginTop: 4 }}>
            {error}
          </div>
        )}
        <div style={{ display: "flex", gap: 8, marginTop: 12,
                      justifyContent: "flex-end" }}>
          <button onClick={onClose}
            style={{ padding: "6px 14px", background: "transparent",
                     border: "1px solid #30363d", color: "#7d8590",
                     cursor: "pointer", borderRadius: 4 }}>
            Cancel
          </button>
          <button onClick={handleFork} disabled={loading}
            style={{ padding: "6px 14px", background: "#238636",
                     border: "none", color: "#fff",
                     cursor: loading ? "not-allowed" : "pointer",
                     borderRadius: 4, opacity: loading ? 0.7 : 1 }}>
            {loading ? "Forking…" : "Re-run from here"}
          </button>
        </div>
      </div>
    </div>
  );
}
