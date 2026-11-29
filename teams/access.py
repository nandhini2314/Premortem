"""Who may see a plan's team page: its owner and the collaborators the owner added."""
from django.http import Http404
from django.shortcuts import get_object_or_404

from plans.models import Plan

from .models import TeamMember, TeamSession


def get_team_plan(request, plan_id):
    """Returns (plan, is_owner). 404 for anyone who is neither owner nor collaborator (ids are not leaked)."""
    plan = get_object_or_404(Plan, pk=plan_id)
    if plan.owner_id == request.user.pk:
        return plan, True
    if TeamMember.objects.filter(plan=plan, user=request.user).exists():
        return plan, False
    raise Http404


def get_session(plan) -> TeamSession:
    session, _ = TeamSession.objects.get_or_create(plan=plan)
    return session


def participants(plan):
    """Owner first, then collaborators, as a list of dicts: user, is_owner, submitted."""
    owner_row, _ = TeamMember.objects.get_or_create(plan=plan, user=plan.owner)
    rows = [{"user": plan.owner, "is_owner": True, "member": owner_row}]
    for m in plan.team_members.select_related("user").exclude(user=plan.owner):
        rows.append({"user": m.user, "is_owner": False, "member": m})
    for row in rows:
        row["submitted"] = bool(row["member"] and row["member"].submitted)
        row["count"] = plan.private_risks.filter(author=row["user"]).count()
    return rows
