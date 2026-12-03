const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

// Static demo build (VITE_STATIC_DEMO=1): no backend. The sample bakery is read
// from JSON files exported by backend/scripts/export_static_demo.py, and every
// call that needs a backend fails with STATIC_DEMO_NOTE.
export const STATIC_DEMO = import.meta.env.VITE_STATIC_DEMO === "1";
export const STATIC_DEMO_NOTE = "This is the sample. Run Modus locally to capture your own team.";
const STATIC_BASE = `${import.meta.env.BASE_URL}demo/`;
const STATIC_FILES: Record<string, string> = {
  "/demo/org": "org.json",
  "/demo/sample": "sample.json",
  "/auth/me": "me.json",
  "/health": "health.json",
};

export function staticDemoFile(name: string) {
  return `${STATIC_BASE}${name}`;
}

async function staticRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const method = (init?.method ?? "GET").toUpperCase();
  const file = method === "GET" ? STATIC_FILES[path] : undefined;
  if (path === "/notifications" && method === "GET") return [] as T;
  if (!file) throw new Error(STATIC_DEMO_NOTE);
  const response = await fetch(staticDemoFile(file));
  if (!response.ok) throw new Error(`Could not load the sample (${response.status}).`);
  return response.json() as Promise<T>;
}

export type CaptureResponse = {
  workflow_id: string;
  status: string;
};

export type WorkflowStatus = {
  workflow_id: string;
  status: string;
  has_transcript: boolean;
  gaps_total: number;
  gaps_resolved: number;
};

export type ClarifyResponse = {
  question: string | null;
  done: boolean;
  message: string | null;
};

export type SopResponse = {
  workflow_id: string;
  sop: string;
};

export type SourceStatus = "pending" | "processing" | "ready" | "failed";

export type Source = {
  id: string;
  workflow_id: string;
  order: number;
  modality: string;
  label: string | null;
  contributor_role: string | null;
  added_by: string | null;
  status: SourceStatus;
  error: string | null;
  meta: Record<string, unknown> | null;
  assembled_text: string | null;
};

export type CreateWorkflowResponse = {
  workflow_id: string;
  status: string;
};

// FastAPI errors arrive as {"detail": "..."}; show the detail, not the JSON.
function readableError(text: string): string {
  try {
    const parsed = JSON.parse(text) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) => (item && typeof item === "object" && "msg" in item ? String(item.msg) : String(item)))
        .join("; ");
    }
  } catch {
    // Not JSON; fall through to the raw text.
  }
  return text;
}

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  if (STATIC_DEMO) return staticRequest<T>(path, init);
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, init);
  } catch {
    throw new Error(`Can't reach the Modus backend at ${API_BASE_URL}. Is it running?`);
  }
  if (!response.ok) {
    const text = await response.text();
    throw new Error(readableError(text) || response.statusText || `Request failed (${response.status})`);
  }
  // 204 No Content has no body to parse.
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// Workflow identity (sub-stage A).
export async function createWorkflow(
  name: string,
  unit: string,
  contributorRole: string,
) {
  return request<CreateWorkflowResponse>("/workflows", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, unit, contributor_role: contributorRole }),
  });
}

// Source management (sub-stage B).
export async function listSources(workflowId: string) {
  return request<Source[]>(`/workflows/${workflowId}/sources`);
}

export async function addTextSource(
  workflowId: string,
  text: string,
  contributorRole: string | null,
  label?: string,
) {
  return request<Source>(`/workflows/${workflowId}/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      modality: "text",
      raw_text: text,
      label,
      contributor_role: contributorRole,
    }),
  });
}

export async function addFileSource(
  workflowId: string,
  modality: "voice" | "screen" | "document",
  file: Blob,
  filename: string,
  contributorRole: string | null,
  label?: string,
) {
  const body = new FormData();
  body.append("modality", modality);
  body.append("file", file, filename);
  if (label) body.append("label", label);
  if (contributorRole) body.append("contributor_role", contributorRole);
  return request<Source>(`/workflows/${workflowId}/sources`, {
    method: "POST",
    body,
  });
}

// Any file Modus can read. The server picks the modality from the file.
export async function addAnyFileSource(
  workflowId: string,
  file: File,
  contributorRole: string | null,
  label?: string,
) {
  const body = new FormData();
  body.append("modality", "auto");
  body.append("file", file, file.name);
  if (label) body.append("label", label);
  if (contributorRole) body.append("contributor_role", contributorRole);
  return request<Source>(`/workflows/${workflowId}/sources`, { method: "POST", body });
}

export async function addUrlSource(
  workflowId: string,
  url: string,
  contributorRole: string | null,
  label?: string,
) {
  return request<Source>(`/workflows/${workflowId}/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ modality: "url", url, label, contributor_role: contributorRole }),
  });
}

export async function addChatSource(
  workflowId: string,
  messages: Array<{ question: string; answer: string }>,
  contributorRole: string | null,
  label?: string,
) {
  return request<Source>(`/workflows/${workflowId}/sources`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      modality: "chat",
      chat_messages: messages,
      label,
      contributor_role: contributorRole,
    }),
  });
}

export async function deleteSource(workflowId: string, sourceId: string) {
  return request<void>(`/workflows/${workflowId}/sources/${sourceId}`, {
    method: "DELETE",
  });
}

export async function retrySource(workflowId: string, sourceId: string) {
  return request<Source>(
    `/workflows/${workflowId}/sources/${sourceId}/retry`,
    { method: "POST" },
  );
}

export async function updateSource(
  workflowId: string,
  sourceId: string,
  patch: { label?: string; move?: "up" | "down" },
) {
  return request<Source>(`/workflows/${workflowId}/sources/${sourceId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(patch),
  });
}

// Deprecated single-shot endpoints, kept so the backend shims have a caller
// in any old build still in flight. The new capture flow does not use these.
export async function captureText(name: string, unit: string, text: string) {
  return request<CaptureResponse>("/capture/text", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, unit, text }),
  });
}

export async function captureVoice(name: string, unit: string, file: Blob) {
  const body = new FormData();
  body.append("name", name);
  body.append("unit", unit);
  body.append("file", file, "voice.webm");
  return request<CaptureResponse>("/capture/voice", { method: "POST", body });
}

export async function captureScreen(name: string, unit: string, file: Blob) {
  const body = new FormData();
  body.append("name", name);
  body.append("unit", unit);
  body.append("file", file, "screen.webm");
  return request<CaptureResponse>("/capture/screen", { method: "POST", body });
}

export async function getStatus(workflowId: string) {
  return request<WorkflowStatus>(`/workflows/${workflowId}/status`);
}

export async function extractWorkflow(workflowId: string) {
  return request(`/workflows/${workflowId}/extract`, { method: "POST" });
}

export async function startClarification(workflowId: string) {
  return request<ClarifyResponse>(`/workflows/${workflowId}/clarify`, {
    method: "POST",
  });
}

export async function answerClarification(workflowId: string, answer: string) {
  return request<ClarifyResponse>(`/workflows/${workflowId}/clarify/answer`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ answer }),
  });
}

export async function getSop(workflowId: string) {
  return request<SopResponse>(`/workflows/${workflowId}/sop`);
}

export function sopDownloadUrl(workflowId: string) {
  return `${API_BASE_URL}/workflows/${workflowId}/sop/download`;
}

export function sopPdfUrl(workflowId: string) {
  return `${API_BASE_URL}/workflows/${workflowId}/sop/pdf`;
}

// Health and sample mode ------------------------------------------------

export type Health = {
  status: string;
  llm_configured: boolean;
};

export async function getHealth() {
  return request<Health>("/health");
}

export type StepKind = "procedure" | "exception" | "policy" | "handoff";

export type GraphStep = {
  id: string;
  order: number;
  title: string;
  kind?: StepKind;
  terminal?: boolean;
};

export type SampleWorkflow = {
  name: string;
  unit: string;
  walkthrough: string;
  graph: { steps: GraphStep[]; gaps?: Array<{ id: string; description: string; severity: string }> };
  mermaid: string;
  sop: string;
  note: string;
  llm_configured: boolean;
};

export async function getSample() {
  return request<SampleWorkflow>("/demo/sample");
}

export const apiBaseUrl = API_BASE_URL;

// Auth -----------------------------------------------------------------

export type CurrentUser = {
  id: string;
  name: string;
  avatar: string;
  role: string;
  org_name: string;
  org_slug: string;
};

export async function getMe() {
  return request<CurrentUser>("/auth/me");
}

// Library --------------------------------------------------------------

export type WorkflowSummary = {
  id: string;
  name: string;
  unit: string;
  description: string | null;
  status: string;
  version: number;
  created_at: string;
  updated_at: string;
  approved_at: string | null;
  archived: boolean;
  created_by: string | null;
  collaborator_count: number;
  source_count: number;
  current_user_role: string | null;
};

export type SearchResult = WorkflowSummary & { match_reason: string };

export async function listWorkflows() {
  return request<WorkflowSummary[]>("/library");
}

export async function searchWorkflows(q: string) {
  return request<SearchResult[]>(`/library/search?q=${encodeURIComponent(q)}`);
}

export async function approveWorkflow(workflowId: string) {
  return request<WorkflowSummary>(`/library/${workflowId}/approve`, {
    method: "POST",
  });
}

export async function requestUpdate(workflowId: string) {
  return request<WorkflowSummary>(`/library/${workflowId}/request_update`, {
    method: "POST",
  });
}

export async function editWorkflow(
  workflowId: string,
  fields: { name?: string; unit?: string; description?: string | null },
) {
  return request<WorkflowDetail>(`/workflows/${workflowId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(fields),
  });
}

// Workflow detail ------------------------------------------------------

export type Collaborator = {
  member_id: string;
  name: string;
  avatar: string;
  contribution_role: string;
  added_by: string;
  notified: boolean;
};

export type WorkflowVersion = {
  id: string;
  version: number;
  change_summary: string | null;
  changed_by: string;
  created_at: string;
};

export type WorkflowDetail = WorkflowSummary & {
  collaborators: Collaborator[];
  versions: WorkflowVersion[];
};

export async function getWorkflowSummary(workflowId: string) {
  return request<WorkflowDetail>(`/workflows/${workflowId}/summary`);
}

export type WorkflowRecord = {
  workflow_id: string;
  name: string;
  unit: string;
  description: string | null;
  assembled_transcript: string | null;
  status: string;
  version: number;
  approved_at: string | null;
  approved_by: string | null;
  archived: boolean;
  graph: unknown | null;
};

export async function getWorkflow(workflowId: string) {
  return request<WorkflowRecord>(`/workflows/${workflowId}`);
}

export async function duplicateWorkflow(workflowId: string) {
  return request<{ workflow_id: string }>(
    `/workflows/${workflowId}/duplicate`,
    { method: "POST" },
  );
}

export async function archiveWorkflow(workflowId: string) {
  return request<void>(`/workflows/${workflowId}`, { method: "DELETE" });
}

export type Mermaid = { mermaid: string; graph: Record<string, unknown> };
export async function getDiagram(workflowId: string) {
  return request<Mermaid & { workflow_id: string; status: string }>(
    `/workflows/${workflowId}/review/diagram`,
  );
}

// Collaborators --------------------------------------------------------

export type Member = {
  id: string;
  name: string;
  avatar: string;
  role: string;
};

export async function searchMembers(q: string) {
  return request<Member[]>(`/collaborators/members?q=${encodeURIComponent(q)}`);
}

export async function listWorkflowCollaborators(workflowId: string) {
  return request<Collaborator[]>(`/workflows/${workflowId}/collaborators`);
}

export async function addWorkflowCollaborator(
  workflowId: string,
  memberId: string,
  contributionRole: string,
) {
  return request<Collaborator[]>(`/workflows/${workflowId}/collaborators`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      member_id: memberId,
      contribution_role: contributionRole,
    }),
  });
}

export async function removeWorkflowCollaborator(
  workflowId: string,
  memberId: string,
) {
  return request<void>(
    `/workflows/${workflowId}/collaborators/${memberId}`,
    { method: "DELETE" },
  );
}

// Notifications --------------------------------------------------------

export type Notification = {
  id: string;
  member_id: string;
  workflow_id: string;
  workflow_name: string;
  type: string;
  message: string;
  read: boolean;
  created_at: string;
};

export async function getNotifications() {
  return request<Notification[]>("/notifications");
}

export async function markNotificationRead(id: string) {
  return request<void>(`/notifications/${id}/read`, { method: "POST" });
}

export async function markAllNotificationsRead() {
  return request<{ marked_read: number }>("/notifications/read-all", {
    method: "POST",
  });
}

// Delta extraction -----------------------------------------------------

export type DeltaScope = {
  scope: "step" | "section" | "full";
  step_ids: string[] | null;
  change_description: string | null;
};

export async function deltaExtract(workflowId: string, scope: DeltaScope) {
  return request<unknown>(`/workflows/${workflowId}/delta-extract`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(scope),
  });
}
