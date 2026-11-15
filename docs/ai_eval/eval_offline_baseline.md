# Agent pipeline evaluation (offline_baseline)

Backends configured: none (offline rules). Quality is rated by a person; blank = not yet rated.

| Test | Mode | Latency (s) | Risks | Fallback steps | Top 3 risks | Quality (1-10) |
|---|---|---|---|---|---|---|
| T1 | offline | 0.05 | 7 | 0 | R1 Licenses or permits are delayed (25); R2 Costs exceed the available budget (20); R3 Schedule slips past the target date (15) | _to rate_ |
| T2 | offline | 0.04 | 8 | 0 | R1 Required permit or venue approval arrives late (25); R2 Costs exceed the available budget (20); R3 A key person becomes unavailable (20) | _to rate_ |
| T3 | offline | 0.05 | 8 | 0 | R1 Costs exceed the available budget (20); R2 Scope creep delays the release (16); R3 Schedule slips past the target date (15) | _to rate_ |
| T4 | offline | 0.04 | 6 | 0 | R1 A key person becomes unavailable (20); R2 Costs exceed the available budget (16); R3 Key assumptions in the plan turn out to be wrong (12) | _to rate_ |
| T5 | offline | 0.04 | 7 | 0 | R1 Licenses or permits are delayed (20); R2 A key person becomes unavailable (20); R3 Costs exceed the available budget (16) | _to rate_ |
