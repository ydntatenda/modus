// Shared building blocks for the v2 pages: badges for AI categories and
// step kinds, avatars, stat tiles, page headers and the notes that keep
// estimates and sample data honest.

import { ReactNode } from "react";

import type { AdoptionCategory, AiComfort, StepKind, TeamMember } from "../api/org";

// Labels for badges, filters and headings (sentence case).
export const CATEGORY_LABEL: Record<AdoptionCategory, string> = {
  hand_to_ai: "Hand to AI",
  ai_assists: "AI assists",
  keep_human: "Stays with a person",
};

// The same categories inside running text, after a count ("6 hand to AI").
export const CATEGORY_PHRASE: Record<AdoptionCategory, string> = {
  hand_to_ai: "hand to AI",
  ai_assists: "AI assists",
  keep_human: "stay with a person",
};

export const CATEGORY_HINT: Record<AdoptionCategory, string> = {
  hand_to_ai: "AI does the step; a person spot-checks",
  ai_assists: "A person does the step; AI drafts or checks",
  keep_human: "Needs a person's judgement, hands or relationships",
};

export const TOOL_LABEL: Record<string, string> = {
  custom_gpt: "Custom GPT",
  chat_assistant: "Chat assistant",
  email_drafting: "Email drafting",
  document_extraction: "Document reading",
  spreadsheet_automation: "Spreadsheet",
  scheduling: "Scheduling",
  form_or_checklist: "Form or checklist",
  accounting_integration: "Accounting software",
  none: "No tool",
};

export const COMFORT_LABEL: Record<AiComfort, string> = {
  new: "new to AI tools",
  curious: "has tried AI tools",
  confident: "uses AI at work",
  advanced: "sets up AI for others",
};

export const FLAG_LABEL: Record<string, string> = {
  customer_data: "Customer data",
  personal_data: "Personal data",
  payment_data: "Payment data",
  money_movement: "Moves money",
  external_communication: "Goes outside the team",
  food_safety: "Food safety",
  legal_or_compliance: "Legal",
  judgement_call: "Judgement call",
};

export function CategoryBadge({ category, size = "md" }: { category: AdoptionCategory; size?: "sm" | "md" }) {
  return (
    <span className={`cat-badge cat-${category} cat-${size}`} title={CATEGORY_HINT[category]}>
      {CATEGORY_LABEL[category]}
    </span>
  );
}

const KIND_LABEL: Record<Exclude<StepKind, "procedure">, string> = {
  exception: "Exception",
  policy: "Policy",
  handoff: "Handoff",
};

export function KindBadge({ kind }: { kind: StepKind }) {
  if (kind === "procedure") return null;
  return <span className={`kind-chip kind-chip-${kind}`}>{KIND_LABEL[kind]}</span>;
}

export function Chip({ children, tone = "plain" }: { children: ReactNode; tone?: "plain" | "warn" | "ok" }) {
  return <span className={`chip chip-${tone}`}>{children}</span>;
}

export function initials(name: string) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

const AVATAR_TONES = 5;
function tone(id: string) {
  let hash = 0;
  for (const ch of id) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return hash % AVATAR_TONES;
}

export function Avatar({ id, name, size = 28 }: { id: string; name: string; size?: number }) {
  return (
    <span
      className={`person-avatar tone-${tone(id)}`}
      style={{ width: size, height: size, fontSize: Math.round(size * 0.38) }}
      title={name}
      aria-hidden="true"
    >
      {initials(name)}
    </span>
  );
}

export function AvatarStack({ ids, people }: { ids: string[]; people: TeamMember[] }) {
  if (!ids.length) return <span className="muted-small">Nobody yet</span>;
  const names = ids.map((id) => people.find((p) => p.id === id)?.profile.name ?? "removed");
  return (
    <span className="avatar-stack" aria-label={`Done by ${names.join(", ")}`}>
      {ids.map((id, i) => (
        <Avatar key={id} id={id} name={names[i]} size={24} />
      ))}
    </span>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: ReactNode }) {
  return (
    <div className="stat">
      <div className="stat-label">{label}</div>
      <div className="stat-value">
        {value}
        {hint && <span className="stat-hint">{hint}</span>}
      </div>
    </div>
  );
}

export function PageHeader({
  eyebrow,
  title,
  lead,
  actions,
  children,
}: {
  eyebrow?: ReactNode;
  title: string;
  lead?: ReactNode;
  actions?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <header className="page-head">
      <div className="page-head-top">
        <div>
          {eyebrow && <div className="page-eyebrow">{eyebrow}</div>}
          <h1 className="display-title">{title}</h1>
          {lead && <p className="page-lead">{lead}</p>}
        </div>
        {actions && <div className="page-actions">{actions}</div>}
      </div>
      {children}
    </header>
  );
}

export function EstimateNote({ children }: { children: ReactNode }) {
  return (
    <p className="estimate-note">
      <span>{children}</span>
    </p>
  );
}

export function hours(value: number) {
  if (!value) return "0 h";
  if (value < 1) return `${Math.round(value * 60)} min`;
  return `${value.toFixed(1).replace(/\.0$/, "")} h`;
}

export function Section({
  title,
  aside,
  children,
  className,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`v2-section${className ? ` ${className}` : ""}`}>
      <div className="v2-section-head">
        <h2 className="section-title">{title}</h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function CategoryBar({ counts }: { counts: Record<AdoptionCategory, number> }) {
  const total = counts.hand_to_ai + counts.ai_assists + counts.keep_human;
  if (!total) return null;
  const order: AdoptionCategory[] = ["hand_to_ai", "ai_assists", "keep_human"];
  return (
    <div className="cat-bar-wrap">
      <div className="cat-bar" role="img" aria-label={order.map((c) => `${counts[c]} ${CATEGORY_PHRASE[c]}`).join(", ")}>
        {order.map((c) =>
          counts[c] ? <span key={c} className={`cat-seg cat-seg-${c}`} style={{ flexGrow: counts[c] }} /> : null,
        )}
      </div>
      <ul className="cat-legend">
        {order.map((c) => (
          <li key={c}>
            <span className={`dot dot-${c}`} aria-hidden="true" />
            <strong>{counts[c]}</strong> {CATEGORY_PHRASE[c]}
          </li>
        ))}
      </ul>
    </div>
  );
}

// Sentence case for a label that is stored lowercase because it also runs
// inside sentences ("Head baker, new to AI tools").
export function capitalise(text: string) {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}
