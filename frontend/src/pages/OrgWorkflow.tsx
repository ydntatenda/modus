import { ArrowLeft, Mail, FileText, Image, Mic, MonitorUp, Sheet, Link2, MessageSquare, Type } from "lucide-react";
import { useState } from "react";

import type { OrgBundle, OrgStep, OrgWorkflow } from "../api/org";
import { setStepAssignees } from "../api/org";
import MermaidDiagram from "../components/MermaidDiagram";
import SopView from "../components/SopView";
import { AvatarStack, CategoryBadge, KindBadge, PageHeader, capitalise, hours } from "../components/ui";

type Props = {
  bundle: OrgBundle;
  workflowId: string;
  onBack: () => void;
  onRefresh: () => void;
};

type Tab = "steps" | "diagram" | "sop" | "sources";

const SOURCE_ICON: Record<string, typeof Type> = {
  text: Type,
  voice: Mic,
  screen: MonitorUp,
  document: FileText,
  image: Image,
  spreadsheet: Sheet,
  email: Mail,
  url: Link2,
  chat: MessageSquare,
};

export default function OrgWorkflowPage({ bundle, workflowId, onBack, onRefresh }: Props) {
  const workflow = bundle.workflows.find((w) => w.id === workflowId);
  const [tab, setTab] = useState<Tab>("steps");
  if (!workflow) {
    return (
      <div className="v2-page">
        <button type="button" className="link-button" onClick={onBack}><ArrowLeft size={14} /> Back</button>
        <p className="muted-para">That workflow is not in this view.</p>
      </div>
    );
  }
  const tabs: Array<{ id: Tab; label: string }> = [
    { id: "steps", label: "Steps and AI" },
    { id: "diagram", label: "Diagram" },
    ...(workflow.sop ? [{ id: "sop" as Tab, label: "SOP" }] : []),
    { id: "sources", label: `Sources (${workflow.sources.length})` },
  ];

  return (
    <div className="v2-page">
      <button type="button" className="link-button back-link" onClick={onBack}>
        <ArrowLeft size={14} aria-hidden="true" /> All workflows
      </button>
      <PageHeader eyebrow={workflow.unit} title={workflow.name} lead={workflow.description}>
        <div className="segmented page-head-tabs" role="tablist" aria-label="Workflow views">
          {tabs.map((t) => (
            <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} className={tab === t.id ? "active" : ""} onClick={() => setTab(t.id)}>
              {t.label}
            </button>
          ))}
        </div>
      </PageHeader>

      <div className="panel panel-follow">
      {tab === "steps" && <StepTable workflow={workflow} bundle={bundle} onRefresh={onRefresh} />}
      {tab === "diagram" && (
        <div className="diagram-card">
          <MermaidDiagram source={workflow.mermaid} label={`${workflow.name} diagram`} />
        </div>
      )}
      {tab === "sop" && workflow.sop && <SopView markdown={workflow.sop} />}
      {tab === "sources" && (
        <ul className="source-summaries">
          {workflow.sources.map((s) => {
            const Icon = SOURCE_ICON[s.modality] ?? Type;
            return (
              <li key={s.label}>
                <span className="source-icon"><Icon size={16} aria-hidden="true" /></span>
                <div>
                  <div className="opp-title">{s.label}</div>
                  <div className="opp-sub">{capitalise(s.modality)}</div>
                  {s.excerpt && <p className="muted-para">{s.excerpt}</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      </div>
    </div>
  );
}

function StepTable({ workflow, bundle, onRefresh }: { workflow: OrgWorkflow; bundle: OrgBundle; onRefresh: () => void }) {
  const steps = [...workflow.graph.steps].sort((a, b) => a.order - b.order);
  let n = 0;
  return (
    <ol className="step-table">
      {steps.map((step) => {
        const number = step.kind === "procedure" ? ++n : null;
        return <StepRow key={step.id} step={step} number={number} workflow={workflow} bundle={bundle} onRefresh={onRefresh} />;
      })}
    </ol>
  );
}

function StepRow({
  step,
  number,
  workflow,
  bundle,
  onRefresh,
}: {
  step: OrgStep;
  number: number | null;
  workflow: OrgWorkflow;
  bundle: OrgBundle;
  onRefresh: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [chosen, setChosen] = useState<string[]>(step.assignees);
  const [error, setError] = useState<string | null>(null);
  const a = step.adoption;
  const assessable = step.kind === "procedure" || step.kind === "exception";

  async function save() {
    setError(null);
    try {
      await setStepAssignees(workflow.id, step.id, chosen);
      setEditing(false);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save.");
    }
  }

  return (
    <li className={`step-row kind-${step.kind}`}>
      <span className="step-num" aria-hidden="true">{number ?? "·"}</span>
      <div className="step-body">
        <div className="step-title-row">
          <span className="step-title">{step.title}</span>
          <KindBadge kind={step.kind} />
          {a && <CategoryBadge category={a.category} size="sm" />}
        </div>
        <p className="step-desc">{step.description}</p>
        {a && (
          <p className="step-ai">
            {a.rationale}
            {a.category !== "keep_human" && (
              <span className="step-ai-hours"> About {hours((a.time_saved.minutes_per_run * a.time_saved.runs_per_week) / 60)} a week, estimated.</span>
            )}
          </p>
        )}
      </div>
      <div className="step-people">
        {assessable || step.assignees.length ? <AvatarStack ids={step.assignees} people={bundle.people} /> : null}
        {bundle.mode === "live" && assessable && !editing && (
          <button type="button" className="link-button" onClick={() => setEditing(true)}>Assign</button>
        )}
        {editing && (
          <div className="assign-box">
            <fieldset>
              <legend className="visually-hidden">Who does {step.title}</legend>
              {bundle.people.map((p) => (
                <label key={p.id} className="check">
                  <input
                    type="checkbox"
                    checked={chosen.includes(p.id)}
                    onChange={(e) => setChosen(e.target.checked ? [...chosen, p.id] : chosen.filter((id) => id !== p.id))}
                  />
                  <span>{p.profile.name}</span>
                </label>
              ))}
            </fieldset>
            <div className="inline-actions">
              <button type="button" className="btn btn-primary btn-tight" onClick={save}>Save</button>
              <button type="button" className="btn btn-ghost btn-tight" onClick={() => setEditing(false)}>Cancel</button>
            </div>
            {error && <div className="error">{error}</div>}
          </div>
        )}
      </div>
    </li>
  );
}

export function OrgWorkflowList({
  bundle,
  onOpen,
  onCapture,
}: {
  bundle: OrgBundle;
  onOpen: (id: string) => void;
  onCapture: () => void;
}) {
  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="Workflows"
        lead="Each one was captured from how the team describes the work: a typed walkthrough, a voice memo, a photo of a checklist, an email thread or a spreadsheet."
        actions={
          <button type="button" className="btn btn-primary" onClick={onCapture}>
            Capture a workflow
          </button>
        }
      />
      <div className="wf-grid">
        {bundle.workflows.map((w) => {
          const cov = bundle.dashboard.workflows.find((c) => c.workflow_id === w.id);
          const counts = { hand_to_ai: 0, ai_assists: 0, keep_human: 0 };
          w.graph.steps.forEach((s) => {
            if (s.adoption) counts[s.adoption.category] += 1;
          });
          return (
            <button key={w.id} type="button" className="wf-card" onClick={() => onOpen(w.id)}>
              <span className="page-eyebrow">{w.unit}</span>
              <span className="wf-name">{w.name}</span>
              <span className="wf-desc">{w.description}</span>
              <span className="wf-meta">
                <span>{w.graph.steps.length} steps</span>
                <span>{w.sources.length} {w.sources.length === 1 ? "source" : "sources"}</span>
                {cov && <span>{hours(cov.hours_per_week)}/wk back, est.</span>}
              </span>
              <span className="wf-cats">
                {(Object.keys(counts) as Array<keyof typeof counts>).map((c) =>
                  counts[c] ? <span key={c} className={`cat-seg cat-seg-${c}`} style={{ flexGrow: counts[c] }} /> : null,
                )}
              </span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
