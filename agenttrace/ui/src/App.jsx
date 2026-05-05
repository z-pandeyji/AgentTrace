import React, { useState, useEffect } from "react";
import RunList from "./RunList";
import Timeline from "./Timeline";
import StepDetail from "./StepDetail";
import StatsBar from "./StatsBar";

export default function App() {
  const [runs, setRuns] = useState([]);
  const [selectedRun, setSelectedRun] = useState(null);
  const [selectedStep, setSelectedStep] = useState(null);
  const [steps, setSteps] = useState([]);

  useEffect(() => {
    fetch("/api/runs?limit=20")
      .then((r) => r.json())
      .then(setRuns)
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedRun) return;
    fetch(`/api/runs/${selectedRun.id}/steps`)
      .then((r) => r.json())
      .then(setSteps)
      .catch(() => {});
  }, [selectedRun]);

  return (
    <div style={{ display: "flex", height: "100vh", flexDirection: "column" }}>
      <StatsBar run={selectedRun} />
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>
        <RunList runs={runs} selected={selectedRun} onSelect={setSelectedRun} />
        <Timeline
          steps={steps}
          selected={selectedStep}
          onSelect={setSelectedStep}
          runId={selectedRun?.id}
        />
        <StepDetail step={selectedStep} runId={selectedRun?.id} />
      </div>
    </div>
  );
}
