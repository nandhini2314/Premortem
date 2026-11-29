"""The bell in the top bar: triggered early-warning signals and overdue mitigations across the user's plans."""
from django.utils import timezone

from mitigations.models import EarlySignal, Mitigation


def alerts(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or request.path.startswith(("/static/", "/admin/")):
        return {}
    items = []
    signals = (EarlySignal.objects.filter(triggered=True, risk__plan__owner=user, risk__plan__status="analyzed")
               .select_related("risk", "risk__plan")[:20])
    for s in signals:
        if s.risk.run_id == (s.risk.plan.latest_run.id if s.risk.plan.latest_run else None):
            items.append({"kind": "signal", "text": s.description, "plan": s.risk.plan, "code": s.risk.code})
    today = timezone.localdate()
    overdue = (Mitigation.objects.filter(risk__plan__owner=user, risk__plan__status="analyzed", due_date__lt=today)
               .exclude(status="done").select_related("risk", "risk__plan")[:20])
    for m in overdue:
        if m.risk.run_id == (m.risk.plan.latest_run.id if m.risk.plan.latest_run else None):
            items.append({"kind": "overdue", "text": m.title, "plan": m.risk.plan, "code": m.risk.code, "due": m.due_date})
    recent = list(user.plans.exclude(status="archived")[:5])
    return {"alert_items": items[:8], "alert_count": len(items), "recent_plans": recent}
