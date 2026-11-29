# PreMortem

**Imagine it failed. Then prevent it.** PreMortem is a Django web app in which a team of AI agents (Skeptic,
Domain Specialist, Quantifier, Mitigation Planner, Orchestrator) helps individuals, student organisations and small
businesses work out *why a plan might fail before it starts*. It writes a future-dated failure story, ranks the risks
by likelihood x impact, and turns the biggest risks into owned, dated mitigation tasks with early-warning signals.

Team 9: Nandhini Ramesh, Shithil Shetty. INFO 490 Project 2. This is the **complete build**: every screen in the wireframes is implemented.
See [docs/WHATS_NEW.md](docs/WHATS_NEW.md) for what was added since the first draft ([P2-A3](docs/P2-A3_First_Draft.md)).

## Features

**Core pre-mortem workflow**
- Accounts: sign-up (name and e-mail optional), login with *Remember me*, password reset by e-mail, optional **Continue with Google**,
  one-click **demo plan** (no sign-up), account settings (profile, password, delete account)
- Template picker (event, small business, software project, custom) with a live preview of the Interviewer's questions, and a 4-step
  **intake wizard** with validation and **autosave**
- **Multi-agent pipeline**: Skeptic, Specialist, merge and de-duplicate, Quantifier, Planner, Skeptic critique, revision. Runs execute in the
  **background** with a live, step-by-step progress page
- **Failure Story** whose `[R#]` cause tags link to the register
- **Risk register**: live search and filters (no page reload), sortable columns, **click-to-edit L and I** with instant re-scoring,
  status menu, "Why this score?" reasoning, add / remove risks, **CSV export** and a JSON API
- **5x5 heatmap** (before / after mitigations), click a cell to inspect it and jump to the filtered register
- **Mitigation board** with **drag-and-drop**, residual-risk bars that update live, early-warning signals
- **Agent transcript** per run and per agent, raw JSON, JSON download; **plan health** chart across re-runs with **compare two runs**

**Added in the final build**
- **Team mode**: invite collaborators, everyone adds private risks, locked reveal (owner override), duplicate merging you can confirm or
  split, then *Send to Quantifier*
- **Printable report** (Save as PDF from the browser) and **Markdown** download
- **Notifications bell** for triggered early-warning signals and overdue actions; dashboard alert banner
- **Professional design system**: app shell with sidebar, light and dark themes, health gauges, toasts, confirm dialogs,
  keyboard shortcuts (`g d`, `n`, `/`, `?`), responsive down to phones, accessible (text + shape + colour for severity, skip link, focus rings)
- Landing page, **Help & guide** (method, scoring, FAQ), branded 404/500 pages
- Deployment files (gunicorn, WhiteNoise, Dockerfile, Render blueprint)

Django admin for every model. AI is optional: hosted model, on-device model, or built-in offline rules. Every run says which one produced it.

## Screenshots

| | |
|---|---|
| ![Login](docs/screenshots/01-login.png) | ![Dashboard](docs/screenshots/03-dashboard.png) |
| ![Failure story](docs/screenshots/04-failure-story.png) | ![Risk register](docs/screenshots/05-risk-register.png) |
| ![Heatmap](docs/screenshots/06-heatmap.png) | ![Mitigation board](docs/screenshots/07-mitigation-board.png) |
| ![Transcript](docs/screenshots/08-agent-transcript.png) | ![Plan health](docs/screenshots/09-plan-health.png) |

## Project structure

```
premortem/                  Django project package
  settings/                 base.py (shared), development.py, production.py
  secrets_environment.py    loads .env through django-environ
  context.py                template values: site name, Google on/off
  urls.py  wsgi.py  asgi.py
  ui-ux/static/css/style.css   design system: tokens, light/dark themes, components, print styles
  ui-ux/static/js/app.js       progressive enhancement: live filters, inline edit, drag-and-drop, progress, autosave
plans/                      Plan, IntakeAnswer: dashboard, new plan, intake wizard (+autosave), accounts, settings, help, demo seed
  notifications.py          context processor for the alerts bell and recent plans
  templatetags/ui_tags.py   inline SVG icons, health ring, plan tab bar
  access.py                 owner-only plan lookup, 401-JSON decorator for APIs
  accounts.py  factories.py  seed.py  forms.py  views.py  admin.py
  management/commands/seed_demo.py
agents/                     AgentRun, AgentMessage: running agents, story, transcript, health
  ai/                       the AI package
    pipeline.py             orchestrator: six agent steps, merge, persist, critique
    client.py               tries each configured backend in order
    remote.py               hosted OpenAI-compatible API (openai package)
    model.py                optional on-device Hugging Face model
    guardrails.py           input cleaning, injection check, rate limit, output validators
    prompts.py              one system prompt per agent (JSON-only)
    library.py              offline rule-based agents and question bank
  runner.py                 starts runs in a background thread; reports stage-by-stage progress
  eval_cases.py             5 fixed evaluation plans
  management/commands/      check_ai, evaluate_runs
teams/                      TeamSession, TeamMember, PrivateRisk, TeamRiskGroup: team mode (private risks, reveal, merge)
reports/                    printable report and Markdown export
risks/                      Risk: register, scoring rules, heatmap, JSON API, CSV export
mitigations/                Mitigation, EarlySignal: board, signals, residual risk
templates/                  base.html, plan_base.html (tab bar), one folder per app, accounts/, 404/500
docs/                       P2-A3_First_Draft.md, ai_eval/, screenshots/, branching_strategy/
DESIGN_NOTES.md             data-model decisions and ER diagram
README_AI.md                AI workflow, models, guardrails, evaluation
```

## Views

| URL | Name | What it does |
|---|---|---|
| `/` | `home` | to the dashboard or login |
| `/accounts/login/`, `/accounts/signup/`, `/accounts/logout/` (POST), `/accounts/demo/` | `login` ... | accounts and demo |
| `/dashboard/` | `dashboard` | summary cards, plan cards, upcoming mitigations |
| `/plans/new/` | `plan_create` | template picker + name |
| `/plans/<id>/intake/?step=1..4` | `plan_intake` | goal, timeline and budget, Interviewer questions, review and run |
| `/plans/<id>/` | `plan_overview` | stats, top risks, re-run, archive, delete |
| `/plans/<id>/run/` (POST) | `run_agents` | run the pipeline (rate-limited when a model is used) |
| `/plans/<id>/story/` | `plan_story` | failure story and causes |
| `/plans/<id>/risks/` | `risk_list` | register with filters, edit, add, remove |
| `/plans/<id>/risks/heatmap/` | `plan_heatmap` | 5x5 grid, `?view=after` |
| `/plans/<id>/mitigations/` | `plan_mitigations` | board, signals, add task |
| `/plans/<id>/transcript/` | `plan_transcript` | agent messages, `?run=` `?agent=`, JSON download |
| `/plans/<id>/health/` | `plan_health` | chart over runs, compare two runs |
| `/plans/<id>/runs/<n>/progress/` | `run_progress` | live progress of a background run (polls `status.json`) |
| `/plans/<id>/team/` | `team_home` | team mode: private risks, reveal, merged duplicates |
| `/plans/<id>/report/` | `plan_report` | printable report; `report.md` for Markdown |
| `/help/`, `/account/` | `help`, `account` | guide and FAQ; profile, password, delete account |

## JSON API and exports

Signed-in only; a script without a session gets `401` JSON, not a login page. Other members' plans return `404`.

| URL | Returns |
|---|---|
| `/plans/<id>/risks/api/risks.json?q=&category=&severity=&sort=` | the register as JSON (same filters as the page) |
| `/plans/<id>/risks/api/heatmap.json?view=before\|after` | risk codes per heatmap cell, e.g. `{"L5I4": ["R2"]}` |
| `/plans/<id>/risks/export.csv` | the register as a CSV download (formula-safe cells) |
| `/plans/<id>/transcript/<run>/download/` | one run's agent messages as JSON |
| `/plans/<id>/runs/<n>/status.json` | progress of a run: status, stages, percent |
| `/plans/<id>/report/report.md` | the whole report as Markdown |

## Authentication

Django username/password (`/accounts/login/`, `/accounts/signup/`). Every plan belongs to one owner and every view looks plans up with
`get_owned_plan`, which returns 404 for anyone else; risks, tasks and signals are always looked up *through* the plan in the URL.
Logout accepts POST only. The demo account has an unusable password.

**Google sign-in (optional).** Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in `.env` and a *Continue with Google* button
appears (django-allauth). In Google Cloud Console create an OAuth client (Web application) and register the redirect URIs
`http://127.0.0.1:8000/accounts/google/login/callback/` and `https://<your-host>/accounts/google/login/callback/`. Without the keys
the button is hidden and nothing else changes.

## Running it

```bash
git clone https://github.com/nandhini2314/Premortem.git && cd Premortem
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # only SECRET_KEY matters locally; everything else is optional
python manage.py migrate
python manage.py seed_demo                             # optional: demo user + sample plan
python manage.py createsuperuser                       # optional: for /admin/
python manage.py runserver
```

Open http://127.0.0.1:8000/ and click **Try the demo plan**, or sign up. `manage.py` uses `premortem.settings.development`
(SQLite, debug on, throwaway secret key if `SECRET_KEY` is empty).

### AI features: first run

With nothing configured the agents run on the **offline rules**: deterministic, free, no network. For real model output set
either backend in `.env`:

```
AI_API_KEY=...            # hosted: any provider with an OpenAI-compatible endpoint
AI_API_MODEL=...          # model name from the provider's docs
AI_API_BASE_URL=...       # provider's base URL (empty = OpenAI)
```

or run an open model on your own machine (large download on first use):

```bash
pip install -r requirements-local.txt
# .env: AI_LOCAL_ENABLED=True
```

Then check it works: `python manage.py check_ai` prints which backends are configured and times one real call.
Details, limits and guardrails: [README_AI.md](README_AI.md).

### Admin logins

`/admin/` with the superuser you created. Agent runs, messages, risks and tasks are all browsable there.

### Re-seeding from scratch

```bash
rm db.sqlite3 && python manage.py migrate && python manage.py seed_demo
```

### Running the automated tests

```bash
python manage.py test        # 109 tests; they never call a real model, even if .env has an API key
```

## Deployment

Full guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) (Render, Docker, PythonAnywhere). In short, with `DJANGO_SETTINGS_MODULE=premortem.settings.production`:

```bash
pip install -r requirements.txt
python manage.py collectstatic --noinput && python manage.py migrate --noinput
gunicorn premortem.wsgi --workers 2 --threads 4 --timeout 120
```

Needs `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `HTTPS_ONLY=True` in the environment. Static files are served by WhiteNoise. Production
settings refuse to start without `SECRET_KEY`. Agent runs use a background thread, so run gunicorn with `--threads` (as above), not several
single-threaded sync workers behind a short timeout.

Note: the hourly AI limit uses Django's default per-process cache; with several worker processes the effective limit is per worker.
Switch `CACHES` to a database or Redis cache before relying on it.

## Configuration

Secrets live in `.env` (git-ignored) and are read through `premortem/secrets_environment.py`. Nothing secret belongs in `base.py`,
`development.py`, `production.py` or git history.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | dev only: throwaway | required in production |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | empty | optional Google sign-in |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `HTTPS_ONLY`, `DATABASE_URL` | see `production.py` | production only |
| `AI_BACKENDS` | `remote,local` | order in which model backends are tried |
| `AI_API_KEY`, `AI_API_MODEL`, `AI_API_BASE_URL`, `AI_API_TIMEOUT_SECONDS` | empty / 30 | hosted model (empty key = off) |
| `AI_LOCAL_ENABLED`, `AI_LOCAL_MODEL`, `AI_LOCAL_TIMEOUT_SECONDS` | False / SmolLM2-1.7B-Instruct / 120 | on-device model |
| `AI_RUNS_PER_HOUR`, `AI_MAX_NEW_TOKENS` | 6 / 1200 | per-member run limit, output cap |
| `AGENT_RUNS_IN_BACKGROUND`, `STALE_RUN_MINUTES` | True / 10 | background runs with live progress; a run stuck longer is marked failed |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | console backend | password reset and team reminder e-mails |
