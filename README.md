<div align="center">

<img src="premortem/ui-ux/static/img/logo.png" alt="PreMortem" width="320">

### Imagine it failed. Then prevent it.

**A team of AI agents that finds out why your plan will fail, before it starts.**

[![Live demo](https://img.shields.io/badge/Live%20demo-premortem--edhi.onrender.com-0b6bcb?style=for-the-badge&logo=render&logoColor=white)](https://premortem-edhi.onrender.com/)

![Python](https://img.shields.io/badge/Python-3.10+-3776ab?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092e20?logo=django&logoColor=white)
![Tests](https://img.shields.io/badge/tests-113%20passing-2ea44f)
![Mobile](https://img.shields.io/badge/mobile-responsive-0e7490)
![Deploy](https://img.shields.io/badge/deploy-Render-46e3b7?logo=render&logoColor=black)

[**Try it live**](https://premortem-edhi.onrender.com/) · [Demo video](docs/demo/PreMortem_Demo.mp4) · [How it works](#how-it-works) · [Run locally](#quick-start) · [Docs](#documentation)

</div>

---

## Try it in 10 seconds

No sign-up needed. Open the app and tap **Try the demo plan**.

<table>
<tr>
<td align="center" width="200">
<img src="docs/screenshots/qr-live-app.png" alt="QR code for the live app" width="160"><br>
<sub><b>Scan to open on your phone</b></sub>
</td>
<td>

**https://premortem-edhi.onrender.com/**

The app is fully responsive, so it works on a phone as well as a laptop.
The first load can take about 30 seconds if the free server has gone to sleep.

</td>
</tr>
</table>

<p align="center"><img src="docs/screenshots/mobile-strip.png" alt="PreMortem on a phone: landing page, plan overview, risk register and heatmap" width="900"></p>

## Why PreMortem?

Plans fail for predictable reasons: hidden dependencies, optimistic schedules, thin budgets and no fallback. A **pre-mortem** flips the
question. Instead of asking *"what could go wrong?"*, you imagine the plan has **already failed** and explain why. Researchers call this
*prospective hindsight*, and it helps people name more reasons for failure<sup>[1,2]</sup>.

Pre-mortems normally need a facilitated workshop. PreMortem gives you one on demand, with a team of cooperating AI agents instead of a facilitator.

| You bring | PreMortem returns |
|---|---|
| A plan: an event, a small business, a software project, anything | A **failure story** written from six months in the future |
| A few answers to the Interviewer's questions | A **ranked risk register** scored by likelihood × impact |
| Optionally, your team | A **5×5 heatmap** and **mitigation tasks** with owners, dates and early-warning signals |

## How it works

```
 Your plan ──► Interviewer ──► Skeptic ─┐
                               Specialist ┼─► Merge & de-duplicate ──► Quantifier ──► Mitigation Planner ──► Skeptic critique ──► Revision
                                         ┘                                (scores)       (actions, signals)     (devil's advocate)
```

| Agent | Role |
|---|---|
| **Interviewer** | Asks about goals, timeline, budget, team and dependencies |
| **Skeptic** | Writes the "it is six months later and the plan has failed" story, then attacks the proposed fixes |
| **Domain Specialist** | Adds risks specific to the plan type (permits, scope creep, vendors) |
| **Quantifier** | Scores each risk on likelihood and impact (1 to 5) and flags compounding risks |
| **Mitigation Planner** | Proposes prevention steps, warning signals and fallbacks |
| **Orchestrator** | Runs the pipeline, merges duplicates and records every step |

Every score carries the agent's reasoning, you can edit any number, and the whole conversation is logged in a transcript.
AI-generated risks are suggestions: you keep control.

## Features

**Core workflow**
- **Guided intake** with four templates (event, small business, software project, custom), live question preview and autosave
- **Multi-agent pipeline** that runs in the background with a live, step-by-step progress page
- **Failure story** whose `[R#]` tags link to the risk register
- **Risk register** with instant search and filters, sortable columns, click-to-edit scores, "Why this score?" reasoning, CSV export and a JSON API
- **5×5 heatmap** before and after mitigations; click a cell to jump to the filtered register
- **Mitigation board** with drag-and-drop, live residual-risk bars and early-warning signals
- **Agent transcript** per run and per agent, and a **plan health** chart across re-runs with run comparison

**Collaboration and sharing**
- **Team mode**: everyone adds risks privately, then reveals them together to avoid groupthink; duplicates are merged for you
- **Printable report** (Save as PDF) and **Markdown** export
- **Notifications** for triggered warning signals and overdue actions

**Experience**
- **Responsive on phones**: swipe left or right to move between plan tabs, bottom-sheet dialogs, thumb-sized controls and a card layout for the risk register
- Light and dark themes, keyboard shortcuts (`g d`, `n`, `/`, `?`), toasts and confirm dialogs
- Accessible: severity shown by text, shape and colour; skip link; visible focus rings
- **AI is optional**: hosted model, on-device model, or built-in offline rules. Every run states which one produced it

## Screenshots

| | |
|---|---|
| ![Dashboard](docs/screenshots/03-dashboard.png) | ![Failure story](docs/screenshots/04-failure-story.png) |
| **Dashboard**: plan health at a glance | **Failure story**: causes link to the register |
| ![Risk register](docs/screenshots/05-risk-register.png) | ![Heatmap](docs/screenshots/06-heatmap.png) |
| **Risk register**: live filters and editable scores | **Heatmap**: where the danger concentrates |
| ![Mitigation board](docs/screenshots/07-mitigation-board.png) | ![Plan health](docs/screenshots/09-plan-health.png) |
| **Mitigation board**: drag tasks, watch residual risk fall | **Plan health**: trend across re-runs |

## Tech stack

| Layer | Choice |
|---|---|
| Backend | Python, Django 5.2 (four apps: `plans`, `agents`, `risks`, `mitigations`, plus `teams` and `reports`) |
| AI | OpenAI-compatible hosted API, optional on-device Hugging Face model, deterministic offline fallback |
| Auth | Django auth, optional Google sign-in via django-allauth |
| Data | SQLite locally, PostgreSQL in production |
| Frontend | Server-rendered templates, a hand-built CSS design system and a small amount of vanilla JavaScript |
| Hosting | Render, with gunicorn and WhiteNoise (Docker and PythonAnywhere also documented) |

## Quick start

```bash
git clone https://github.com/nandhini2314/Premortem.git && cd Premortem
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # only SECRET_KEY matters locally
python manage.py migrate
python manage.py seed_demo                             # optional: demo user and sample plan
python manage.py runserver
```

Open http://127.0.0.1:8000/ and click **Try the demo plan**.

**Test it on your phone:** run `python manage.py runserver 0.0.0.0:8000`, add your computer's local IP to `ALLOWED_HOSTS`, and open `http://<your-ip>:8000` on the same Wi-Fi.

### Turn on real AI (optional)

With nothing configured, the agents run on deterministic offline rules: free, no network. For real model output, set this in `.env`:

```bash
AI_API_KEY=...          # any provider with an OpenAI-compatible endpoint
AI_API_MODEL=...        # model name from the provider's docs
AI_API_BASE_URL=...     # empty = OpenAI
```

Or run an open model on your own machine: `pip install -r requirements-local.txt`, then set `AI_LOCAL_ENABLED=True`.
Check it with `python manage.py check_ai`. Details, limits and guardrails: [README_AI.md](README_AI.md).

### Run the tests

```bash
python manage.py test        # 113 tests; they never call a real model
```

## Deployment

The live app runs on Render using [`render.yaml`](render.yaml). With `DJANGO_SETTINGS_MODULE=premortem.settings.production`:

```bash
pip install -r requirements.txt
python manage.py collectstatic --noinput && python manage.py migrate --noinput
gunicorn premortem.wsgi --workers 2 --threads 4 --timeout 120
```

Production needs `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` and `HTTPS_ONLY=True`. Agent runs use a background thread, so keep `--threads`
on gunicorn. Full guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

<details>
<summary><b>Configuration reference</b></summary>

Secrets live in `.env` (git-ignored) and are read through `premortem/secrets_environment.py`.

| Variable | Default | Purpose |
|---|---|---|
| `SECRET_KEY` | dev only: throwaway | Required in production |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | empty | Optional Google sign-in |
| `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `HTTPS_ONLY`, `DATABASE_URL` | see `production.py` | Production only |
| `AI_BACKENDS` | `remote,local` | Order in which model backends are tried |
| `AI_API_KEY`, `AI_API_MODEL`, `AI_API_BASE_URL`, `AI_API_TIMEOUT_SECONDS` | empty / 30 | Hosted model (empty key = off) |
| `AI_LOCAL_ENABLED`, `AI_LOCAL_MODEL`, `AI_LOCAL_TIMEOUT_SECONDS` | False / SmolLM2-1.7B-Instruct / 120 | On-device model |
| `AI_RUNS_PER_HOUR`, `AI_MAX_NEW_TOKENS` | 6 / 1200 | Per-member run limit, output cap |
| `AGENT_RUNS_IN_BACKGROUND`, `STALE_RUN_MINUTES` | True / 10 | Background runs; a run stuck longer is marked failed |
| `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | console backend | Password reset and team reminder e-mails |

</details>

<details>
<summary><b>Authentication and Google sign-in</b></summary>

Django username and password (`/accounts/login/`, `/accounts/signup/`). Every plan belongs to one owner and every view looks plans up with
`get_owned_plan`, which returns 404 for anyone else. Logout accepts POST only. The demo account has an unusable password.

To enable **Continue with Google**, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, create a Web OAuth client in Google Cloud Console and register
`http://127.0.0.1:8000/accounts/google/login/callback/` and `https://<your-host>/accounts/google/login/callback/`. Without the keys the button is hidden.

</details>

<details>
<summary><b>Pages, JSON API and exports</b></summary>

| URL | What it does |
|---|---|
| `/` , `/dashboard/` | Landing page; dashboard with plan cards and upcoming mitigations |
| `/plans/new/` , `/plans/<id>/intake/?step=1..4` | Template picker; four-step intake with autosave |
| `/plans/<id>/` | Overview: stats, top risks, re-run, archive, delete |
| `/plans/<id>/story/` | Failure story and causes |
| `/plans/<id>/risks/` | Register with filters, editing, add and remove |
| `/plans/<id>/risks/heatmap/` | 5×5 grid (`?view=after` for post-mitigation) |
| `/plans/<id>/mitigations/` | Board, signals, add task |
| `/plans/<id>/transcript/` , `/health/` | Agent messages and JSON download; health chart and run comparison |
| `/plans/<id>/team/` | Team mode: private risks, reveal, merge |
| `/plans/<id>/report/` | Printable report (`report.md` for Markdown) |

The JSON endpoints require a signed-in session and return `401` JSON otherwise. Other members' plans return `404`.

| Endpoint | Returns |
|---|---|
| `/plans/<id>/risks/api/risks.json?q=&category=&severity=&sort=` | The register as JSON |
| `/plans/<id>/risks/api/heatmap.json?view=before\|after` | Risk codes per heatmap cell |
| `/plans/<id>/risks/export.csv` | The register as a formula-safe CSV |
| `/plans/<id>/runs/<n>/status.json` | Progress of a run |

</details>

## Project structure

```
premortem/        Django project: settings (base, development, production), URLs, design system (ui-ux/static/css, js)
plans/            Plans and intake: dashboard, wizard, accounts, settings, help, demo seed
agents/           Agent runs and transcripts; ai/ holds the pipeline, prompts, guardrails and offline agents
risks/            Risk register, scoring rules, heatmap, JSON API, CSV export
mitigations/      Mitigation board, early-warning signals, residual risk
teams/            Team mode: private risks, reveal, merge
reports/          Printable report and Markdown export
templates/        Base layout, one folder per app, 404 and 500 pages
docs/             First draft, AI evaluation, screenshots, wireframes, branching strategy, deployment guide
```

## Documentation

- [README_AI.md](README_AI.md): AI workflow, models, guardrails and evaluation
- [DESIGN_NOTES.md](DESIGN_NOTES.md): data-model decisions and ER diagram
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md): Render, Docker and PythonAnywhere
- [docs/WHATS_NEW.md](docs/WHATS_NEW.md): what was added since the first draft

## Limits

PreMortem is decision support, not a guarantee. AI-generated risks are suggestions that you can edit or reject.

## Team

Built by **Team 9 (PreMortem)** at the University of Illinois Urbana-Champaign.

- **Nandhini Ramesh** · [ramesh21@illinois.edu](mailto:ramesh21@illinois.edu)
- **Shithil Shetty** · [shetty7@illinois.edu](mailto:shetty7@illinois.edu)

## References

1. G. Klein. 2007. Performing a Project Premortem. *Harvard Business Review* 85(9), 18–19.
2. D. J. Mitchell, J. E. Russo, N. Pennington. 1989. Back to the Future: Temporal Perspective in the Explanation of Events. *J. Behavioral Decision Making* 2(1), 25–38.
3. D. Lovallo, D. Kahneman. 2003. Delusions of Success. *Harvard Business Review* 81(7), 56–63.
4. Y. Du et al. 2024. Improving Factuality and Reasoning in Language Models through Multiagent Debate. *ICML 2024*.
