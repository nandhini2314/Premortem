"""Starting agent runs: in a background thread (default) so the page can show live progress, or inline in tests."""
import threading
from datetime import timedelta

from django.conf import settings
from django.db import close_old_connections
from django.utils import timezone

from .ai.pipeline import run_pipeline, start_run
from .models import AgentRun

# What the progress page shows, in order. Each stage is "done" once its message appears in the run's transcript.
STAGES = [
    ("skeptic", "output", "Skeptic", "Imagines the failure and writes the story"),
    ("specialist", "output", "Domain Specialist", "Adds risks typical for this kind of plan"),
    ("orchestrator", "output", "Orchestrator", "Merges and removes duplicate risks"),
    ("quantifier", "output", "Quantifier", "Scores likelihood and impact, flags links"),
    ("planner", "output", "Mitigation Planner", "Proposes actions and early-warning signals"),
    ("skeptic", "critique", "Skeptic (devil's advocate)", "Attacks the proposed mitigations"),
    ("planner", "revision", "Mitigation Planner (revision)", "Fixes the weak mitigations"),
]


def active_run(plan):
    """A run of this plan that is still in progress (younger than STALE_RUN_MINUTES), if any."""
    cutoff = timezone.now() - timedelta(minutes=settings.STALE_RUN_MINUTES)
    return plan.runs.filter(status="running", started_at__gte=cutoff).order_by("-number").first()


def launch(plan, tone="realistic"):
    """Create a run and execute it. Returns the AgentRun (still "running" when executed in the background)."""
    run = start_run(plan, tone)
    if settings.AGENT_RUNS_IN_BACKGROUND:
        threading.Thread(target=_work, args=(plan.pk, run.pk, tone), daemon=True, name=f"run-{run.pk}").start()
    else:
        run_pipeline(plan, tone, run=run)
        run.refresh_from_db()
    return run


def _work(plan_id, run_id, tone):
    from plans.models import Plan

    close_old_connections()
    try:
        plan = Plan.objects.get(pk=plan_id)
        run = AgentRun.objects.get(pk=run_id)
        run_pipeline(plan, tone, run=run)
    finally:
        close_old_connections()


def progress(run):
    """Everything the progress page needs, as plain data (also returned as JSON)."""
    if run.status == "running" and run.started_at < timezone.now() - timedelta(minutes=settings.STALE_RUN_MINUTES):
        run.status, run.error, run.finished_at = "failed", "The run did not finish in time and was stopped.", timezone.now()
        run.save()
    msgs = list(run.messages.all())
    seen = {(m.agent, m.kind) for m in msgs if m.kind != "error"}
    complete = run.status == "complete"
    stages, current_set = [], False
    for agent, kind, label, blurb in STAGES:
        done = complete or (agent, kind) in seen
        # the revision stage only exists when there was something to critique; a finished run counts as done
        state = "done" if done else ("active" if not current_set and run.status == "running" else "waiting")
        if state == "active":
            current_set = True
        stages.append({"agent": agent, "label": label, "blurb": blurb, "state": state})
    n_done = sum(1 for s in stages if s["state"] == "done")
    return {
        "number": run.number, "status": run.status, "mode": run.mode, "error": run.error,
        "percent": 100 if complete else round(100 * n_done / len(stages)),
        "stages": stages, "fallbacks": sum(1 for m in msgs if m.kind == "error"),
        "risk_count": run.risk_count,
    }
