import { FileUp, Loader2, LockKeyhole, Trash2, UserPlus } from "lucide-react";
import { FormEvent, useState } from "react";

import type { AiComfort, OrgBundle, Profile } from "../api/org";
import { createPerson, deletePerson, importPerson } from "../api/org";
import { Avatar, Chip, COMFORT_LABEL, PageHeader, capitalise, hours } from "../components/ui";

type Props = {
  bundle: OrgBundle;
  onRefresh: () => void;
  onOpenRole: (memberId: string) => void;
};

type AddMode = "cv" | "describe" | "form";

const SPLIT = (text: string) =>
  text
    .split(/[,\n]/)
    .map((s) => s.trim())
    .filter(Boolean);

export default function People({ bundle, onRefresh, onOpenRole }: Props) {
  const live = bundle.mode === "live";
  const loads = new Map(bundle.dashboard.people.map((p) => [p.member_id, p]));
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function remove(id: string, name: string) {
    if (!window.confirm(`Delete ${name}? Their profile and role update are removed, and they are taken off every step.`)) return;
    setDeleting(id);
    setError(null);
    try {
      await deletePerson(id);
      onRefresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete.");
    } finally {
      setDeleting(null);
    }
  }

  return (
    <div className="v2-page">
      <PageHeader
        eyebrow={bundle.org_name}
        title="People"
        lead="Who is on the team, what they do and how comfortable they are with AI tools. Role updates and training plans start from here."
        actions={
          live ? (
            <button type="button" className="btn btn-primary" onClick={() => setAdding((v) => !v)} aria-expanded={adding}>
              <UserPlus size={14} aria-hidden="true" /> Add a person
            </button>
          ) : null
        }
      >
        {!live && (
          <p className="page-note">
            These four people are fictional. Their profiles were written by hand in the style of a short CV, to
            show what Modus builds from one. Switch to “Your team” to add real people.
          </p>
        )}
      </PageHeader>

      {live && adding && (
        <AddPerson
          onDone={() => {
            setAdding(false);
            onRefresh();
          }}
        />
      )}
      {error && <div className="error">{error}</div>}

      <div className="person-grid">
        {bundle.people.map((member) => {
          const p = member.profile;
          const load = loads.get(member.id);
          return (
            <article key={member.id} className="person-card">
              <header className="person-head">
                <Avatar id={member.id} name={p.name} size={44} />
                <div>
                  <h2 className="person-name">{p.name}</h2>
                  <div className="person-role">{p.role_title}</div>
                </div>
              </header>
              <p className="person-summary">{p.summary}</p>
              <div className={`comfort comfort-${p.ai_comfort}`}>
                <ComfortScale value={p.ai_comfort} />
                <span>{capitalise(COMFORT_LABEL[p.ai_comfort])}</span>
              </div>
              {p.ai_comfort_note && <p className="person-note">“{p.ai_comfort_note}”</p>}
              <div className="person-block">
                <div className="label-mono">Skills</div>
                <div className="chip-row">{p.skills.map((s) => <Chip key={s}>{s}</Chip>)}</div>
              </div>
              <div className="person-block">
                <div className="label-mono">Tools</div>
                <div className="chip-row">{p.tools.map((s) => <Chip key={s}>{s}</Chip>)}</div>
              </div>
              <footer className="person-foot">
                <span className="muted-small">
                  {load ? `${load.steps} steps · ${hours(load.hours_given_back)} a week back, est.` : "No steps yet"}
                </span>
                <span className="person-actions">
                  <button type="button" className="link-button" onClick={() => onOpenRole(member.id)}>
                    Role update
                  </button>
                  {live && (
                    <button
                      type="button"
                      className="icon-btn"
                      aria-label={`Delete ${p.name}`}
                      disabled={deleting === member.id}
                      onClick={() => remove(member.id, p.name)}
                    >
                      {deleting === member.id ? <Loader2 size={14} className="spin" /> : <Trash2 size={14} />}
                    </button>
                  )}
                </span>
              </footer>
              <p className="consent-line">
                <LockKeyhole size={12} aria-hidden="true" /> {member.consent_note}
              </p>
            </article>
          );
        })}
        {!bundle.people.length && <p className="muted-para">Nobody added yet.</p>}
      </div>
    </div>
  );
}

const COMFORT_ORDER: AiComfort[] = ["new", "curious", "confident", "advanced"];

function ComfortScale({ value }: { value: AiComfort }) {
  const level = COMFORT_ORDER.indexOf(value);
  return (
    <span className="comfort-scale" aria-hidden="true">
      {COMFORT_ORDER.map((c, i) => (
        <span key={c} className={i <= level ? "on" : ""} />
      ))}
    </span>
  );
}

function AddPerson({ onDone }: { onDone: () => void }) {
  const [mode, setMode] = useState<AddMode>("cv");
  const [consent, setConsent] = useState(false);
  const [redact, setRedact] = useState(true);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState("");
  const [summary, setSummary] = useState("");
  const [skills, setSkills] = useState("");
  const [tools, setTools] = useState("");
  const [comfort, setComfort] = useState<AiComfort>("new");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "form") {
        const profile: Profile = {
          name: name.trim(),
          role_title: role.trim(),
          summary: summary.trim(),
          responsibilities: [],
          skills: SPLIT(skills),
          tools: SPLIT(tools),
          ai_comfort: comfort,
          ai_comfort_note: null,
          hours_per_week: null,
        };
        await createPerson(profile, consent);
        onDone();
      } else {
        const result = await importPerson({
          file: mode === "cv" ? file : null,
          text: mode === "describe" ? text : undefined,
          nameHint: name.trim() || undefined,
          consent,
          redact,
        });
        const removed = Object.values(result.redaction_counts).reduce((a, b) => a + b, 0);
        setNotice(redact ? `Added. ${removed} contact details were removed before the model read it.` : "Added.");
        setTimeout(onDone, 900);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add that person.");
    } finally {
      setBusy(false);
    }
  }

  const ready =
    consent &&
    (mode === "form" ? name.trim() && role.trim() && summary.trim() : mode === "cv" ? file : text.trim());

  return (
    <form className="add-person" onSubmit={submit}>
      <div className="segmented" role="tablist" aria-label="How to add them">
        {([
          ["cv", "Upload a CV"],
          ["describe", "A short description"],
          ["form", "Fill in a form"],
        ] as Array<[AddMode, string]>).map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={mode === id} className={mode === id ? "active" : ""} onClick={() => setMode(id)}>
            {label}
          </button>
        ))}
      </div>

      <div className="privacy-box">
        <LockKeyhole size={16} aria-hidden="true" />
        <div>
          <strong>Their data stays here.</strong> Profiles are stored in this Modus database only, with no
          contact fields. The CV file itself is read once and not kept. With redaction on, email addresses,
          phone numbers, street addresses and profile links are removed in code before any model reads the
          text. You can delete a person at any time.
        </div>
      </div>

      <div className="form-grid">
        <label className="field">
          <span className="field-label">Name {mode !== "form" && <span className="muted-small">(optional)</span>}</span>
          <input className="text-input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="off" />
        </label>

        {mode === "cv" && (
          <label className="field field-wide">
            <span className="field-label">CV (PDF, Word, text or Markdown, under 5 MB)</span>
            <span className="file-drop">
              <FileUp size={16} aria-hidden="true" />
              <input type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            </span>
          </label>
        )}
        {mode === "describe" && (
          <label className="field field-wide">
            <span className="field-label">In their own words: what they do, what they are good at, which tools they use, and how they feel about AI</span>
            <textarea className="text-input" rows={5} value={text} onChange={(e) => setText(e.target.value)} />
          </label>
        )}
        {mode === "form" && (
          <>
            <label className="field">
              <span className="field-label">Job title</span>
              <input className="text-input" value={role} onChange={(e) => setRole(e.target.value)} />
            </label>
            <label className="field field-wide">
              <span className="field-label">What they do, in a sentence or two</span>
              <textarea className="text-input" rows={2} value={summary} onChange={(e) => setSummary(e.target.value)} />
            </label>
            <label className="field">
              <span className="field-label">Skills, separated by commas</span>
              <input className="text-input" value={skills} onChange={(e) => setSkills(e.target.value)} />
            </label>
            <label className="field">
              <span className="field-label">Tools, separated by commas</span>
              <input className="text-input" value={tools} onChange={(e) => setTools(e.target.value)} />
            </label>
            <label className="field">
              <span className="field-label">Comfort with AI</span>
              <select className="text-input" value={comfort} onChange={(e) => setComfort(e.target.value as AiComfort)}>
                {COMFORT_ORDER.map((c) => (
                  <option key={c} value={c}>{capitalise(COMFORT_LABEL[c])}</option>
                ))}
              </select>
            </label>
          </>
        )}
      </div>

      <div className="check-row">
        <label className="check">
          <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required />
          <span>This person has agreed to their profile being added.</span>
        </label>
        {mode !== "form" && (
          <label className="check">
            <input type="checkbox" checked={redact} onChange={(e) => setRedact(e.target.checked)} />
            <span>Remove contact details before any model reads it (recommended).</span>
          </label>
        )}
      </div>

      <div className="inline-actions">
        <button type="submit" className="btn btn-primary" disabled={!ready || busy}>
          {busy && <Loader2 size={14} className="spin" />} Add to the team
        </button>
      </div>
      {notice && <div className="notice notice-info">{notice}</div>}
      {error && <div className="error">{error}</div>}
    </form>
  );
}
