import { Check, Copy, Download, FileText, Loader2, ShieldCheck, Wand2 } from "lucide-react";
import { useState } from "react";

import type { OrgBundle } from "../api/org";
import { exportUrls, generateWorkshopKit } from "../api/org";
import { PageHeader } from "../components/ui";

type Props = {
  bundle: OrgBundle;
  onRefresh: () => void;
};

export default function Workshop({ bundle, onRefresh }: Props) {
  const kits = bundle.workshop_kits;
  const [selected, setSelected] = useState<string | null>(kits[0]?.workflow_id ?? null);
  const kit = kits.find((k) => k.workflow_id === selected) ?? kits[0] ?? null;
  const urls = exportUrls(bundle.mode);
  const [copied, setCopied] = useState(false);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const withoutKit = bundle.workflows.filter((w) => !kits.some((k) => k.workflow_id === w.id));
  const steps = new Map(bundle.workflows.flatMap((w) => w.graph.steps.map((s) => [`${w.id}:${s.id}`, s.title])));

  async function generate(workflowId: string) {
    setBusy(workflowId);
    setError(null);
    try {
      await generateWorkshopKit(workflowId);
      setSelected(workflowId);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not build the kit.");
    } finally {
      setBusy(null);
    }
  }

  async function copyPrompt(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="Workshop kit"
        lead="A 90 minute hands-on session for one workflow, built from its SOP and adoption map: what stays with a person, one exercise in pairs on real work, and what to keep doing afterwards."
      >
        {kits.length > 1 && (
          <div className="segmented page-head-tabs" role="tablist" aria-label="Workflow">
            {kits.map((k) => (
              <button key={k.workflow_id} type="button" role="tab" aria-selected={k.workflow_id === kit?.workflow_id} className={k.workflow_id === kit?.workflow_id ? "active" : ""} onClick={() => setSelected(k.workflow_id)}>
                {k.workflow_name}
              </button>
            ))}
          </div>
        )}
      </PageHeader>

      {bundle.mode === "live" && withoutKit.length > 0 && (
        <div className="notice notice-info adoption-notice">
          <p>Build a kit for:</p>
          <div className="inline-actions">
            {withoutKit.map((w) => (
              <button key={w.id} type="button" className="btn btn-secondary btn-tight" disabled={busy !== null} onClick={() => generate(w.id)}>
                {busy === w.id ? <Loader2 size={13} className="spin" /> : <Wand2 size={13} />} {w.name}
              </button>
            ))}
          </div>
          {error && <div className="error">{error}</div>}
        </div>
      )}

      {!kit && <div className="empty-panel"><p>No workshop kit yet.</p></div>}

      {kit && (
        <article className="kit">
          <header className="kit-head">
            <div>
              <div className="page-eyebrow">{kit.workflow_name} · {kit.duration_minutes} minutes</div>
              <h2 className="kit-title">{kit.title}</h2>
              <p className="muted-para">For {kit.audience.charAt(0).toLowerCase() + kit.audience.slice(1)}</p>
            </div>
            <div className="inline-actions">
              <a className="btn btn-secondary" href={urls.kitMd(kit.workflow_id)}><FileText size={14} /> Markdown</a>
              <a className="btn btn-secondary" href={urls.kitPdf(kit.workflow_id)}><Download size={14} /> PDF</a>
            </div>
          </header>

          <div className="kit-focus">
            <span className="label-mono">Focus steps</span>
            {kit.focus_steps.map((id) => (
              <span key={id} className="chip chip-plain">{steps.get(`${kit.workflow_id}:${id}`) ?? id}</span>
            ))}
          </div>

          <h3 className="sub-title">By the end, everyone can</h3>
          <ul className="tick-list">{kit.objectives.map((o) => <li key={o}>{o}</li>)}</ul>

          <h3 className="sub-title">Agenda</h3>
          <div className="agenda-bar" aria-hidden="true">
            {kit.agenda.map((item, i) => (
              <span key={item.title} className={`agenda-seg seg-${i % 5}`} style={{ flexGrow: item.minutes }} />
            ))}
          </div>
          <ol className="agenda">
            {kit.agenda.map((item, i) => (
              <li key={item.title}>
                <span className="agenda-min">
                  <span className={`agenda-dot seg-${i % 5}`} aria-hidden="true" />
                  {item.minutes} min
                </span>
                <div>
                  <div className="timeline-focus">{item.title}</div>
                  <p>{item.activity}</p>
                </div>
              </li>
            ))}
          </ol>

          <section className="exercise">
            <div className="page-eyebrow">Hands-on exercise</div>
            <h3 className="exercise-title">{kit.exercise.title}</h3>
            <p>{kit.exercise.scenario}</p>
            <div className="two-col two-col-plain">
              <div>
                <h4 className="mini-title">Bring</h4>
                <ul className="tick-list">{kit.exercise.materials.map((m) => <li key={m}>{m}</li>)}</ul>
              </div>
              <div>
                <h4 className="mini-title">In pairs</h4>
                <ol className="num-list">{kit.exercise.steps.map((m) => <li key={m}>{m}</li>)}</ol>
              </div>
            </div>
            <div className="prompt-box">
              <div className="prompt-head">
                <span className="label-mono">Prompt to try</span>
                <button type="button" className="btn btn-ghost btn-tight" onClick={() => copyPrompt(kit.exercise.prompt_to_try)}>
                  {copied ? <Check size={13} /> : <Copy size={13} />} {copied ? "Copied" : "Copy"}
                </button>
              </div>
              <pre>{kit.exercise.prompt_to_try}</pre>
            </div>
            <div className="two-col two-col-plain">
              <div>
                <h4 className="mini-title">What good looks like</h4>
                <ul className="tick-list">{kit.exercise.what_good_looks_like.map((m) => <li key={m}>{m}</li>)}</ul>
              </div>
              <div className="safety">
                <h4 className="mini-title"><ShieldCheck size={14} aria-hidden="true" /> Check before you use it</h4>
                <ul className="tick-list">{kit.exercise.safety_checks.map((m) => <li key={m}>{m}</li>)}</ul>
              </div>
            </div>
          </section>

          <h3 className="sub-title">Keep doing after the session</h3>
          <ul className="tick-list">{kit.take_home.map((t) => <li key={t}>{t}</li>)}</ul>
          {kit.generated_by === "sample" && <p className="sample-tag">Hand-written sample, not model output</p>}
        </article>
      )}
    </div>
  );
}
