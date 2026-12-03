import { BookOpen, Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

import { STATIC_DEMO, type CurrentUser } from "../api/client";
import type { DataMode } from "../api/org";
import Logo from "./Logo";
import NotificationBell from "./NotificationBell";

export type NavView = "dashboard" | "workflows" | "people" | "adoption" | "roles" | "workshop";

const NAV: ReadonlyArray<{ id: NavView; label: string }> = [
  { id: "dashboard", label: "Overview" },
  { id: "workflows", label: "Workflows" },
  { id: "people", label: "People" },
  { id: "adoption", label: "Adoption map" },
  { id: "roles", label: "Roles" },
  { id: "workshop", label: "Workshop kit" },
];

const MODES: ReadonlyArray<{ id: DataMode; label: string }> = [
  { id: "sample", label: "Sample bakery" },
  { id: "live", label: "Your team" },
];

type Props = {
  active: NavView | null;
  onNavigate: (view: NavView) => void;
  mode: DataMode;
  onModeChange: (mode: DataMode) => void;
  user: CurrentUser | null;
  onOpenWorkflow: (workflowId: string) => void;
};

function useTheme() {
  const [theme, setTheme] = useState<"light" | "dark">(
    () => (document.documentElement.dataset.theme as "light" | "dark") ?? "light",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("modus-theme", theme);
    } catch {
      // Storage can be unavailable in private windows; the theme still applies.
    }
    window.dispatchEvent(new Event("modus-theme"));
  }, [theme]);
  return [theme, setTheme] as const;
}

export default function Sidebar({ active, onNavigate, mode, onModeChange, user, onOpenWorkflow }: Props) {
  const [theme, setTheme] = useTheme();
  return (
    <aside className="sidebar" aria-label="Main">
      <button type="button" className="sidebar-brand" onClick={() => onNavigate("dashboard")} aria-label="Modus, go to the dashboard">
        <Logo />
      </button>

      <nav className="sidebar-nav" aria-label="Pages">
        <ul>
          {NAV.map(({ id, label }) => (
            <li key={id}>
              <button
                type="button"
                className={`nav-item${active === id ? " active" : ""}`}
                aria-current={active === id ? "page" : undefined}
                onClick={() => onNavigate(id)}
              >
                {label}
              </button>
            </li>
          ))}
        </ul>
      </nav>

      <div className="sidebar-section" id="workspace-label">
        Workspace
      </div>
      <ul className="sidebar-group" role="group" aria-labelledby="workspace-label">
        {MODES.filter(({ id }) => !STATIC_DEMO || id === "sample").map(({ id, label }) => (
          <li key={id}>
            <button
              type="button"
              className="nav-item"
              aria-pressed={mode === id}
              onClick={() => onModeChange(id)}
            >
              {label}
            </button>
          </li>
        ))}
      </ul>

      <div className="sidebar-foot">
        <a className="nav-item nav-item-quiet" href="https://github.com/ydntatenda/modus#readme" target="_blank" rel="noreferrer">
          <BookOpen size={16} aria-hidden="true" />
          <span>How Modus works</span>
        </a>
        <div className="sidebar-user">
          {user ? (
            <>
              <span className="avatar" aria-hidden="true">{user.avatar}</span>
              <span className="sidebar-user-text">
                <span className="sidebar-user-name">{user.name}</span>
                <span className="sidebar-user-org">{user.org_name}</span>
              </span>
              <NotificationBell onOpenWorkflow={onOpenWorkflow} />
            </>
          ) : (
            <span className="sidebar-user-org">Backend offline: sample only</span>
          )}
          <button
            type="button"
            className="icon-btn"
            onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
            aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
          >
            {theme === "dark" ? <Sun size={15} /> : <Moon size={15} />}
          </button>
        </div>
      </div>
    </aside>
  );
}
