import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { CurrentUser, DeltaScope, STATIC_DEMO, STATIC_DEMO_NOTE, apiBaseUrl, getHealth, getMe } from "./api/client";
import { DataMode, getOrgBundle } from "./api/org";
import { Stage, Subbar } from "./components/Shell";
import Sidebar, { NavView } from "./components/Sidebar";
import Adoption from "./pages/Adoption";
import Capture from "./pages/Capture";
import Clarify from "./pages/Clarify";
import Dashboard from "./pages/Dashboard";
import Library from "./pages/Library";
import OrgWorkflowPage, { OrgWorkflowList } from "./pages/OrgWorkflow";
import People from "./pages/People";
import Processing from "./pages/Processing";
import Roles from "./pages/Roles";
import Sample from "./pages/Sample";
import Sop from "./pages/Sop";
import Workshop from "./pages/Workshop";

export type UpdateContext = {
  workflowId: string;
  scope: DeltaScope | null;
  // The workflow's `created_by`. Capture needs this to decide whether the
  // current user can edit (delete, rename, reorder) sources added by
  // earlier collaborators. Null when unknown, which keeps the UI safe.
  ownerId: string | null;
};

// Work the processing stage runs: the extraction call Capture chose
// (first extraction or a scoped delta). Held here so Processing runs it
// exactly once.
export type ProcessingJob = () => Promise<unknown>;

type View = NavView | "workflow" | Stage;

const ORG_VIEWS: ReadonlyArray<View> = ["dashboard", "people", "adoption", "roles", "workshop", "workflow"];

function initialMode(): DataMode {
  if (STATIC_DEMO) return "sample";
  try {
    const saved = localStorage.getItem("modus-mode");
    if (saved === "live" || saved === "sample") return saved;
  } catch {
    // Fall through to the sample.
  }
  return "sample";
}

function initialView(): View {
  const hash = window.location.hash.replace("#", "");
  const allowed: View[] = ["dashboard", "workflows", "people", "adoption", "roles", "workshop"];
  return allowed.includes(hash as View) ? (hash as View) : "dashboard";
}

export default function App() {
  const [view, setView] = useState<View>(initialView);
  const [mode, setMode] = useState<DataMode>(initialMode);
  const [workflowId, setWorkflowId] = useState<string | null>(null);
  const [orgWorkflowId, setOrgWorkflowId] = useState<string | null>(null);
  const [roleId, setRoleId] = useState<string | null>(null);
  const [job, setJob] = useState<ProcessingJob | null>(null);
  const [updateContext, setUpdateContext] = useState<UpdateContext | null>(null);
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [userError, setUserError] = useState<string | null>(null);
  const [llmConfigured, setLlmConfigured] = useState<boolean | null>(null);
  const [initialDetailId, setInitialDetailId] = useState<string | null>(null);
  const [sampleCapture, setSampleCapture] = useState(false);
  const queryClient = useQueryClient();

  const bundle = useQuery({
    queryKey: ["org", mode],
    queryFn: () => getOrgBundle(mode),
    enabled: ORG_VIEWS.includes(view) || (view === "workflows" && mode === "sample"),
    retry: false,
  });

  useEffect(() => {
    getMe()
      .then((me) => {
        setUser(me);
        setUserError(null);
      })
      .catch((err) => {
        setUser(null);
        setUserError(err instanceof Error ? err.message : "Could not load your session.");
      });
    getHealth()
      .then((health) => setLlmConfigured(health.llm_configured))
      .catch(() => setLlmConfigured(null));
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem("modus-mode", mode);
    } catch {
      // Not fatal.
    }
  }, [mode]);

  useEffect(() => {
    const nav: View[] = ["dashboard", "workflows", "people", "adoption", "roles", "workshop"];
    if (nav.includes(view)) window.history.replaceState(null, "", `#${view}`);
    document.getElementById("main")?.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }, [view]);

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["org", mode] });

  function navigate(next: NavView) {
    setWorkflowId(null);
    setJob(null);
    setUpdateContext(null);
    setInitialDetailId(null);
    setView(next);
  }

  function openOrgWorkflow(id: string) {
    setOrgWorkflowId(id);
    setView("workflow");
  }

  function openRole(id: string) {
    setRoleId(id);
    setView("roles");
  }

  function handleCaptured(id: string, run: ProcessingJob) {
    setWorkflowId(id);
    setJob(() => run);
    setView("processing");
  }

  function backToLibrary() {
    setWorkflowId(null);
    setJob(null);
    setUpdateContext(null);
    setInitialDetailId(null);
    setSampleCapture(false);
    setView("workflows");
  }

  function openWorkflowInDetail(id: string) {
    setMode("live");
    setInitialDetailId(id);
    setView("workflows");
  }

  function startNewWorkflow(withSample = false) {
    setUpdateContext(null);
    setSampleCapture(withSample);
    setView("capture");
  }

  function addSourcesToExisting(id: string, ownerId: string | null) {
    setWorkflowId(id);
    setUpdateContext({ workflowId: id, scope: null, ownerId });
    setView("capture");
  }

  function updateExisting(id: string, scope: DeltaScope, ownerId: string | null) {
    setWorkflowId(id);
    setUpdateContext({ workflowId: id, scope, ownerId });
    setView("capture");
  }

  const navActive: NavView | null =
    view === "workflow" || view === "library" || view === "sample" || view === "capture" || view === "processing" || view === "clarify" || view === "sop"
      ? "workflows"
      : (view as NavView);
  const inFlow = view === "capture" || view === "processing" || view === "clarify" || view === "sop";
  const orgView = ORG_VIEWS.includes(view) || (view === "workflows" && mode === "sample");

  return (
    <div className="shell">
      <a className="skip-link" href="#main">Skip to content</a>
      <Sidebar
        active={navActive}
        onNavigate={navigate}
        mode={mode}
        onModeChange={(next) => {
          if (STATIC_DEMO && next === "live") return;
          setMode(next);
          if (view === "workflow") setView("workflows");
        }}
        user={user}
        onOpenWorkflow={openWorkflowInDetail}
      />

      <main id="main" tabIndex={-1} className="shell-main">
        {inFlow && <Subbar stage={view as Stage} workflowId={workflowId} onBack={backToLibrary} />}

        {mode === "sample" && orgView && bundle.data?.note && (
          <div className="sample-ribbon" role="note">
            <strong>Sample data.</strong> {bundle.data.note}
            {STATIC_DEMO && <> {STATIC_DEMO_NOTE}</>}
          </div>
        )}
        {STATIC_DEMO && !orgView && view !== "capture" && (
          <div className="sample-ribbon" role="note">
            <strong>Sample data.</strong> {STATIC_DEMO_NOTE}
          </div>
        )}

        {!STATIC_DEMO && llmConfigured === false && (inFlow || mode === "live") && (
          <div className="notice notice-info banner" role="status">
            No OpenAI key is set, so extraction, clarification, SOP writing, the adoption map, role updates and
            workshop kits are switched off. Capture and the form for adding people still work, and{" "}
            <button type="button" className="link-button" onClick={() => { setMode("sample"); navigate("dashboard"); }}>
              the sample bakery shows every screen
            </button>
            . Add <code>OPENAI_API_KEY</code> to <code>backend/.env.local</code> to run it live.
          </div>
        )}

        {orgView && bundle.isLoading && <div className="v2-page"><div className="state-line" aria-busy="true">Loading.</div></div>}
        {orgView && bundle.isError && (
          <div className="v2-page">
            <div className="empty-panel" role="alert">
              <h1 className="section-title">
                {mode === "live" ? "Your team's data is not reachable" : "The sample is not reachable"}
              </h1>
              <p>{bundle.error instanceof Error ? bundle.error.message : "Something went wrong."}</p>
              {mode === "live" ? (
                <p>
                  Live mode needs Postgres with the migrations applied (<code>alembic upgrade head</code>). The
                  sample only needs the backend.{" "}
                  <button type="button" className="link-button" onClick={() => setMode("sample")}>Show the sample bakery</button>
                </p>
              ) : (
                <p>Start the backend (it expects <code>{apiBaseUrl}</code>) and reload.</p>
              )}
            </div>
          </div>
        )}

        {bundle.data && orgView && (
          <>
            {view === "dashboard" && (
              <Dashboard
                bundle={bundle.data}
                onNavigate={navigate}
                onOpenWorkflow={openOrgWorkflow}
                onOpenRole={openRole}
                onCapture={() => startNewWorkflow(false)}
              />
            )}
            {view === "workflows" && <OrgWorkflowList bundle={bundle.data} onOpen={openOrgWorkflow} onCapture={() => startNewWorkflow(false)} />}
            {view === "workflow" && orgWorkflowId && (
              <OrgWorkflowPage bundle={bundle.data} workflowId={orgWorkflowId} onBack={() => setView("workflows")} onRefresh={refresh} />
            )}
            {view === "people" && <People bundle={bundle.data} onRefresh={refresh} onOpenRole={openRole} />}
            {view === "adoption" && <Adoption bundle={bundle.data} onRefresh={refresh} onOpenWorkflow={openOrgWorkflow} />}
            {view === "roles" && <Roles bundle={bundle.data} selectedId={roleId} onSelect={setRoleId} onRefresh={refresh} />}
            {view === "workshop" && <Workshop bundle={bundle.data} onRefresh={refresh} />}
          </>
        )}

        {view === "workflows" && mode === "live" && user && (
          <Library
            user={user}
            initialWorkflowId={initialDetailId}
            onNewWorkflow={() => startNewWorkflow(false)}
            onTrySample={() => startNewWorkflow(true)}
            onOpenSample={() => setMode("sample")}
            onUpdateFlow={updateExisting}
            onAddSources={addSourcesToExisting}
          />
        )}
        {(view === "workflows" || inFlow) && mode === "live" && !user && !inFlow && (
          <div className="workarea">
            <div className="canvas">
              {userError ? (
                <div className="empty-state" role="alert">
                  <h1 className="page-title">The backend isn't answering</h1>
                  <p className="page-sub">{userError}</p>
                  <p className="page-sub">
                    Start it with <code>docker compose up</code>, or run <code>uvicorn app.main:app --reload</code>{" "}
                    from <code>backend/</code>, then reload this page. The app expects it at <code>{apiBaseUrl}</code>.
                  </p>
                </div>
              ) : (
                <div className="state-line" aria-busy="true">Loading your session.</div>
              )}
            </div>
          </div>
        )}
        {view === "sample" && (
          <Sample onBack={() => navigate("workflows")} onTryCapture={user ? () => startNewWorkflow(true) : undefined} />
        )}
        {view === "capture" && STATIC_DEMO && (
          <div className="v2-page">
            <div className="empty-panel" role="note">
              <h1 className="section-title">Capture is switched off in the hosted sample</h1>
              <p>
                {STATIC_DEMO_NOTE} Locally, Modus reads a spoken walkthrough, a screen recording, documents,
                spreadsheets, photos of paper forms, email and web pages, then turns them into a workflow you can
                check step by step.
              </p>
              <p>
                <button type="button" className="link-button" onClick={() => setView("sample")}>
                  See one sample workflow go from walkthrough to SOP
                </button>
              </p>
            </div>
          </div>
        )}
        {view === "capture" && user && !STATIC_DEMO && (
          <Capture
            currentUser={user}
            onCaptured={handleCaptured}
            updateContext={updateContext}
            useSample={sampleCapture}
            llmConfigured={llmConfigured}
            onOpenSample={() => setView("sample")}
          />
        )}
        {view === "capture" && !user && !STATIC_DEMO && (
          <div className="v2-page">
            <div className="empty-panel" role="alert">
              <h1 className="section-title">Capture needs the backend</h1>
              <p>{userError ?? "Loading your session."}</p>
            </div>
          </div>
        )}
        {view === "processing" && workflowId && job && (
          <Processing workflowId={workflowId} job={job} onReady={() => setView("clarify")} onBack={backToLibrary} />
        )}
        {view === "clarify" && workflowId && <Clarify workflowId={workflowId} onReadyForSop={() => setView("sop")} />}
        {view === "sop" && workflowId && <Sop workflowId={workflowId} onStartOver={backToLibrary} />}
      </main>
    </div>
  );
}
