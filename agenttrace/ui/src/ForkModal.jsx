import React, { useState, useEffect } from "react";

export default function ForkModal({ step, runId, onClose, onForkSuccess }) {
  const [prompt, setPrompt] = useState("");
  const [fetching, setFetching] = useState(true);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  // Fetch FULL step input (not the 200-char truncated version from the list)
  useEffect(() => {
    if (!step || !runId) return;
    setFetching(true);
    fetch(`/api/runs/${runId}/steps/${step.step_index}/full`)
      .then((r) => r.json())
      .then((full) => {
        try {
          setPrompt(JSON.stringify(JSON.parse(full.input), null, 2));
        } catch {
          setPrompt(full.input || "");
        }
        setFetching(false);
      })
      .catch(() => {
        // fallback to whatever is in the step (possibly truncated)
        try {
          setPrompt(JSON.stringify(JSON.parse(step.input), null, 2));
        } catch {
          setPrompt(step.input || "");
        }
        setFetching(false);
      });
  }, [step?.id, runId]);

  const handleFork = async () => {
    setLoading(true);
    setError(null);
    setSuccess(null);
    try {
      let messages;
      try {
        messages = JSON.parse(prompt);
      } catch {
        throw new Error("Invalid JSON — fix the prompt before forking.");
      }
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
      setSuccess(data.new_run_id);
      onForkSuccess?.(data.new_run_id);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      style={{
        position: "fixed", inset: 0, background: "rgba(0,0,0,0.75)",
        display: "flex", alignItems: "center", justifyContent: "center",
        zIndex: 100,
      }}
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        style={{
          background: "#161b22", border: "1px solid #30363d",
          borderRadius: 8, padding: 24, width: 620, maxWidth: "95vw",
          maxHeight: "90vh", display: "flex", flexDirection: "column", gap: 10,
        }}
      >
        {/* Title */}
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <div>
            <span style={{ fontWeight: 600, color: "#e6edf3", fontSize: 14 }}>
              Fork from step {step.step_index}
            </span>
            <span style={{ color: "#7d8590", fontSize: 12, marginLeft: 10 }}>
              {step.type}{step.model ? ` · ${step.model}` : ""}
            </span>
          </div>
          <button
            onClick={onClose}
            style={{
              background: "transparent", border: "none", color: "#7d8590",
              cursor: "pointer", fontSize: 18, lineHeight: 1, padding: "0 4px",
            }}
          >
            ×
          </button>
        </div>

        <div style={{ color: "#7d8590", fontSize: 12 }}>
          Edit the messages array below, then click "Re-run from here".
          Steps 0–{step.step_index - 1} will be replayed from the log (free).
          Step {step.step_index}+ will execute live with your edited prompt.
        </div>

        {/* Textarea */}
        {fetching ? (
          <div style={{ color: "#7d8590", fontSize: 12, padding: 8 }}>
            Loading full prompt...
          </div>
        ) : (
          <textarea
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
            spellCheck={false}
            style={{
              width: "100%", height: 260, background: "#0d1117",
              border: "1px solid #30363d", borderRadius: 4,
              color: "#e6edf3", padding: 10, fontFamily: "'SF Mono', 'Fira Code', monospace",
              fontSize: 12, resize: "vertical", outline: "none",
              lineHeight: 1.5,
            }}
          />
        )}

        {/* Error */}
        {error && (
          <div
            style={{
              background: "rgba(248,81,73,0.1)", border: "1px solid rgba(248,81,73,0.4)",
              borderRadius: 4, padding: "6px 10px", color: "#f85149", fontSize: 12,
            }}
          >
            {error}
          </div>
        )}

        {/* Success */}
        {success && (
          <div
            style={{
              background: "rgba(63,185,80,0.1)", border: "1px solid rgba(63,185,80,0.4)",
              borderRadius: 4, padding: "6px 10px", color: "#3fb950", fontSize: 12,
            }}
          >
            Forked! New run: <code style={{ userSelect: "all" }}>{success}</code>
            &nbsp;— select it in the run list.
          </div>
        )}

        {/* Actions */}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
          <button
            onClick={onClose}
            style={{
              padding: "7px 16px", background: "transparent",
              border: "1px solid #30363d", color: "#7d8590",
              cursor: "pointer", borderRadius: 4, fontSize: 12,
            }}
          >
            {success ? "Close" : "Cancel"}
          </button>
          {!success && (
            <button
              onClick={handleFork}
              disabled={loading || fetching}
              style={{
                padding: "7px 16px", background: "#238636", border: "none",
                color: "#fff", cursor: loading || fetching ? "not-allowed" : "pointer",
                borderRadius: 4, fontSize: 12,
                opacity: loading || fetching ? 0.7 : 1,
              }}
            >
              {loading ? "Forking..." : "Re-run from here"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
