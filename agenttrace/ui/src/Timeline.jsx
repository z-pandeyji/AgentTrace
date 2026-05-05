import React, { useState } from "react";
import StepCard from "./StepCard";
import ForkModal from "./ForkModal";

export default function Timeline({ steps, selected, onSelect, runId, onForkSuccess }) {
  const [forkStep, setForkStep] = useState(null);

  return (
    <div style={{ flex: 1, overflowY: "auto", padding: 12, position: "relative" }}>
      {steps.length === 0 && (
        <div style={{
          color: "#7d8590", padding: "40px 20px",
          textAlign: "center", fontSize: 13,
        }}>
          Select a run from the left panel to view its step timeline.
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
          onForkSuccess={(newRunId) => {
            setForkStep(null);
            onForkSuccess?.(newRunId);
          }}
        />
      )}
    </div>
  );
}
