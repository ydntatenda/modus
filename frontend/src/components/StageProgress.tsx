import { Check } from "lucide-react";

export type FlowStage = "capture" | "processing" | "clarify" | "sop";

const STAGES: ReadonlyArray<{ id: FlowStage; label: string }> = [
  { id: "capture", label: "Capture" },
  { id: "processing", label: "Processing" },
  { id: "clarify", label: "Clarify" },
  { id: "sop", label: "SOP" },
];

type Props = {
  current: FlowStage;
};

// The four stages of turning a walkthrough into an SOP. Earlier stages
// show as done, the current one is marked for screen readers too.
export default function StageProgress({ current }: Props) {
  const currentIndex = STAGES.findIndex((stage) => stage.id === current);
  return (
    <nav className="stage-progress" aria-label="Progress">
      <ol>
        {STAGES.map((stage, index) => {
          const state = index < currentIndex ? "done" : index === currentIndex ? "current" : "todo";
          return (
            <li
              key={stage.id}
              className={`stage-${state}`}
              aria-current={state === "current" ? "step" : undefined}
            >
              <span className="stage-dot" aria-hidden="true">
                {state === "done" ? <Check size={10} strokeWidth={3} /> : index + 1}
              </span>
              <span className="stage-label">{stage.label}</span>
              {state === "done" && <span className="visually-hidden"> (done)</span>}
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
