import { ArrowRight } from "lucide-react";

import type { OrgBundle } from "../api/org";
import {
  Avatar,
  CategoryBadge,
  CategoryBar,
  COMFORT_LABEL,
  EstimateNote,
  PageHeader,
  Section,
  Stat,
  hours,
} from "../components/ui";
import type { NavView } from "../components/Sidebar";

type Props = {
  bundle: OrgBundle;
  onNavigate: (view: NavView) => void;
  onOpenWorkflow: (workflowId: string) => void;
  onOpenRole: (memberId: string) => void;
  onCapture: () => void;
};

export default function Dashboard({ bundle, onNavigate, onOpenWorkflow, onOpenRole, onCapture }: Props) {
  const d = bundle.dashboard;
  const rolesUpdated = d.people.filter((p) => p.has_role_design).length;
  const assessedPct = d.assessable_steps ? Math.round((d.assessed_steps / d.assessable_steps) * 100) : 0;
  const empty = d.workflow_count === 0;

  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="How your team works"
        lead="Every workflow written down, who does each step, and what an AI tool could take on so people get time back."
        actions={
          <>
            <button type="button" className="btn btn-secondary" onClick={() => onNavigate("adoption")}>
              Adoption map
            </button>
            <button type="button" className="btn btn-primary" onClick={onCapture}>
              Capture a workflow
            </button>
          </>
        }
      >
        {!empty && (
          <>
            <div className="stat-grid">
              <Stat label="Workflows" value={d.workflow_count} hint={`${d.assessable_steps} steps`} />
              <Stat
                label="People"
                value={d.people_count}
                hint={rolesUpdated === d.people_count && d.people_count ? "all with updated roles" : `${rolesUpdated} with updated roles`}
              />
              <Stat label="Steps with an owner" value={d.owned_steps} hint={`of ${d.assessable_steps}`} />
              <Stat label="Time given back" value={hours(d.hours_per_week)} hint="a week, estimated" />
            </div>
            <EstimateNote>{d.estimate_note}</EstimateNote>
          </>
        )}
      </PageHeader>

      {empty ? (
        <div className="empty-panel">
          <h2 className="section-title">Nothing captured yet</h2>
          <p>
            Capture a workflow first: type it, say it, record your screen, or upload what you already
            have. Then add your team and run the adoption map.
          </p>
          <button type="button" className="btn btn-secondary" onClick={() => onNavigate("workflows")}>
            Go to workflows <ArrowRight size={14} />
          </button>
        </div>
      ) : (
        <>
          <div className="two-col">
            <Section
              title="Best places to start"
              aside={
                <button type="button" className="link-button" onClick={() => onNavigate("adoption")}>
                  Open the map <ArrowRight size={13} />
                </button>
              }
            >
              <CategoryBar counts={d.counts} />
              <p className="muted-small dash-assessed">
                {d.assessed_steps} of {d.assessable_steps} steps assessed ({assessedPct}%).
              </p>
              <ol className="opp-list">
                {d.top_opportunities.map((o) => (
                  <li key={`${o.workflow_id}:${o.step_id}`}>
                    <button type="button" className="opp-row" onClick={() => onOpenWorkflow(o.workflow_id)}>
                      <span className="opp-main">
                        <span className="opp-title">{o.step_title}</span>
                        <span className="opp-sub">{o.workflow_name}</span>
                      </span>
                      <CategoryBadge category={o.category} size="sm" />
                      <span className="opp-hours" title={o.assumptions}>
                        {hours(o.hours_per_week)}/wk
                      </span>
                    </button>
                  </li>
                ))}
              </ol>
            </Section>

            <Section title="People">
              <ul className="people-mini">
                {d.people.map((p) => (
                  <li key={p.member_id}>
                    <button type="button" className="people-mini-row" onClick={() => onOpenRole(p.member_id)}>
                      <Avatar id={p.member_id} name={p.name} size={30} />
                      <span className="opp-main">
                        <span className="opp-title">{p.name}</span>
                        <span className="opp-sub">
                          {p.role_title}, {COMFORT_LABEL[p.ai_comfort]}
                        </span>
                      </span>
                      <span
                        className="opp-hours"
                        title={p.has_role_design ? "Role updated" : "Role not updated yet"}
                      >
                        {hours(p.hours_given_back)}/wk
                      </span>
                    </button>
                  </li>
                ))}
                {!d.people.length && <li className="muted-para">Add your team on the people page.</li>}
              </ul>
            </Section>
          </div>

          <Section title="Workflows and coverage">
            <div className="table-wrap">
              <table className="v2-table">
                <thead>
                  <tr>
                    <th scope="col">Workflow</th>
                    <th scope="col">Steps</th>
                    <th scope="col">Owned</th>
                    <th scope="col">Assessed</th>
                    <th scope="col" className="th-num">Time back, est.</th>
                  </tr>
                </thead>
                <tbody>
                  {d.workflows.map((w) => (
                    <tr key={w.workflow_id}>
                      <td>
                        <button type="button" className="link-button strong" onClick={() => onOpenWorkflow(w.workflow_id)}>
                          {w.workflow_name}
                        </button>
                      </td>
                      <td className="num">{w.steps}</td>
                      <td>
                        <Meter value={w.owned_steps} max={w.assessable_steps} />
                      </td>
                      <td>
                        <Meter value={w.assessed_steps} max={w.assessable_steps} />
                      </td>
                      <td className="num td-num">{hours(w.hours_per_week)}/wk</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {d.unowned_steps.length > 0 && (
              <p className="muted-para">
                {d.unowned_steps.length} steps have nobody assigned yet. Assign them on each workflow so role
                updates include them.
              </p>
            )}
          </Section>
        </>
      )}
    </div>
  );
}

function Meter({ value, max }: { value: number; max: number }) {
  const pct = max ? Math.round((value / max) * 100) : 0;
  return (
    <span className="meter-row">
      <span className="mini-meter" aria-hidden="true">
        <span style={{ width: `${pct}%` }} />
      </span>
      <span className="num">
        {value}/{max}
      </span>
    </span>
  );
}
