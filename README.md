<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/modus-logo-dark.svg">
    <img src="docs/brand/modus-logo.svg" alt="Modus" width="168">
  </picture>
</p>

**Modus turns how a small team actually works into SOPs, an AI adoption map of which steps AI takes on, assists with or leaves with a person, and updated roles that say what changes for each person.**

Try the sample: https://ydntatenda.github.io/modus/

The sample is a fictional bakery. Its workflows, staff, assessments, role updates and workshop kit were written by hand, and the app labels them as sample data on every page. They are not model output and not a real business. The hosted sample runs in the browser with no backend, so capture is switched off there.

![A tour of the sample bakery: overview, workflows, steps and AI, SOP, adoption map, reasoning, people, a role update, the workshop kit and capture](docs/images/demo-tour.gif)

| | |
|---|---|
| ![The overview: workflows, people, step ownership and estimated hours given back](docs/images/dashboard.png) | ![The adoption map with category counts and the 30, 60 and 90 day plan](docs/images/adoption-map.png) |
| The overview | The adoption map |
| ![One step's reasoning: the quote it rests on, found in the source, the estimate and its assumptions](docs/images/adoption-reasoning.png) | ![A role update: what the person keeps, reviews and hands over, with a training plan](docs/images/role-priya.png) |
| Every call shows its reasoning and its source | What changes for one person |
| ![Steps of a workflow with their AI category and who does each one](docs/images/workflow-steps.png) | ![The workshop kit: agenda, exercise and prompt to try](docs/images/workshop-kit.png) |
| Steps, AI categories and owners | A workshop kit |

## What it does

A person describes how a piece of work gets done: typed, spoken, recorded on screen, or as files the team already has (a Word document, a spreadsheet, a photo of a paper checklist, an email thread, a web page). Modus pulls out the steps, asks about gaps one question at a time, draws the flow and writes a numbered SOP with exceptions, policies and handoffs set apart.

For every step a person does, the adoption map says whether to hand it to AI, have AI assist, or leave it with a person. Each call carries its reasoning, a quote from the source it rests on (checked word for word in code), a suggested tool, what a person still checks, and an estimate of time given back with its assumptions written out. Steps that move money, touch payment data, food safety or the law are never handed to AI. Across workflows, opportunities are ranked and laid out as a 30, 60 and 90 day plan.

For each person, Modus writes what they keep, what AI drafts for them to review, what AI handles while they spot check, new parts of the role, skills to build and a short training plan. It also builds a workshop kit for a hands-on session on one workflow.

The framing is time given back, fewer errors and skills the team keeps. Modus never suggests cutting a role or hours. Every hours figure is an estimate and is labelled as one; nothing in Modus measures real time saved.

## Run it locally

You need Docker Desktop. The sample works with no key. The live pipeline needs an OpenAI key, and screen recordings, video and scanned PDFs also need a Google key.

```bash
git clone https://github.com/ydntatenda/modus.git
cd modus

cp backend/.env.example backend/.env.local
# optional: set OPENAI_API_KEY and GOOGLE_API_KEY in backend/.env.local

docker compose up --build
docker compose exec backend alembic upgrade head   # once, in a second terminal

open http://localhost:5173
```

The sidebar starts on **Sample bakery**. Switch to **Your team** to capture your own workflows, which needs Postgres and an OpenAI key.

Without Docker you need Python 3.11 or later, Node 20 or later and PostgreSQL 15 or later:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env.local
alembic upgrade head
uvicorn app.main:app --reload            # http://localhost:8000

cd ../frontend
npm ci
npm run dev                              # http://localhost:5173
```

## The hosted sample

`npm run build:demo` in `frontend/` builds the static sample served at `/modus/`. It reads the sample bakery from `frontend/public/demo/`, which `python scripts/export_static_demo.py` in `backend/` regenerates from the same sample endpoints the local app uses. `.github/workflows/pages.yml` builds and deploys it to GitHub Pages on every push to `main`.

## How it is built

The backend is FastAPI, Pydantic v2, async SQLAlchemy, Alembic and Postgres; the frontend is React, TypeScript and Vite. One structured workflow graph per workflow is the source of truth, and the diagram, SOP, adoption map, roles and overview all read from it. Model calls live only in `backend/app/skills/`, each with a `SKILL.md`. Code decides structure and does all the arithmetic (which steps are assessed, evidence checks, rankings, the rollout plan, each person's task lists and hours); models write prose and make judgement calls. The rules for changing the codebase are in [AGENTS.md](AGENTS.md).

## Tests and the eval

```bash
cd backend && python -m pytest tests/    # offline, no keys
cd frontend && npm ci && npm run build   # type check and build
```

GitHub Actions runs both on every push and pull request. `backend/tests/eval/` scores the extractor against golden fixtures. The fixtures in this repository are synthetic, so they are a smoke test, not evidence of extraction quality, and the adoption, role and workshop skills have no quality eval yet. More in [docs/HANDOFF_extraction_eval.md](docs/HANDOFF_extraction_eval.md).

## Licence

Proprietary. All rights reserved. See [LICENSE](LICENSE).
