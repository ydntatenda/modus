// Types and calls for the organisation view: people, the AI adoption map,
// role redesigns, workshop kits and the dashboard. The same OrgBundle shape
// comes from the live database (/org/overview) or the hand-written sample
// (/demo/org), so every page works the same way in both modes.

import { STATIC_DEMO, apiBaseUrl, request, staticDemoFile } from "./client";

export type DataMode = "sample" | "live";

export type AdoptionCategory = "hand_to_ai" | "ai_assists" | "keep_human";
export type Effort = "low" | "medium" | "high";
export type Quadrant = "quick_win" | "big_bet" | "fill_in" | "later";
export type StepKind = "procedure" | "exception" | "policy" | "handoff";
export type AiComfort = "new" | "curious" | "confident" | "advanced";

export type AdoptionAssessment = {
  category: AdoptionCategory;
  rationale: string;
  suggested_tool: string;
  tool_note: string | null;
  time_saved: { minutes_per_run: number; runs_per_week: number; assumptions: string };
  effort: Effort;
  risk_flags: string[];
  human_check: string | null;
  confidence: number;
  evidence: string;
  source_label: string | null;
  evidence_verified: boolean;
  assessed_by: "model" | "person" | "sample";
};

export type OrgStep = {
  id: string;
  order: number;
  title: string;
  description: string;
  kind: StepKind;
  inputs: string[];
  outputs: string[];
  tools_used: string[];
  approver: string | null;
  notes: string | null;
  terminal: boolean;
  assignees: string[];
  adoption: AdoptionAssessment | null;
  decision_rules: Array<{ condition: string; then_step_id: string; else_step_id: string | null }>;
};

export type OrgGraph = {
  id: string;
  name: string;
  description: string;
  unit: string;
  steps: OrgStep[];
  gaps: Array<{ id: string; description: string; severity: string; resolved: boolean }>;
};

export type OrgWorkflow = {
  id: string;
  name: string;
  unit: string;
  status: string;
  description: string;
  graph: OrgGraph;
  mermaid: string;
  sop: string | null;
  sources: Array<{ label: string; modality: string; excerpt: string | null }>;
};

export type Profile = {
  name: string;
  role_title: string;
  summary: string;
  responsibilities: string[];
  skills: string[];
  tools: string[];
  ai_comfort: AiComfort;
  ai_comfort_note: string | null;
  hours_per_week: number | null;
};

export type TeamMember = {
  id: string;
  profile: Profile;
  source: "cv" | "self_description" | "form" | "sample";
  redacted: boolean;
  consent_note: string;
  created_at: string | null;
};

export type Opportunity = {
  workflow_id: string;
  workflow_name: string;
  step_id: string;
  step_title: string;
  category: AdoptionCategory;
  suggested_tool: string;
  tool_note: string | null;
  rationale: string;
  human_check: string | null;
  evidence: string;
  source_label: string | null;
  evidence_verified: boolean;
  risk_flags: string[];
  confidence: number;
  effort: Effort;
  impact: "low" | "medium" | "high";
  quadrant: Quadrant;
  minutes_per_run: number;
  runs_per_week: number;
  hours_per_week: number;
  assumptions: string;
  score: number;
  assessed_by: string;
  assignees: string[];
};

export type RolloutPhase = {
  key: "days_30" | "days_60" | "days_90";
  label: string;
  focus: string;
  why: string;
  items: Opportunity[];
  hours_per_week: number;
};

export type CategoryCount = Record<AdoptionCategory, number>;

export type OrgAdoption = {
  opportunities: Opportunity[];
  keep_human: Opportunity[];
  counts: CategoryCount;
  quadrants: Record<Quadrant, string[]>;
  quick_wins: Opportunity[];
  rollout: RolloutPhase[];
  hours_per_week: number;
  assessed_steps: number;
  assessable_steps: number;
  unassessed_workflows: string[];
  estimate_note: string;
};

export type RoleTask = {
  workflow_name: string;
  step_id: string;
  title: string;
  note: string | null;
  hours_per_week: number;
};

export type RoleRedesign = {
  member_id: string;
  name: string;
  current_title: string;
  updated_title: string;
  summary: string;
  keeps: RoleTask[];
  reviews_ai_draft: RoleTask[];
  hands_to_ai: RoleTask[];
  new_tasks: string[];
  skills_to_learn: string[];
  training_plan: Array<{ week: number; focus: string; activity: string; outcome: string }>;
  what_changes_for_you: string;
  hours_given_back: number;
  generated_by: "model" | "sample";
  estimate_note: string;
};

export type WorkshopKit = {
  workflow_id: string;
  workflow_name: string;
  title: string;
  audience: string;
  duration_minutes: number;
  objectives: string[];
  agenda: Array<{ minutes: number; title: string; activity: string }>;
  exercise: {
    title: string;
    scenario: string;
    materials: string[];
    steps: string[];
    prompt_to_try: string;
    what_good_looks_like: string[];
    safety_checks: string[];
  };
  take_home: string[];
  focus_steps: string[];
  generated_by: "model" | "sample";
};

export type Dashboard = {
  workflow_count: number;
  people_count: number;
  assessable_steps: number;
  owned_steps: number;
  coverage: number;
  assessed_steps: number;
  counts: CategoryCount;
  hours_per_week: number;
  workflows: Array<{
    workflow_id: string;
    workflow_name: string;
    status: string;
    steps: number;
    assessable_steps: number;
    owned_steps: number;
    assessed_steps: number;
    hours_per_week: number;
  }>;
  people: Array<{
    member_id: string;
    name: string;
    role_title: string;
    ai_comfort: AiComfort;
    steps: number;
    hours_given_back: number;
    has_role_design: boolean;
  }>;
  top_opportunities: Opportunity[];
  unowned_steps: Array<{ workflow_id: string; workflow_name: string; step_id: string; step_title: string }>;
  estimate_note: string;
};

export type OrgBundle = {
  mode: DataMode;
  org_name: string;
  note: string | null;
  workflows: OrgWorkflow[];
  people: TeamMember[];
  adoption: OrgAdoption;
  roles: RoleRedesign[];
  workshop_kits: WorkshopKit[];
  dashboard: Dashboard;
};

export function getOrgBundle(mode: DataMode) {
  return request<OrgBundle>(mode === "sample" ? "/demo/org" : "/org/overview");
}

// -- live actions ------------------------------------------------------------

export function createPerson(profile: Profile, consent: boolean) {
  return request<TeamMember>("/people", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile, consent }),
  });
}

export function importPerson(input: {
  file?: File | null;
  text?: string;
  nameHint?: string;
  consent: boolean;
  redact: boolean;
}) {
  const body = new FormData();
  body.append("consent", String(input.consent));
  body.append("redact", String(input.redact));
  if (input.nameHint) body.append("name_hint", input.nameHint);
  if (input.file) body.append("file", input.file, input.file.name);
  if (input.text) body.append("text", input.text);
  return request<{ member: TeamMember; redaction_counts: Record<string, number> }>("/people/import", {
    method: "POST",
    body,
  });
}

export function deletePerson(memberId: string) {
  return request<{ id: string; removed_from_steps: number }>(`/people/${memberId}`, { method: "DELETE" });
}

export function setStepAssignees(workflowId: string, stepId: string, memberIds: string[]) {
  return request<{ assignees: string[] }>(`/workflows/${workflowId}/steps/${stepId}/assignees`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ member_ids: memberIds, mode: "set" }),
  });
}

export function assessWorkflow(workflowId: string) {
  return request<{ assessed: number; missing_step_ids: string[]; adjustments: string[] }>(
    `/workflows/${workflowId}/adoption`,
    { method: "POST" },
  );
}

export function generateRole(memberId: string) {
  return request<RoleRedesign>(`/roles/${memberId}`, { method: "POST" });
}

export function generateWorkshopKit(workflowId: string) {
  return request<WorkshopKit>(`/workflows/${workflowId}/workshop-kit`, { method: "POST" });
}

export function exportUrls(mode: DataMode) {
  const base = apiBaseUrl;
  if (STATIC_DEMO) {
    return {
      roleMd: (id: string) => staticDemoFile(`exports/role-${id}.md`),
      rolePdf: (id: string) => staticDemoFile(`exports/role-${id}.pdf`),
      kitMd: (id: string) => staticDemoFile(`exports/kit-${id}.md`),
      kitPdf: (id: string) => staticDemoFile(`exports/kit-${id}.pdf`),
      adoptionMd: staticDemoFile("exports/adoption.md"),
    };
  }
  if (mode === "sample") {
    return {
      roleMd: (id: string) => `${base}/demo/org/roles/${id}/export.md`,
      rolePdf: (id: string) => `${base}/demo/org/roles/${id}/export.pdf`,
      kitMd: (id: string) => `${base}/demo/org/workshop/${id}/export.md`,
      kitPdf: (id: string) => `${base}/demo/org/workshop/${id}/export.pdf`,
      adoptionMd: `${base}/demo/org/adoption/export.md`,
    };
  }
  return {
    roleMd: (id: string) => `${base}/roles/${id}/export.md`,
    rolePdf: (id: string) => `${base}/roles/${id}/export.pdf`,
    kitMd: (id: string) => `${base}/workflows/${id}/workshop-kit/export.md`,
    kitPdf: (id: string) => `${base}/workflows/${id}/workshop-kit/export.pdf`,
    adoptionMd: `${base}/org/adoption/export.md`,
  };
}
