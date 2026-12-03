# plan: modus v2

This file is the working plan for v2 and is kept current as items land.

## The story v2 tells

Modus turns how a small team actually works into three things: clean SOPs, an AI adoption map that says for every step what to hand to AI, where AI helps a person, and what stays human, and redesigned roles so each person knows what changes for them. The framing is augmentation and skill-building. Copy talks about time given back, fewer errors and skills the team keeps. Nothing in the product or its docs is about cutting staff.

## Rules this plan keeps

- One public async function per skill. Model calls only in skills. API and core stay model-free.
- The workflow graph stays the source of truth. Adoption assessments and step assignees live on `Step`. Graph edits go through typed apply functions with step-existence checks.
- Deterministic where it can be. Ranking, the impact and effort matrix, quick wins, the 30/60/90 rollout, hours given back, coverage, and per-person task buckets are computed in `core/`, not by a model. Models write rationale and prose.
- Every time estimate is labelled as an estimate and carries its assumptions.
- No key in the sandbox: every model path is tested with a stubbed client, and sample mode covers every screen with hand-written data that the UI labels as such.

## Decisions and assumptions

- **Modalities.** Uploaded audio rides the existing `voice` modality (Whisper takes mp3, m4a, wav, webm). Uploaded video rides `screen` (Gemini). New modalities: `spreadsheet` (csv, xlsx), `image` (photos of forms, whiteboards, receipts), `email` (eml, mbox) and `url`. `document` widens to pdf, docx, txt, md, html. A multipart upload may send `modality=auto` and the server picks the modality from the file's extension and content type. Migration 0007 widens the modality check.
- **Images move to OpenAI vision**, as the v2 brief asks (OpenAI text, audio and vision; Gemini video). Scanned PDFs stay on Gemini because Gemini reads a PDF directly without a rasterising dependency. AGENTS.md rule 6 is updated to say this.
- **URL fetching** happens inside the ingestion skill with a guard against private, loopback and link-local addresses, a size cap and a timeout. No JavaScript rendering.
- **Size limits.** One cap per format family, enforced on upload with a 413 before anything is written. Defaults: 25 MB audio (Whisper's limit), 200 MB video, 20 MB documents and images, 10 MB spreadsheets and email, 2 MB fetched pages.
- **People.** A `team_members` table holds the typed profile as JSONB plus a consent timestamp. Contact redaction is a pure function in `core/redaction.py`, run before any model call when the box is ticked (the default). The raw CV file is not kept after parsing. `DELETE /people/{id}` removes the row and strips that id from every step's assignees through the apply layer.
- **Step links.** `Step.assignees: list[str]` holds team member ids. Edited only through `core/graph_edits.apply_assignment`, which checks the step exists.
- **Adoption on Step.** `Step.adoption: AdoptionAssessment | None`. The extractor is told to leave it empty and the extraction skill strips it after parsing, so extraction never invents an assessment. The SOP hash ignores `adoption` and `assignees`, so assessing a workflow does not force an SOP re-render.
- **Generated org artefacts** (role redesigns, workshop kits) are stored in one `org_artifacts` table keyed by kind, subject and an inputs hash, so a re-run is skipped when nothing it read has changed.
- **Exports.** Markdown is rendered in code from the typed result, so exports are deterministic. PDF goes through the existing WeasyPrint path.
- **Sample bakery.** Three hand-written workflows, four fictional staff with CV-style profiles, a full adoption map, four role redesigns and one workshop kit. Org views in sample mode are computed by the same `core/` functions the live path uses, from the hand-written inputs.
- **Brand.** Mark and wordmark in SVG, favicon. Type: Instrument Sans for UI, Fraunces for display, JetBrains Mono for data, all self-hosted through Fontsource. Colour tokens as CSS variables with light and dark themes, mirrored in the Tailwind config.
- **CI.** `.github/workflows/ci.yml` runs backend tests and the frontend build. If the push token cannot write workflow files, the file is left out and noted here.

## Order of work

| # | item | status |
|---|---|---|
| 1 | any-modality ingestion: parsers, detection, limits, url, vision, api | done |
| 2 | people: profile skill, redaction, consent, table, api, step assignees | done |
| 3 | adoption map: assessment on Step, skill, apply, org aggregation, api | done |
| 4 | role redesign: skill, task buckets, one-pager export | done |
| 5 | workshop kit: skill, export | done |
| 6 | org dashboard: coverage, opportunities, hours given back | done |
| 7 | brand and design overhaul, sidebar, new pages | done |
| 8 | sample mode for the full story | done |
| 9 | tests, migrations 0007 and 0008, CI | done |
| 10 | screenshots, GIF, README and docs | done |

## Verification

- `cd backend && python -m pytest tests/` passes offline: 326 tests.
- `cd frontend && npm ci && npm run build` passes (`tsc -b` runs inside build).
- GitHub Actions (`.github/workflows/ci.yml`) runs both and was green on the first push.
- Screenshots and the GIF are taken from the built frontend against the backend's sample endpoints by `docs/scripts/take_screenshots.py`.

## Log

- **Rollout rules changed once.** The first version put 13 of 18 sample opportunities in the 60 day phase and none in the 90 day phase, because almost nothing was high effort. The rule now sends medium effort, low impact work to day 90. Written down in `core/adoption.py`.
- **Evidence matching ignores all punctuation.** The first version kept commas, so a quote with a comma the source did not have was marked unverified. Caught by a test.
- **The eval's automatability axis stays skipped.** It checks extractor output for a label; v2 deliberately assesses adoption after extraction. A separate adoption eval is the right next step, noted in the handoff doc.
- **Workflows in live mode** still open in the existing library page; the new steps and AI view, with step assignment, opens from the dashboard and the adoption map. Folding the two workflow views into one is left for later.
- **No live model run.** There was no OpenAI key, so no v2 skill has been run against a real model. Every contract, prompt builder and post-processing check is tested with stub clients, and the sample covers every screen with hand-written data.
- **Diagram colours do not show AI categories yet.** The diagram skill's public surface was left alone; the steps view and the adoption map carry the categories.
- Nothing looped more than twice.
