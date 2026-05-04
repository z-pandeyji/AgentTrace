import React, { useState } from "react";
import StepCard from "./StepCard";
import ForkModal from "./ForkModal";

export default function Timeline({ steps, selected, onSelect, runId }) {
  const [forkStep, setForkStep] = useState(null);

  return (
    <div style={{ flex: 1, overflowY: "auto", padding: 12 }}>
      {steps.length === 0 && (
        <div style={{ color: "#7d8590", padding: 20, textAlign: "center" }}>
          Select a run to view its timeline.
        </div>
      )}
      {steps.map((s) => (
        <StepCard
          key={s.id}
          step={s}
          isSelected={selected?.id === s.id}
          onSelect={onSelect}
          onFork={setForkStep}
        />
      ))}
      {forkStep && (
        <ForkModal
          step={forkStep}
          runId={runId}
          onClose={() => setForkStep(null)}
        />
      )}
    </div>
  );
}
