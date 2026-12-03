import { ArrowRight } from "lucide-react";
import { useEffect, useState } from "react";

import { SampleWorkflow, getSample } from "../api/client";
import MermaidDiagram from "../components/MermaidDiagram";
import SopView from "../components/SopView";

type Props = {
  onBack: () => void;
  onTryCapture?: () => void;
};

type Tab = "sop" | "diagram" | "walkthrough";

const TABS: ReadonlyArray<{ id: Tab; label: string }> = [
  { id: "sop", label: "SOP" },
  { id: "diagram", label: "Diagram" },
  { id: "walkthrough", label: "Walkthrough" },
];

const SEVERITY_ORDER: Record<string, number> = { critical: 0, important: 1, minor: 2 };

// Read-only view of the synthetic sample: what a finished workflow looks
// like, without API keys or a database.
export default function Sample({ onBack, onTryCapture }: Props) {
  const [sample, setSample] = useState<SampleWorkflow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("sop");

  useEffect(() => {
    let alive = true;
    getSample()
      .then((data) => {
        if (alive) setSample(data);
      })
      .catch((err) => {
        if (alive) setError(err instanceof Error ? err.message : "Could not load the sample.");
      });
    return () => {
      alive = false;
    };
  }, []);

  if (error) {
    return (
      <div className="workarea">
        <div className="canvas" role="alert">
          <h1 className="page-title">The sample didn't load</h1>
          <div className="notice notice-error">{error}</div>
          <div className="actions">
            <button type="button" className="btn btn-secondary" onClick={onBack}>
              Back to workflows
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!sample) {
    return (
      <div className="workarea">
        <div className="canvas">
          <div className="state-line" aria-busy="true">Loading the sample workflow.</div>
        </div>
      </div>
    );
  }

  const steps = sample.graph.steps;
  const counts = {
    procedure: steps.filter((s) => (s.kind ?? "procedure") === "procedure").length,
    exception: steps.filter((s) => s.kind === "exception").length,
    policy: steps.filter((s) => s.kind === "policy").length,
    handoff: steps.filter((s) => s.kind === "handoff").length,
  };
  const gaps = [...(sample.graph.gaps ?? [])].sort(
    (a, b) => (SEVERITY_ORDER[a.severity] ?? 9) - (SEVERITY_ORDER[b.severity] ?? 9),
  );

  return (
    <section className="sample">
      <div className="sample-head">
        <div className="canvas wide">
          <div className="step-eyebrow">
            <span className="num">Sample</span>
            <span>{sample.unit}</span>
          </div>
          <h1 className="page-title">{sample.name}</h1>
          <p className="page-sub">
            A finished example: a neighbourhood bakery's weekly supplier order and invoice check,
            from a spoken walkthrough to a graph, a diagram and an SOP staff can follow.
          </p>
          <div className="notice notice-info" role="note">{sample.note}</div>
          <dl className="sample-stats">
            <div><dt>Procedure steps</dt><dd>{counts.procedure}</dd></div>
            <div><dt>Exceptions</dt><dd>{counts.exception}</dd></div>
            <div><dt>Policies</dt><dd>{counts.policy}</dd></div>
            <div><dt>Handoffs</dt><dd>{counts.handoff}</dd></div>
            <div><dt>Gaps for clarification</dt><dd>{gaps.length}</dd></div>
          </dl>
          <div className="tabs" role="tablist" aria-label="Sample views">
            {TABS.map((item) => (
              <button
                key={item.id}
                type="button"
                role="tab"
                id={`tab-${item.id}`}
                aria-selected={tab === item.id}
                aria-controls={`panel-${item.id}`}
                className={`tab${tab === item.id ? " active" : ""}`}
                onClick={() => setTab(item.id)}
              >
                {item.label}
              </button>
            ))}
            {onTryCapture && (
              <button type="button" className="btn btn-primary tab-cta" onClick={onTryCapture}>
                Run it through capture
                <ArrowRight size={13} aria-hidden="true" />
              </button>
            )}
          </div>
        </div>
      </div>

      <div role="tabpanel" id={`panel-${tab}`} aria-labelledby={`tab-${tab}`}>
        {tab === "sop" && (
          <SopView
            markdown={sample.sop}
            eyebrow="Sample SOP"
            rail={
              <>
                <h5>What clarification would ask</h5>
                <p className="rail-note">
                  The extractor flags these gaps before an SOP is written. In the live flow each
                  becomes one question.
                </p>
                <ul className="gap-list">
                  {gaps.map((gap) => (
                    <li key={gap.id}>
                      <span className={`sev sev-${gap.severity}`}>{gap.severity}</span>
                      {gap.description}
                    </li>
                  ))}
                </ul>
              </>
            }
          />
        )}
        {tab === "diagram" && (
          <div className="canvas wide">
            <MermaidDiagram source={sample.mermaid} label={`Diagram of ${sample.name}`} />
          </div>
        )}
        {tab === "walkthrough" && (
          <div className="canvas">
            <p className="page-sub">
              This is the only input. A head baker describing the job out loud, transcribed.
            </p>
            <pre className="transcript-body walkthrough">{sample.walkthrough}</pre>
          </div>
        )}
      </div>
    </section>
  );
}
