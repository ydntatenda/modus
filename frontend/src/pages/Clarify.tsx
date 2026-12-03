import { ArrowRight } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { WorkflowStatus, answerClarification, getStatus, startClarification } from "../api/client";

type Props = {
  workflowId: string;
  onReadyForSop: () => void;
};

type HistoryItem = {
  role: "question" | "answer";
  content: string;
};

// Mirrors MAX_CLARIFICATION_QUESTIONS in the clarification skill. It is a
// safety net; most workflows finish well before it.
const QUESTION_CAP = 25;

export default function Clarify({ workflowId, onReadyForSop }: Props) {
  const [question, setQuestion] = useState<string | null>(null);
  const [answer, setAnswer] = useState("");
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [done, setDone] = useState(false);
  const [doneMessage, setDoneMessage] = useState<string | null>(null);
  const [status, setStatus] = useState<WorkflowStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  function refreshStatus() {
    getStatus(workflowId)
      .then(setStatus)
      .catch(() => undefined);
  }

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    startClarification(workflowId)
      .then((result) => {
        if (cancelled) return;
        setDone(result.done);
        setDoneMessage(result.message);
        setQuestion(result.question);
        if (result.question) setHistory([{ role: "question", content: result.question }]);
        refreshStatus();
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : "Clarification failed.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
    // refreshStatus only reads workflowId, which is already a dependency.
  }, [workflowId, attempt]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!answer.trim() || loading) return;
    const currentAnswer = answer;
    setAnswer("");
    setLoading(true);
    setError(null);
    setHistory((items) => [...items, { role: "answer", content: currentAnswer }]);
    try {
      const result = await answerClarification(workflowId, currentAnswer);
      setDone(result.done);
      setDoneMessage(result.message);
      setQuestion(result.question);
      if (result.question) {
        setHistory((items) => [...items, { role: "question", content: result.question! }]);
      }
      refreshStatus();
    } catch (err) {
      // Put the answer back so the user does not have to retype it.
      setAnswer(currentAnswer);
      setHistory((items) => items.slice(0, -1));
      setError(err instanceof Error ? err.message : "Your answer could not be applied.");
    } finally {
      setLoading(false);
    }
  }

  const questionCount = history.filter((item) => item.role === "question").length;
  const gapsTotal = status?.gaps_total ?? 0;
  const gapsResolved = status?.gaps_resolved ?? 0;
  const percent = gapsTotal ? Math.round((gapsResolved / gapsTotal) * 100) : done ? 100 : 0;

  return (
    <section className="clarify">
      <div className="clar-main">
        <div className="clar-progress">
          <span>{done ? "ready for the sop" : `question ${Math.max(questionCount, 1)}`}</span>
          <div
            className="meter"
            role="progressbar"
            aria-label="Gaps resolved"
            aria-valuemin={0}
            aria-valuemax={gapsTotal || 1}
            aria-valuenow={gapsResolved}
          >
            <span style={{ width: `${percent}%` }} />
          </div>
          <span>
            {status ? `${gapsResolved} of ${gapsTotal} gaps resolved` : "Counting gaps"}
          </span>
        </div>

        <div className="clar-context">{done ? "Clarification complete" : "Current gap"}</div>
        <h1 className="clar-q" aria-live="polite">
          {done
            ? doneMessage || "The workflow graph is ready to render into an SOP."
            : question || (loading ? "Preparing the next question." : "No question came back.")}
        </h1>
        <p className="clar-hint">
          Answer only the question shown. Modus patches the graph, closes the gap and asks the next
          question until every gap is resolved.
        </p>

        {done ? (
          <button className="btn btn-primary" onClick={onReadyForSop} type="button">
            Generate SOP
            <ArrowRight size={14} />
          </button>
        ) : (
          <form onSubmit={submit}>
            <div className="clar-input">
              <label className="visually-hidden" htmlFor="clarify-answer">
                Your answer
              </label>
              <input
                id="clarify-answer"
                onChange={(event) => setAnswer(event.target.value)}
                placeholder="Type the answer as the person who does this task would..."
                value={answer}
                disabled={loading && !question}
                autoComplete="off"
              />
              <button className="btn btn-primary" disabled={loading || !answer.trim()} type="submit">
                {loading ? "Applying" : "Submit"}
              </button>
            </div>
          </form>
        )}

        <div className="clar-actions" aria-live="polite">
          <span>{loading ? "Updating the graph." : "One question per turn."}</span>
        </div>
        {error && (
          <div className="notice notice-error" role="alert">
            {error}
            {!question && !done && (
              <>
                {" "}
                <button type="button" className="link-button" onClick={() => setAttempt((n) => n + 1)}>
                  Try again
                </button>
              </>
            )}
          </div>
        )}
      </div>

      <aside className="clar-rail" aria-label="Clarification details">
        <h4>Run state</h4>
        <div className="rail-item">
          <div className="k">Workflow</div>
          <div className="v">{workflowId.slice(0, 8)}</div>
        </div>
        <div className="rail-item">
          <div className="k">Question cap</div>
          <div className="v">{QUESTION_CAP} max</div>
        </div>
        <div className="rail-item">
          <div className="k">Status</div>
          <div className="v">{done ? "Ready to render" : loading ? "Thinking" : "Waiting for an answer"}</div>
        </div>

        <h4>History</h4>
        {history.length === 0 ? (
          <div className="state-line">No questions yet.</div>
        ) : (
          <ol className="history">
            {history.map((item, index) => (
              <li className="history-row" key={`${item.role}-${index}`}>
                <div className="role">{item.role.charAt(0).toUpperCase() + item.role.slice(1)}</div>
                <div className="content">{item.content}</div>
              </li>
            ))}
          </ol>
        )}
      </aside>
    </section>
  );
}
