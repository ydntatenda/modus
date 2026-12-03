import { useEffect, useRef, useState } from "react";

import type { ProcessingJob } from "../App";

type Props = {
  workflowId: string;
  job: ProcessingJob;
  onReady: () => void;
  onBack: () => void;
};

// One run per workflow, so React StrictMode's double mount (and a quick
// remount) never fires the extraction call twice.
const runs = new Map<string, Promise<unknown>>();

function runOnce(workflowId: string, job: ProcessingJob): Promise<unknown> {
  const existing = runs.get(workflowId);
  if (existing) return existing;
  const run = job();
  runs.set(workflowId, run);
  // Forget the run once it settles so a later capture on the same
  // workflow (an update) starts fresh.
  run.then(
    () => runs.delete(workflowId),
    () => runs.delete(workflowId),
  );
  return run;
}

export default function Processing({ workflowId, job, onReady, onBack }: Props) {
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const onReadyRef = useRef(onReady);

  useEffect(() => {
    onReadyRef.current = onReady;
  }, [onReady]);

  useEffect(() => {
    if (error) return;
    const timer = window.setInterval(() => setElapsed((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [error]);

  useEffect(() => {
    let cancelled = false;
    setError(null);
    runOnce(workflowId, job)
      .then(() => {
        if (!cancelled) onReadyRef.current();
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Extraction failed.");
      });
    return () => {
      cancelled = true;
    };
  }, [workflowId, job, attempt]);

  return (
    <div className="workarea">
      <div className="canvas">
        <div className="step-eyebrow">
          <span className="num">Processing</span>
          <span>{workflowId.slice(0, 8)}</span>
        </div>
        {error ? (
          <div role="alert">
            <h1 className="page-title">Extraction stopped</h1>
            <p className="page-sub">
              Modus could not turn the sources into a workflow graph. Nothing was saved over the
              previous version.
            </p>
            <div className="notice notice-error">{error}</div>
            <div className="actions">
              <button type="button" className="btn btn-secondary" onClick={onBack}>
                Back to workflows
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  setElapsed(0);
                  setAttempt((value) => value + 1);
                }}
              >
                Try again
              </button>
            </div>
          </div>
        ) : (
          <div aria-live="polite" aria-busy="true">
            <h1 className="page-title">Reading your sources</h1>
            <p className="page-sub">
              The extractor is turning the assembled transcript into steps, decision rules and
              open questions, and sorting each step into procedure, exception, policy or handoff.
              This usually takes under a minute.
            </p>
            <div className="progress-track" aria-hidden="true">
              <span className="progress-bar" />
            </div>
            <div className="state-line">Elapsed {elapsed}s</div>
          </div>
        )}
      </div>
    </div>
  );
}
