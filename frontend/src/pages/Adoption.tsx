import { BadgeCheck, CircleAlert, Download, Loader2, Quote, ShieldAlert } from "lucide-react";
import { useMemo, useState } from "react";

import type { AdoptionCategory, Opportunity, OrgBundle } from "../api/org";
import { assessWorkflow, exportUrls } from "../api/org";
import {
  AvatarStack,
  CategoryBadge,
  CategoryBar,
  CATEGORY_HINT,
  CATEGORY_LABEL,
  Chip,
  EstimateNote,
  FLAG_LABEL,
  PageHeader,
  Section,
  TOOL_LABEL,
  capitalise,
  hours,
} from "../components/ui";

type Props = {
  bundle: OrgBundle;
  onRefresh: () => void;
  onOpenWorkflow: (workflowId: string) => void;
};

type Filter = AdoptionCategory | "all";

const QUADRANTS: Array<{ id: Opportunity["quadrant"]; title: string; sub: string }> = [
  { id: "quick_win", title: "Quick wins", sub: "Worth it, easy to start" },
  { id: "big_bet", title: "Bigger changes", sub: "Worth it, needs set-up" },
  { id: "fill_in", title: "Small tidy-ups", sub: "Easy, saves a little" },
  { id: "later", title: "Later", sub: "Set-up outweighs the time back" },
];

export default function Adoption({ bundle, onRefresh, onOpenWorkflow }: Props) {
  const a = bundle.adoption;
  const [filter, setFilter] = useState<Filter>("all");
  const [open, setOpen] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const urls = exportUrls(bundle.mode);

  const all = useMemo(() => [...a.opportunities, ...a.keep_human], [a]);
  const rows = filter === "all" ? all : all.filter((o) => o.category === filter);
  const unassessed = bundle.workflows.filter((w) => a.unassessed_workflows.includes(w.name));

  async function runAssessment(workflowId: string) {
    setBusy(workflowId);
    setError(null);
    try {
      await assessWorkflow(workflowId);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not assess that workflow.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="AI adoption map"
        lead="For every step your team does: what to hand to AI, where AI helps a person, and what stays with a person. Each call shows its reasoning and the words in your sources it rests on."
        actions={
          <a className="btn btn-secondary" href={urls.adoptionMd}>
            <Download size={14} aria-hidden="true" /> Export
          </a>
        }
      >
        <div className="legend-cards">
        {(["hand_to_ai", "ai_assists", "keep_human"] as AdoptionCategory[]).map((c) => (
          <div key={c} className={`legend-card legend-${c}`}>
            <CategoryBadge category={c} />
            <p>{CATEGORY_HINT[c]}.</p>
            <strong className="legend-count">{a.counts[c]} steps</strong>
          </div>
        ))}
        </div>
        <CategoryBar counts={a.counts} />
      </PageHeader>

      {bundle.mode === "live" && unassessed.length > 0 && (
        <div className="notice notice-info adoption-notice">
          <p>
            {unassessed.length} workflow{unassessed.length > 1 ? "s have" : " has"} not been assessed yet.
          </p>
          <div className="inline-actions">
            {unassessed.map((w) => (
              <button
                key={w.id}
                type="button"
                className="btn btn-secondary btn-tight"
                disabled={busy !== null}
                onClick={() => runAssessment(w.id)}
              >
                {busy === w.id ? <Loader2 size={13} className="spin" /> : null}
                Assess {w.name}
              </button>
            ))}
          </div>
          {error && <div className="error">{error}</div>}
        </div>
      )}

      <Section title="A 30, 60 and 90 day plan">
        <div className="rollout">
          {a.rollout.map((phase, index) => (
            <article key={phase.key} className="rollout-col">
              <div className="rollout-step" aria-hidden="true">{index + 1}</div>
              <h3 className="rollout-title">{phase.label}</h3>
              <p className="rollout-focus">{phase.focus}</p>
              <p className="rollout-why">{phase.why}</p>
              <ul className="rollout-items">
                {phase.items.map((o) => (
                  <li key={`${o.workflow_id}:${o.step_id}`}>
                    <span className={`dot dot-${o.category}`} aria-hidden="true" />
                    <span>
                      {o.step_title}
                      <span className="rollout-wf"> · {o.workflow_name}</span>
                    </span>
                  </li>
                ))}
                {!phase.items.length && <li className="muted-small">Nothing here yet</li>}
              </ul>
              <div className="rollout-hours">About {hours(phase.hours_per_week)} a week, estimated</div>
            </article>
          ))}
        </div>
      </Section>

      <Section title="Impact and effort">
        <div className="matrix" role="list">
          {QUADRANTS.map((q) => {
            const items = a.opportunities.filter((o) => o.quadrant === q.id);
            return (
              <div key={q.id} className={`matrix-cell matrix-${q.id}`} role="listitem">
                <div className="matrix-head">
                  <span className="matrix-title">{q.title}</span>
                  <span className="matrix-sub">{q.sub}</span>
                </div>
                <div className="matrix-dots">
                  {items.map((o) => (
                    <button
                      key={`${o.workflow_id}:${o.step_id}`}
                      type="button"
                      className={`matrix-pill pill-${o.category}`}
                      onClick={() => setOpen(`${o.workflow_id}:${o.step_id}`)}
                      title={`${o.step_title}: ${hours(o.hours_per_week)} a week, ${o.effort} effort`}
                    >
                      {o.step_title}
                    </button>
                  ))}
                  {!items.length && <span className="muted-small">None</span>}
                </div>
              </div>
            );
          })}
          <div className="matrix-axis matrix-axis-y" aria-hidden="true">Impact</div>
          <div className="matrix-axis matrix-axis-x" aria-hidden="true">Effort to set up</div>
        </div>
        <p className="muted-para">
          Impact comes from estimated hours a week (high from 2, medium from 0.75). Effort is the time to set
          up and learn the tool. Steps that stay with a person are not on the matrix.
        </p>
      </Section>

      <Section
        title="Every step, with its reasoning"
        aside={
          <div className="segmented" role="group" aria-label="Filter by category">
            {(["all", "hand_to_ai", "ai_assists", "keep_human"] as Filter[]).map((f) => (
              <button key={f} type="button" aria-pressed={filter === f} className={filter === f ? "active" : ""} onClick={() => setFilter(f)}>
                {f === "all" ? "All" : CATEGORY_LABEL[f]}
              </button>
            ))}
          </div>
        }
      >
        <ul className="reason-list">
          {rows.map((o) => {
            const key = `${o.workflow_id}:${o.step_id}`;
            const expanded = open === key;
            return (
              <li key={key} className={`reason-item${expanded ? " open" : ""}`}>
                <button type="button" className="reason-head" aria-expanded={expanded} onClick={() => setOpen(expanded ? null : key)}>
                  <span className="opp-main">
                    <span className="opp-title">{o.step_title}</span>
                    <span className="opp-sub">{o.workflow_name}</span>
                  </span>
                  <CategoryBadge category={o.category} size="sm" />
                  <span className="opp-hours">{o.category !== "keep_human" ? `${hours(o.hours_per_week)}/wk` : ""}</span>
                  <span className="reason-people">
                    <AvatarStack ids={o.assignees} people={bundle.people} />
                  </span>
                </button>
                {expanded && (
                  <div className="reason-body">
                    <p className="reason-why">{o.rationale}</p>
                    {o.tool_note && (
                      <p>
                        <Chip>{TOOL_LABEL[o.suggested_tool] ?? o.suggested_tool}</Chip> {o.tool_note}
                      </p>
                    )}
                    <blockquote className="evidence">
                      <Quote size={14} aria-hidden="true" />
                      <span>
                        “{o.evidence}”
                        <span className="evidence-src">
                          {o.source_label ?? "Source"}
                          {o.evidence_verified ? (
                            <span className="verified"><BadgeCheck size={13} aria-hidden="true" /> Found in the source</span>
                          ) : (
                            <span className="unverified"><CircleAlert size={13} aria-hidden="true" /> Not found word for word</span>
                          )}
                        </span>
                      </span>
                    </blockquote>
                    <dl className="reason-facts">
                      {o.human_check && (
                        <>
                          <dt>A person checks</dt>
                          <dd>{o.human_check}</dd>
                        </>
                      )}
                      {o.category !== "keep_human" && (
                        <>
                          <dt>Estimate</dt>
                          <dd>
                            {o.minutes_per_run} min a run × {o.runs_per_week} runs a week. {o.assumptions}
                          </dd>
                        </>
                      )}
                      <dt>Effort and confidence</dt>
                      <dd>
                        {capitalise(o.effort)} effort, {Math.round(o.confidence * 100)}% confident
                        {o.assessed_by === "sample" ? ", hand-written sample" : o.assessed_by === "person" ? ", set by a person" : ", model suggestion"}
                      </dd>
                      {o.risk_flags.length > 0 && (
                        <>
                          <dt>
                            <ShieldAlert size={13} aria-hidden="true" /> Care needed
                          </dt>
                          <dd className="flag-row">
                            {o.risk_flags.map((f) => (
                              <Chip key={f} tone="warn">{FLAG_LABEL[f] ?? f}</Chip>
                            ))}
                          </dd>
                        </>
                      )}
                    </dl>
                    <button type="button" className="link-button" onClick={() => onOpenWorkflow(o.workflow_id)}>
                      See the whole workflow
                    </button>
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      </Section>

      <EstimateNote>{a.estimate_note}</EstimateNote>
    </div>
  );
}
