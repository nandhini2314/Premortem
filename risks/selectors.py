"""Shared read helpers so every app asks the same question the same way."""
from django.utils import timezone

from mitigations.models import EarlySignal, Mitigation

from .models import Risk
from .scoring import health_for, plan_scores


def current_risks(plan):
    """Risks belonging to the plan's latest completed run."""
    run = plan.latest_run
    if not run:
        return Risk.objects.none()
    return Risk.objects.filter(plan=plan, run=run).prefetch_related("mitigations", "signals")


def plan_summary(plan) -> dict:
    risks = list(current_risks(plan))
    scores = plan_scores(risks)
    today = timezone.localdate()
    open_tasks = [m for r in risks for m in r.mitigations.all() if m.status != "done"]
    return {
        **scores,
        "high": sum(1 for r in risks if r.severity == "HIGH"),
        "med": sum(1 for r in risks if r.severity == "MED"),
        "low": sum(1 for r in risks if r.severity == "LOW"),
        "due": sum(1 for m in open_tasks if m.due_date and (m.due_date - today).days <= 7),
        "open_tasks": len(open_tasks),
        "health": health_for(scores["total"], scores["residual"], scores["count"]),
        "run": plan.latest_run,
        "triggered": EarlySignal.objects.filter(risk__in=risks, triggered=True).count() if risks else 0,
    }


def sync_run_snapshot(plan):
    """Keep the latest run's stored totals in step with user edits and progress."""
    run = plan.latest_run
    if not run:
        return
    scores = plan_scores(current_risks(plan))
    run.total_score, run.residual_score, run.risk_count = scores["total"], scores["residual"], scores["count"]
    run.save(update_fields=["total_score", "residual_score", "risk_count"])


def upcoming_mitigations(user, days=14, limit=8):
    today = timezone.localdate()
    qs = (
        Mitigation.objects.filter(risk__plan__owner=user, risk__plan__status="analyzed", status__in=["todo", "in_progress"])
        .select_related("risk", "risk__plan")
    )
    qs = [m for m in qs if m.risk.plan.latest_run and m.risk.run_id == m.risk.plan.latest_run.id]
    qs.sort(key=lambda m: (m.due_date is None, m.due_date))
    return qs[:limit], sum(1 for m in qs if m.due_date and (m.due_date - today).days <= 7)
