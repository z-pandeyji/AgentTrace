import React, { useState, useEffect, useCallback } from "react";
import RunList from "./RunList";
import Timeline from "./Timeline";
import StepDetail from "./StepDetail";
import StatsBar from "./StatsBar";
import CompareView from "./CompareView";

export default function App() {
  const [runs, setRuns] = useState([]);
  const [selectedRun, setSelectedRun] = useState(null);
  const [selectedStep, setSelectedStep] = useState(null);
  const [steps, setSteps] = useState([]);
  const [compareRun, setCompareRun] = useState(null); // second run for comparison
  const [showCompare, setShowCompare] = useState(false);

  // Fetch run list
  const fetchRuns = useCallback(() => {
    fetch("/api/runs?limit=50")
      .then((r) => r.json())
      .then((data) => {
        setRuns(data);
        // If selected run is in the list, refresh its data (cost/steps may have updated)
        if (selectedRun) {
          const updated = data.find((r) => r.id === selectedRun.id);
          if (updated) setSelectedRun(updated);
        }
      })
      .catch(() => {});
  }, [selectedRun?.id]);

  // Initial load
  useEffect(() => { fetchRuns(); }, []);

  // Fetch steps when run is selected
  useEffect(() => {
    if (!selectedRun) { setSteps([]); setSelectedStep(null); return; }
    fetch(`/api/runs/${selectedRun.id}/steps`)
      .then((r) => r.json())
      .then(setSteps)
      .catch(() => {});
  }, [selectedRun?.id]);

  // After a fork: refresh run list and auto-select the new run
  const handleForkSuccess = useCallback((newRunId) => {
    fetch("/api/runs?limit=50")
      .then((r) => r.json())
      .then((data) => {
        setRuns(data);
        const newRun = data.find((r) => r.id === newRunId);
        if (newRun) {
          setSelectedRun(newRun);
          setSelectedStep(null);
          setShowCompare(false);
        }
      })
      .catch(() => {});
  }, []);

  const handleSelectRun = (run) => {
    setSelectedRun(run);
    setSelectedStep(null);
    setShowCompare(false);
  };

  return (
    <div style={{ display: "flex", height: "100vh", flexDirection: "column", overflow: "hidden" }}>
      <StatsBar run={selectedRun} onRefresh={fetchRuns} />

      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        {/* Left: run list */}
        <RunList
          runs={runs}
          selected={selectedRun}
          onSelect={handleSelectRun}
          compareRun={compareRun}
          onSetCompare={setCompareRun}
        />

        {/* Middle: timeline */}
        <Timeline
          steps={steps}
          selected={selectedStep}
          onSelect={setSelectedStep}
          runId={selectedRun?.id}
          onForkSuccess={handleForkSuccess}
        />

        {/* Right: step detail OR compare view */}
        {showCompare && selectedRun && compareRun ? (
          <div style={{ width: 380, borderLeft: "1px solid #30363d", overflowY: "auto" }}>
            <div style={{ padding: "10px 14px", borderBottom: "1px solid #30363d",
                          display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ color: "#e6edf3", fontSize: 12, fontWeight: 600 }}>Compare</span>
              <button
                onClick={() => setShowCompare(false)}
                style={{ background: "transparent", border: "none",
                         color: "#7d8590", cursor: "pointer", fontSize: 16 }}
              >
                ×
              </button>
            </div>
            <CompareView runA={selectedRun.id} runB={compareRun.id} />
          </div>
        ) : (
          <StepDetail step={selectedStep} runId={selectedRun?.id} />
        )}
      </div>

      {/* Compare toggle button — shown when a second run is pinned */}
      {compareRun && selectedRun && compareRun.id !== selectedRun.id && (
        <div style={{
          position: "fixed", bottom: 16, right: 16,
          background: "#238636", borderRadius: 6, padding: "8px 14px",
          color: "#fff", fontSize: 12, cursor: "pointer", fontWeight: 500,
          boxShadow: "0 2px 8px rgba(0,0,0,0.4)", zIndex: 50,
        }}
          onClick={() => setShowCompare((v) => !v)}
        >
          {showCompare ? "Hide Compare" : `Compare vs "${compareRun.name?.slice(0, 20)}"`}
        </div>
      )}
    </div>
  );
}
