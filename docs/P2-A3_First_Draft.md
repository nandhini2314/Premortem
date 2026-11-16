# P2-A3 First Draft - PreMortem (Team 9)

Nandhini Ramesh (ramesh21) - Shithil Shetty (shetty7)

## 1. Updated product scope
**Startup:** PreMortem. **Problem:** people launching events, small businesses or software projects rarely have
a risk professional to challenge their plan, and risk registers are blank templates filled in late, if ever.
**Target users:** student organisers, freelancers / small-business owners, small software teams.
**Three core features:** (1) multi-agent failure story + ranked risk register with editable likelihood x impact
scores and heatmap; (2) mitigation tracker with owners, due dates, early-warning signals and residual-risk score;
(3) transparent agent transcript including the Skeptic's critique of mitigations, plus plan health over re-runs.
**Changes from P2-A2:** idea and wireframes unchanged except: intake wizard is 4 steps (Goal, Timeline & budget,
Interviewer questions, Review) instead of 5; visual design is a higher-fidelity pass; *Team mode* and
*PDF report export* are deferred to the final milestone; agent runs are synchronous in this draft
(background tasks planned).

## 2. Django foundation (in repo)
4 apps (`plans`, `agents`, `risks`, `mitigations`), 7 models with FK relationships
(Plan -> IntakeAnswer, AgentRun -> AgentMessage, Plan/AgentRun -> Risk -> Mitigation/EarlySignal), migrations, login-protected
views with owner-only access, templates with inheritance, validated forms, JSON APIs, CRUD on risks and tasks,
and the end-to-end workflow: *Intake form -> view -> agent pipeline -> database -> story / register / heatmap / board*.
61 automated tests pass (`python manage.py test`).

## 3. Initial AI implementation
**Feature:** multi-agent pre-mortem (Skeptic, Specialist, Quantifier, Mitigation Planner, Orchestrator).
**Technique:** role-specific system prompts to a hosted OpenAI-compatible LLM (or an optional on-device Hugging Face model) returning JSON; the `agents/ai` package validates it and maps it to DB rows; deterministic offline fallback per step.
**Input:** plan profile (template, goal, date, budget, team size, constraints, follow-up answers).
**Output:** failure story, scored risks with reasoning and links, mitigations, early-warning signals, critique + revision.
**Django integration:** `agents/services/pipeline.py` called from `run_agents` view; results stored as `Risk`,
`Mitigation`, `EarlySignal`, `AgentMessage` rows. **Prototype evidence:** working end-to-end in offline mode; LLM path
implemented, unit-tested with stand-in models, and exercised with the real `openai` client against a stand-in HTTP server; a live run with Gemini has completed with every step produced by the model (run label: llm); rated testing and prompt tuning are the next steps. An offline baseline evaluation of 5 fixed plans is in `docs/ai_eval/`. See `README_AI.md`.

## 4. Roadmap to December 8
| Task | Current Status | Responsible Member | Expected Completion |
|---|---|---|---|
| Django Core Features | Intake, dashboard, story, register, heatmap, board, transcript, health done. Team mode and report export remaining | Nandhini (plans, risks) / Shithil (agents, mitigations) | Nov 30 |
| Database and APIs | Models, migrations, 2 JSON endpoints done. Add run-comparison endpoint and CSV export | Nandhini | Nov 27 |
| AI Integration | Pipeline + validation + fallback done; Gemini runs live (label: llm). Tune prompts, measure quality, background execution | Shithil | Nov 30 |
| Evaluation and Testing | Unit/integration tests done. Need 5+ realistic evaluation runs, failure analysis, one measured improvement | Both | Dec 4 |
| Deployment | Not started (target: Render/PythonAnywhere, env vars, Postgres or SQLite) | Shithil | Dec 3 |
| Documentation | README and README_AI drafted. Need cost comparison, scalability, security notes, demo video | Both | Dec 6 |

*(Owners follow our Team Contribution Contract; adjust if your split changed.)*
