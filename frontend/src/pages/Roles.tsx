import { Download, FileText, Loader2, Wand2 } from "lucide-react";
import { useEffect, useState } from "react";

import type { AdoptionCategory, OrgBundle, RoleTask } from "../api/org";
import { exportUrls, generateRole } from "../api/org";
import { Avatar, COMFORT_LABEL, EstimateNote, PageHeader, hours } from "../components/ui";

type Props = {
  bundle: OrgBundle;
  selectedId: string | null;
  onSelect: (memberId: string) => void;
  onRefresh: () => void;
};

export default function Roles({ bundle, selectedId, onSelect, onRefresh }: Props) {
  const people = bundle.people;
  const current = selectedId ?? people[0]?.id ?? null;
  const member = people.find((p) => p.id === current) ?? null;
  const role = bundle.roles.find((r) => r.member_id === current) ?? null;
  const urls = exportUrls(bundle.mode);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setError(null), [current]);

  async function generate() {
    if (!current) return;
    setBusy(true);
    setError(null);
    try {
      await generateRole(current);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update this role.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="Roles"
        lead="What changes for each person: what they keep, what AI now drafts for them to check, the new parts of the job and how they learn them. Nobody's role gets smaller."
      />

      <div className="roles-layout">
        <nav className="roles-list" aria-label="People">
          {people.map((p) => {
            const has = bundle.roles.some((r) => r.member_id === p.id);
            return (
              <button
                key={p.id}
                type="button"
                className={`roles-person${p.id === current ? " active" : ""}`}
                aria-current={p.id === current ? "true" : undefined}
                onClick={() => onSelect(p.id)}
              >
                <Avatar id={p.id} name={p.profile.name} size={32} />
                <span className="opp-main">
                  <span className="opp-title">{p.profile.name}</span>
                  <span className="opp-sub">{has ? "Updated role ready" : "Not updated yet"}</span>
                </span>
              </button>
            );
          })}
          {!people.length && <p className="muted-para">Add people first.</p>}
        </nav>

        <div className="role-doc">
          {member && !role && (
            <div className="empty-panel">
              <h2 className="section-title">{member.profile.name}'s role has not been updated yet</h2>
              <p>
                Modus works out their tasks from the steps they are assigned to and the adoption map, then
                writes the updated role and a training plan pitched to how comfortable they are with AI (
                {COMFORT_LABEL[member.profile.ai_comfort]}).
              </p>
              {bundle.mode === "live" && (
                <button type="button" className="btn btn-primary" disabled={busy} onClick={generate}>
                  {busy ? <Loader2 size={14} className="spin" /> : <Wand2 size={14} />} Update this role
                </button>
              )}
              {error && <div className="error">{error}</div>}
            </div>
          )}

          {member && role && (
            <article className="onepager">
              <header className="onepager-head">
                <Avatar id={member.id} name={role.name} size={56} />
                <div>
                  <div className="page-eyebrow">What changes for you</div>
                  <h2 className="onepager-name">{role.name}</h2>
                  <div className="onepager-title">
                    {role.updated_title}
                    {role.updated_title !== role.current_title && <span className="muted-small"> (was {role.current_title})</span>}
                  </div>
                </div>
                <div className="onepager-hours">
                  <span className="stat-value">{hours(role.hours_given_back)}</span>
                  <span className="onepager-hours-hint">a week back, estimated</span>
                </div>
              </header>

              <p className="onepager-summary">{role.summary}</p>
              <blockquote className="onepager-voice">{role.what_changes_for_you}</blockquote>

              <div className="task-columns">
                <TaskColumn tone="keep_human" title="You keep doing" tasks={role.keeps} />
                <TaskColumn tone="ai_assists" title="AI drafts, you review" tasks={role.reviews_ai_draft} />
                <TaskColumn tone="hand_to_ai" title="AI handles, you spot-check" tasks={role.hands_to_ai} />
              </div>

              <div className="two-col two-col-plain">
                <div>
                  <h3 className="sub-title">New parts of the role</h3>
                  <ul className="tick-list">{role.new_tasks.map((t) => <li key={t}>{t}</li>)}</ul>
                </div>
                <div>
                  <h3 className="sub-title">Skills to build</h3>
                  <ul className="tick-list">{role.skills_to_learn.map((t) => <li key={t}>{t}</li>)}</ul>
                </div>
              </div>

              <h3 className="sub-title">Training plan</h3>
              <ol className="timeline">
                {role.training_plan.map((w) => (
                  <li key={w.week}>
                    <span className="timeline-week">Week {w.week}</span>
                    <div>
                      <div className="timeline-focus">{w.focus}</div>
                      <p>{w.activity}</p>
                      <p className="timeline-outcome"><strong>By the end:</strong> {w.outcome}</p>
                    </div>
                  </li>
                ))}
              </ol>

              <footer className="onepager-foot">
                <a className="btn btn-secondary" href={urls.roleMd(role.member_id)}>
                  <FileText size={14} aria-hidden="true" /> Markdown
                </a>
                <a className="btn btn-secondary" href={urls.rolePdf(role.member_id)}>
                  <Download size={14} aria-hidden="true" /> PDF one-pager
                </a>
                {bundle.mode === "live" && (
                  <button type="button" className="btn btn-ghost" onClick={generate} disabled={busy}>
                    {busy ? <Loader2 size={14} className="spin" /> : <Wand2 size={14} />} Refresh
                  </button>
                )}
                {role.generated_by === "sample" && <span className="sample-tag">Hand-written sample, not model output</span>}
              </footer>
              {error && <div className="error">{error}</div>}
              <EstimateNote>{role.estimate_note}</EstimateNote>
            </article>
          )}
        </div>
      </div>
    </div>
  );
}

function TaskColumn({
  tone,
  title,
  tasks,
}: {
  tone: AdoptionCategory;
  title: string;
  tasks: RoleTask[];
}) {
  return (
    <section className={`task-col task-${tone}`}>
      <h3 className="task-col-title">
        <span className={`dot dot-${tone}`} aria-hidden="true" /> {title}
        <span className="task-count">{tasks.length}</span>
      </h3>
      <ul>
        {tasks.map((t) => (
          <li key={`${t.workflow_name}:${t.step_id}`}>
            <span className="task-title">{t.title}</span>
            <span className="task-wf">{t.workflow_name}</span>
            {t.note && <span className="task-note">{t.note}</span>}
          </li>
        ))}
        {!tasks.length && <li className="muted-small">Nothing here</li>}
      </ul>
    </section>
  );
}
