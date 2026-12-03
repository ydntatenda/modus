import { ChevronLeft } from "lucide-react";

import StageProgress, { FlowStage } from "./StageProgress";

export type Stage = "library" | "sample" | FlowStage;

type SubbarProps = {
  stage: Stage;
  workflowId: string | null;
  onBack: () => void;
};

const CRUMB: Record<Stage, string> = {
  library: "Workflows",
  sample: "Sample workflow",
  capture: "New capture",
  processing: "Processing",
  clarify: "Clarification",
  sop: "SOP",
};

export function Subbar({ stage, workflowId, onBack }: SubbarProps) {
  const inFlow = stage !== "library" && stage !== "sample";
  return (
    <div className="subbar">
      {stage !== "library" && (
        <button type="button" className="back-chev compact" onClick={onBack} aria-label="Back to workflows">
          <ChevronLeft size={12} />
        </button>
      )}
      <span className="crumb">Workflows</span>
      {stage !== "library" && (
        <>
          <span className="sep" aria-hidden="true">/</span>
          <span className="crumb active">{CRUMB[stage]}</span>
        </>
      )}
      {inFlow && <StageProgress current={stage as FlowStage} />}
      {workflowId && inFlow && (
        <div className="right">
          <span title={workflowId}>{workflowId.slice(0, 8)}</span>
        </div>
      )}
    </div>
  );
}
