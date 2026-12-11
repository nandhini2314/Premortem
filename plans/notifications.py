"""The bell in the top bar: triggered early-warning signals and overdue mitigations across the user's plans."""
from django.utils import timezone

from mitigations.models import EarlySignal, Mitigation
from teams.models import TeamMember


def alerts(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated or request.path.startswith(("/static/", "/admin/")):
        return {}
    items = []
    # Invitations: plans where the owner added this user to team mode and they have not submitted their risks yet.
    invites = (TeamMember.objects.filter(user=user, submitted=False)
               .exclude(plan__owner=user).exclude(plan__status="archived").exclude(plan__team_session__phase="revealed")
               .select_related("plan", "plan__owner").order_by("-added_at")[:5])
    for m in invites:
        owner = m.plan.owner
        items.append({"kind": "invite", "text": m.plan.name, "plan": m.plan, "owner": owner.get_full_name() or owner.username})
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
