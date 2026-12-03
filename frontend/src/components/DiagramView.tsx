import { useEffect, useMemo, useState } from "react";

import { GraphStep, getDiagram } from "../api/client";
import MermaidDiagram from "./MermaidDiagram";

type Props = {
  workflowId: string;
  selectedStepIds: string[];
  onToggleStep: (stepId: string) => void;
  onClear: () => void;
};

// Procedure steps are numbered as the main flow; the other kinds are not,
// matching the diagram and the SOP.
function stepLabels(steps: GraphStep[]): Map<string, string> {
  const labels = new Map<string, string>();
  let number = 0;
  for (const step of [...steps].sort((a, b) => a.order - b.order)) {
    if ((step.kind ?? "procedure") === "procedure") {
      number += 1;
      labels.set(step.id, String(number));
    } else {
      labels.set(step.id, "·");
    }
  }
  return labels;
}

export default function DiagramView({
  workflowId,
  selectedStepIds,
  onToggleStep,
  onClear,
}: Props) {
  const [steps, setSteps] = useState<GraphStep[]>([]);
  const [mermaid, setMermaid] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    setError(null);
    getDiagram(workflowId)
      .then((response) => {
        if (!alive) return;
        setMermaid(response.mermaid);
        const graph = response.graph as { steps?: GraphStep[] };
        setSteps(graph.steps ?? []);
      })
      .catch((err) => {
        if (alive) setError(err instanceof Error ? err.message : "Diagram load failed.");
      })
      .finally(() => {
        if (alive) setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [workflowId]);

  const selectedSet = new Set(selectedStepIds);
  const ordered = useMemo(() => [...steps].sort((a, b) => a.order - b.order), [steps]);
  const labels = useMemo(() => stepLabels(steps), [steps]);

  return (
    <section className="diagram-view">
      {loading && <div className="state-line" aria-busy="true">Loading the diagram.</div>}
      {error && <div className="notice notice-error" role="alert">{error}</div>}
      {mermaid && <MermaidDiagram source={mermaid} label="Workflow diagram" />}

      <div className="diagram-step-list">
        <div className="diagram-step-head">
          <span className="label-mono" id="diagram-steps-label">steps</span>
          <span className="diagram-step-hint">
            Select steps to scope an update.{" "}
            {selectedStepIds.length > 0 && (
              <button type="button" className="btn btn-ghost btn-tight" onClick={onClear}>
                Clear selection
              </button>
            )}
          </span>
        </div>
        {ordered.length ? (
          <ul className="diagram-steps" aria-labelledby="diagram-steps-label">
            {ordered.map((step) => {
              const kind = step.kind ?? "procedure";
              return (
                <li key={step.id}>
                  <button
                    type="button"
                    className={`diagram-step${selectedSet.has(step.id) ? " selected" : ""}`}
                    aria-pressed={selectedSet.has(step.id)}
                    onClick={() => onToggleStep(step.id)}
                  >
                    <span className="step-num">{labels.get(step.id)}</span>
                    <span className="step-title">{step.title}</span>
                    {kind !== "procedure" && <span className={`kind-badge kind-${kind}`}>{kind.charAt(0).toUpperCase() + kind.slice(1)}</span>}
                    {step.terminal && <span className="step-terminal">Terminal</span>}
                  </button>
                </li>
              );
            })}
          </ul>
        ) : (
          !loading && !error && <div className="state-line">No steps in this graph yet.</div>
        )}
      </div>
    </section>
  );
}
