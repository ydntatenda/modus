import { Download, FileText } from "lucide-react";
import { useEffect, useState } from "react";

import { getSop, sopDownloadUrl, sopPdfUrl } from "../api/client";
import SopView from "../components/SopView";

type Props = {
  workflowId: string;
  onStartOver: () => void;
};

export default function Sop({ workflowId, onStartOver }: Props) {
  const [sop, setSop] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getSop(workflowId)
      .then((result) => {
        if (!cancelled) setSop(result.sop);
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "The SOP could not be written.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [workflowId, attempt]);

  return (
    <section className="sop-shell">
      <div className="sop-toolbar">
        <span className="status">
          <span className={`dot${loading ? " dot-busy" : error ? " dot-error" : ""}`} aria-hidden="true" />
          {loading ? "Writing the SOP" : error ? "Not written" : "SOP ready"}
        </span>
        <div className="right">
          {sop && (
            <>
              <a className="btn btn-secondary" href={sopDownloadUrl(workflowId)}>
                <Download size={13} aria-hidden="true" />
                Markdown
              </a>
              <a className="btn btn-secondary" href={sopPdfUrl(workflowId)}>
                <FileText size={13} aria-hidden="true" />
                PDF
              </a>
            </>
          )}
          <button className="btn btn-primary" onClick={onStartOver} type="button">
            Back to workflows
          </button>
        </div>
      </div>

      {loading && (
        <div className="workarea">
          <div className="canvas" aria-busy="true" aria-live="polite">
            <h1 className="page-title">Writing the SOP</h1>
            <p className="page-sub">
              The renderer is turning the clarified graph into a document. Procedure steps are
              numbered; exceptions, policies and handoffs get their own sections. The result is
              cached, so opening it again is instant.
            </p>
            <div className="progress-track" aria-hidden="true">
              <span className="progress-bar" />
            </div>
          </div>
        </div>
      )}

      {error && !loading && (
        <div className="workarea">
          <div className="canvas" role="alert">
            <h1 className="page-title">The SOP could not be written</h1>
            <div className="notice notice-error">{error}</div>
            <div className="actions">
              <button type="button" className="btn btn-primary" onClick={() => setAttempt((n) => n + 1)}>
                Try again
              </button>
            </div>
          </div>
        </div>
      )}

      {sop && !loading && (
        <SopView
          markdown={sop}
          rail={
            <>
              <h5>Source</h5>
              <div className="entity">
                <span>Workflow</span>
                <span>{workflowId.slice(0, 8)}</span>
              </div>
              <div className="entity">
                <span>Built from</span>
                <span>The graph</span>
              </div>
              <div className="entity">
                <span>Format</span>
                <span>Markdown</span>
              </div>
            </>
          }
        />
      )}
    </section>
  );
}
