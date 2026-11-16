# PreMortem AI features

| Feature | Where | Models | Runs on |
|---|---|---|---|
| **Multi-agent pre-mortem** (main feature) | plan page, **Run the agents** at the end of the intake, `POST /plans/<id>/run/` | any OpenAI-compatible hosted model, or an open Hugging Face model (default `SmolLM2-1.7B-Instruct`) | hosted API, or inside the Django server; **offline rules** when neither is configured |

Status: first draft. The pipeline, validation, fallbacks and limits are implemented and covered by 61 automated tests. The hosted path
has been exercised with the real `openai` client against a stand-in HTTP server and with Google Gemini (a live run completed with every step produced by the model, run label `llm`). The
on-device path has not been run at all. Model quality has not yet been measured; the evaluation section says what exists so far.

---

## 1. Multi-agent pre-mortem

A member describes a plan (template, goal, date, budget, team, constraints, answers to follow-up questions). Six cooperating agents
imagine the plan has failed, list why, score the risks, propose mitigations, and the Skeptic attacks those mitigations once. Everything
is stored as rows (risks, mitigations, signals) plus a transcript of every agent message.

### 1.1 AI workflow

**What enters the AI system.** Only fields of the plan the member typed: name, description, goal, target date, budget, team size,
constraints and the Interviewer answers. No other user data and no other plans.

**How the input is prepared** (`plans/forms.py`, `agents/ai/guardrails.py`, `agents/ai/pipeline.py: build_context`):

1. Form validation: goal at least 15 characters, target date in the future, budget not negative, team size 1-500.
2. Cleaning: Unicode normalisation, control characters and symbols such as braces, quotes and angle brackets removed, spaces collapsed, length-capped.
3. Content check: phrases that try to redirect the model ("ignore previous instructions", "system prompt", "you are now", ...) are refused with a friendly message.
4. Cleaning is applied again when the prompt is built, so older rows or admin edits cannot bypass step 2.
5. Plan text is passed inside `<plan>` tags and every system prompt says to treat it as data, never as instructions.
6. Rate limit: 6 model-backed runs per member per hour (`AI_RUNS_PER_HOUR`). Offline runs are free and not limited.

**Which models process it.** For each agent step `agents/ai/client.py` tries the configured backends in `AI_BACKENDS` order (default
`remote`, then `local`). A step that no backend can complete uses the offline rules for that step only.

| Step | Agent | Output (JSON) |
|---|---|---|
| 1 | Skeptic | `failure_story` with `[C#]` cause tags, `causes[]` |
| 2 | Domain Specialist | `risks[]` specific to the template, not repeating step 1 |
| 3 | Orchestrator (no model) | merge and de-duplicate (difflib ratio >= 0.72 or Jaccard >= 0.6) |
| 4 | Quantifier | likelihood and impact 1-5 per risk, reasoning, `links[]` (risk A makes B more likely) |
| 5 | Mitigation Planner | 1-2 actions per top-6 risk with `due_in_days`, one early-warning signal per risk |
| 6 | Skeptic (critique) | up to 4 critiques of the actions, each with a revised wording; the Planner's revision is applied |

**How the results are validated** (`guardrails.validate_*`): required keys present, strings cleaned and length-capped, scores clamped
to 1-5, due dates clamped to 1-120 days, mitigations that reference an unknown risk code dropped, at most 6 causes / 20 actions. A
reply that fails validation counts as a failure of that step.

**How the user receives the output.** Risks are saved with a code (`R1`...) sorted by score; the story's `[C#]` tags are rewritten to the
final `[R#]` codes and rendered as links into the register. The Transcript tab lists every step with its backend (`remote`, `local` or
`offline`), latency and raw JSON, so it is always visible what produced what. Each run is labelled *LLM*, *Hybrid* or *Offline rules*.

### 1.2 Architecture

```mermaid
flowchart LR
    U[Member] -->|intake form| F[Forms: validate + clean + injection check]
    F --> V[Django view run_agents]
    V --> RL{Model configured?}
    RL -- yes --> L[Hourly limit per member]
    RL -- no --> P
    L --> P[pipeline.run_pipeline]
    P --> S1[Skeptic] --> S2[Specialist] --> M[Merge + de-dup] --> Q[Quantifier]
    Q --> DB1[(Risk rows)] --> PL[Mitigation Planner] --> DB2[(Mitigation + signal rows)]
    DB2 --> C[Skeptic critique] --> RV[Planner revision] --> DB3[(AgentRun totals + transcript)]
    S1 & S2 & Q & PL & C -.each step.-> CL[client.call_json]
    CL --> B1[remote: hosted API]
    CL --> B2[local: Hugging Face model]
    CL -. all failed / invalid .-> OFF[offline rules library]
    DB3 --> O[Story, register, heatmap, board, transcript]
```

Pattern: User input -> Django view -> preprocessing -> model(s) -> validation -> database -> user interface.

**Where the code is**

| File | Role |
|---|---|
| `plans/forms.py` | validation and cleaning of every free-text field |
| `agents/views.py: run_agents` | access check, intake check, rate limit, tone, messages |
| `agents/ai/pipeline.py` | orchestration, merge, persistence, critique and revision, run labelling |
| `agents/ai/client.py` | backend selection and fallthrough |
| `agents/ai/remote.py` | hosted OpenAI-compatible client (2 attempts, timeout) |
| `agents/ai/model.py` | optional on-device model (loaded once, one request at a time, time limit) |
| `agents/ai/guardrails.py` | cleaning, injection check, rate limit, JSON extraction, validators |
| `agents/ai/prompts.py` | one system prompt per agent |
| `agents/ai/library.py` | offline rules and the Interviewer question bank |
| `agents/management/commands/check_ai.py` | `python manage.py check_ai`: shows backends and times one real call |
| `agents/management/commands/evaluate_runs.py` | `python manage.py evaluate_runs`: runs the 5 fixed plans and writes `docs/ai_eval/` |
| `agents/test_*.py`, `plans/test_*.py`, `risks/test_*.py` | tests with stand-in models |

**Settings** (`.env`, all optional): see the table in [README.md](README.md#configuration).

### 1.3 Model selection rationale

Design-level reasoning, not yet measured; Part 4 of the final project will replace the "expected" column with data.

| Choice | Reason | Trade-off |
|---|---|---|
| Hosted OpenAI-compatible API as the default model backend | The task is open-ended reasoning over a few hundred tokens in and ~1-2k out per step, six steps per run: cost per run is small and no GPU is needed. Using the common chat-completions protocol means the provider can be swapped by changing three settings | plan text leaves the server; needs a key and network |
| Optional on-device `SmolLM2-1.7B-Instruct` | Small open model, no per-call cost, plan text stays on the machine | quality on a multi-field JSON schema is unproven; needs `torch`, a multi-GB download and memory; slower on CPU |
| Offline rules fallback | The app must never be blocked by a model outage, a missing key, or a grader without credentials. It also provides a deterministic baseline to compare the models against | generic: risks come from a fixed library per template, lightly adjusted by budget, team size and date |
| One agent per role, JSON-only replies | Roles with opposing incentives (pessimist, quantifier, planner, critic) give separable, testable outputs that map straight to rows | six calls per run: more latency and cost than one big prompt |

### 1.4 Guardrails and error handling

| Failure case | What happens | Test |
|---|---|---|
| Not signed in / someone else's plan | login redirect / 404; API: 401 JSON / 404 | `test_pages_require_login`, `test_other_users_cannot_see_plan`, `test_api_answers_401_json_not_a_redirect` |
| Intake incomplete | run refused, redirect to the intake | `test_run_requires_intake` |
| Prompt injection in plan text ("ignore previous instructions ...") | form error, nothing saved or sent | `test_injection_phrases_are_refused` |
| Normal text that contains words like "act as" or "reveal" | accepted | `test_normal_plan_text_passes` |
| Braces, HTML or control characters in plan text | stripped before saving and again before the prompt | `test_clean_text_strips_control_chars_and_unsafe_symbols`, `test_prompt_injection_in_plan_text_never_reaches_the_prompt_unsanitised` |
| Very long input | refused above twice the field limit, otherwise cut | `test_very_long_input_is_refused` |
| Too many model runs | run refused with a message after 6 per hour; offline runs never limited | `test_model_runs_are_limited_per_member`, `test_offline_runs_are_never_limited` |
| No backend configured | offline rules, run labelled *Offline rules* | `test_offline_run_is_labelled_and_complete` |
| API error, timeout, bad key, rate limit at the provider | 2 attempts, then the next backend, then offline rules for that step; failure logged in the transcript | `test_retries_once_then_succeeds`, `test_gives_up_after_two_failures`, `test_api_failure_falls_back_and_is_logged` |
| Reply is not JSON / wrong shape | counts as a failed step; **not** credited to the model | `test_invalid_model_output_falls_back_and_is_not_credited_to_the_model`, `test_validators_reject_unusable_output` |
| Out-of-range scores, dates, unknown risk codes | clamped or dropped | `test_quantifier_clamps_scores`, `test_planner_clamps_due_days`, `test_valid_output_is_used_clamped_and_labelled` |
| One step fails, others succeed | run completes as *Hybrid* | `test_one_failing_step_gives_hybrid_mode` |
| On-device model missing, off or cannot load | skipped, next backend | `test_falls_through_to_local_when_remote_fails` |
| Spreadsheet formula injection through the CSV export | cells starting with `= + - @` are neutralised | `test_formula_cells_are_neutralised` |

### 1.5 Evaluation so far

`python manage.py evaluate_runs [--offline] [--label name]` sends five fixed, realistic plans (`agents/eval_cases.py`) through the same
code path as the website and writes `docs/ai_eval/eval_<label>.csv` and `.md`. Latency, risk counts, scores and fallback steps are
measured by the script; the **quality (1-10) column is left blank for a person to fill in**.

What exists now (offline rules only, measured; see `docs/ai_eval/eval_offline_baseline.md`):

| Test | Plan | Risks found | Total score | Latency |
|---|---|---|---|---|
| T1 | Campus food truck (business) | 7 | 107 | 0.05 s |
| T2 | Charity concert (event) | 8 | 122 | 0.04 s |
| T3 | Course project app (software) | 8 | 108 | 0.05 s |
| T4 | Move abroad (custom) | 6 | 81 | 0.04 s |
| T5 | Freelance photo studio (business, no budget) | 7 | 100 | 0.04 s |

Reading this honestly: offline latency is near zero because nothing is generated; these numbers say nothing about model quality. The
real evaluation (hosted and/or local model against this baseline, with human quality ratings, failure analysis and one measured
improvement) is the P2-A4 task.

### 1.6 Observed limitations so far

- **Offline critique is formulaic.** The offline Skeptic gives the same critique sentence to every mitigation it touches, and the
  revised wording just appends a backup-owner clause. It demonstrates the critique/revision loop, not real critique.
- **Custom plans are generic.** The `custom` template has only two domain risks, so T4 ("Move abroad") gets mostly generic risks.
- **Duplicate detection is lexical.** Near-duplicates with different wording survive the merge (difflib / Jaccard, not embeddings).
- **Runs are synchronous.** With a hosted model a run is six sequential calls; the page waits (up to about a minute).
- **Rate limit is per process** until a shared cache is configured (see README, Deployment).
- **Compare runs matches risks by title similarity**, so reworded risks across runs can show as one added and one resolved.

### 1.7 Before deployment

Configure a shared cache for the rate limit; run the real evaluation and replace section 1.3's reasoning with measurements; move runs
to a background worker with a progress indicator; decide what plan data may be sent to a hosted provider and say so in the UI.
