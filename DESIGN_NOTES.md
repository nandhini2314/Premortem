# PreMortem: Design Notes

Why the data model looks the way it does. Written during the first draft; it should be updated when the model changes.

## ER diagram

```mermaid
erDiagram
    USER ||--o{ PLAN : owns
    PLAN ||--o{ INTAKE_ANSWER : has
    PLAN ||--o{ AGENT_RUN : "analysed by"
    AGENT_RUN ||--o{ AGENT_MESSAGE : logs
    PLAN ||--o{ RISK : contains
    AGENT_RUN ||--o{ RISK : produced
    RISK ||--o{ MITIGATION : "reduced by"
    RISK ||--o{ EARLY_SIGNAL : "watched by"
    RISK |o--o| RISK : triggers
    PLAN ||--o| TEAM_SESSION : "team round"
    PLAN ||--o{ TEAM_MEMBER : "collaborators"
    USER ||--o{ TEAM_MEMBER : "joins"
    PLAN ||--o{ PRIVATE_RISK : "worries (hidden until reveal)"
    USER ||--o{ PRIVATE_RISK : writes
    PLAN ||--o{ TEAM_RISK_GROUP : "merged at reveal"
    TEAM_RISK_GROUP ||--o{ PRIVATE_RISK : clusters
```

## 1. The decision that shaped everything: risks belong to a *run*

A re-run produces a new set of risks. Two options: overwrite the plan's risks, or keep each run's risks. We keep them:
`Risk.run` is a foreign key to `AgentRun`, and "the plan's current risks" means "the risks of its latest completed run"
(`risks/selectors.py: current_risks`). This is what makes *Plan health over time* and *compare runs* possible without storing
snapshots separately, and it keeps every agent transcript consistent with the risks it created. The cost: mitigations hang off
risks, so a re-run starts with a fresh board and old tasks remain visible only in the older run's data. Carrying open tasks
forward across runs is deliberately deferred (see section 6).

Each run also stores `total_score`, `residual_score` and `risk_count`. These are a denormalised snapshot so the health chart does
not need to re-aggregate every run on each page view; `sync_run_snapshot` refreshes the latest run whenever a score or task changes.

## 2. `on_delete` choices

| Relation | Choice | Why |
|---|---|---|
| `Plan.owner` to User | CASCADE | plans are private working data; deleting the account deletes them |
| `IntakeAnswer.plan`, `AgentRun.plan`, `Risk.plan` | CASCADE | meaningless without the plan |
| `AgentMessage.run`, `Risk.run` | CASCADE | a run's messages and risks are its output |
| `Mitigation.risk`, `EarlySignal.risk` | CASCADE | a task for a deleted risk is noise |
| `Risk.triggers` (self) | SET_NULL | deleting the *target* risk must not delete the risk that pointed at it |

## 3. Uniqueness constraints

- `Risk (plan, run, code)`: codes `R1`, `R2`... are unique within a run, which is what the story tags `[R1]` rely on.
- `AgentRun (plan, number)`: run numbers count up per plan (`#1`, `#2`).
- `IntakeAnswer (plan, question)`: one answer per question, so saving step 3 twice updates instead of duplicating.

## 4. `Meta.ordering`

`Plan`: most recently updated first (dashboard). `AgentRun`: newest first. `AgentMessage`: by `order` (chronological pipeline).
`Risk`: highest likelihood, then impact. Views that need a different order (the register's sort box) sort explicitly rather than
relying on `Meta`.

## 5. Scoring is a rule, not a model output

`score = likelihood x impact` (1-25): LOW up to 8, MED up to 15, HIGH above. The Quantifier proposes the two numbers; the user can
overwrite them (`Risk.user_edited`). Residual risk is a fixed, documented reduction (`risks/scoring.py`): each finished mitigation
removes 25% of the risk's score, each in-progress one 10%, capped at 75% so no risk is ever shown as fully eliminated. Plan health
is `100 * (1 - residual / (risks * 25))`. These are modelling assumptions, not measurements, and are labelled as such in the UI.

## 6. What is deliberately *not* modelled yet

- **Team mode** (private risks revealed together): needs a membership model and a per-user draft state; planned for P2-A4.
- **Carrying tasks across runs**: would need a stable identity for "the same risk" across runs (today only fuzzy title matching is used for compare).
- **Background jobs**: runs are synchronous, so there is no `status = queued` flow and no progress model yet.
- **Per-member AI usage and cost accounting**: only an hourly request limit exists.
- **Free-text prompt versions**: prompts live in code (`agents/ai/prompts.py`); we do not store which prompt version produced a run.

## 7. Team mode (final build)

Team mode is its own app (`teams`) so the core plan models stay untouched.

- `TeamSession` (one per plan) holds the phase, `collect` or `revealed`. `TeamMember` (plan, user) records who has submitted; the plan
  owner always gets a row so "everyone has submitted" has one definition.
- `PrivateRisk` rows are never selected by any template before the reveal, and the team page only ever loads `author=request.user`
  rows until the session is revealed (this is covered by a test).
- At reveal time near-duplicates are clustered with the same `_similar` function the Orchestrator uses and stored as `TeamRiskGroup`.
  The owner can mark a group *not merged* (each entry stands alone) or *leave it out*; the pipeline reads exactly those decisions
  (`pipeline.team_concerns`), so the owner's choice is never silently overridden by the automatic de-duplication.
- Access: `get_team_plan` allows the owner or a collaborator, and only for team views. A collaborator gets 404 on every other plan page.
- Sending to the Quantifier starts a normal new run. The team's concerns enter as extra candidates (`source_agent="team"`), are scored like
  every other risk, and a concern an agent had already found is folded into that agent risk ("Also raised by the team") rather than duplicated.

## 8. Background runs

`agents.runner.launch` creates the `AgentRun` row first (status `running`), then executes the pipeline in a daemon thread. The progress page
polls `status.json`, which derives each stage from the messages the pipeline has already logged, so no extra progress table is needed.
Only one run per plan can be in progress; a run older than `STALE_RUN_MINUTES` is reported as failed instead of spinning forever. Tests run
the pipeline inline (`AGENT_RUNS_IN_BACKGROUND=False` when the command is `test`) because a thread cannot see an uncommitted test transaction.
