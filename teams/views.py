from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from agents import runner
from agents.ai import guardrails
from agents.ai.client import available_backends
from agents.ai.pipeline import _similar
from django.conf import settings
from plans.access import get_owned_plan

from .access import get_session, get_team_plan, participants
from .models import PrivateRisk, TeamMember, TeamRiskGroup

User = get_user_model()
MAX_PRIVATE_RISKS = 12


def _owner_only(request, plan_id):
    return get_owned_plan(request, plan_id)


@login_required
def team_home(request, plan_id):
    plan, is_owner = get_team_plan(request, plan_id)
    session = get_session(plan)
    rows = participants(plan)
    me = next(r for r in rows if r["user"].pk == request.user.pk)
    mine = list(plan.private_risks.filter(author=request.user))
    all_submitted = all(r["submitted"] for r in rows)
    groups = []
    if session.revealed:
        for g in plan.team_groups.prefetch_related("entries__author"):
            authors = []
            for e in g.entries.all():
                if e.author not in authors:
                    authors.append(e.author)
            groups.append({"group": g, "entries": list(g.entries.all()), "count": g.entries.count(), "authors": authors})
    return render(request, "teams/team.html", {
        "plan": plan, "is_owner": is_owner, "session": session, "rows": rows, "me": me, "mine": mine,
        "all_submitted": all_submitted, "n_pending": sum(1 for r in rows if not r["submitted"]),
        "groups": groups, "can_add": len(mine) < MAX_PRIVATE_RISKS, "limit": MAX_PRIVATE_RISKS,
        "active_tab": "team", "has_run": bool(plan.latest_run),
        "n_included": sum(1 for g in groups if g["group"].include),
    })


def _my_member(request, plan):
    member, _ = TeamMember.objects.get_or_create(plan=plan, user=request.user)
    return member


@login_required
@require_POST
def add_risk(request, plan_id):
    plan, _ = get_team_plan(request, plan_id)
    session = get_session(plan)
    member = _my_member(request, plan)
    if session.revealed or member.submitted:
        messages.error(request, "Your risks are locked. Un-submit them first to make changes.")
        return redirect("team_home", plan_id=plan.pk)
    if plan.private_risks.filter(author=request.user).count() >= MAX_PRIVATE_RISKS:
        messages.error(request, f"You can add up to {MAX_PRIVATE_RISKS} risks per round.")
        return redirect("team_home", plan_id=plan.pk)
    try:
        text = guardrails.check_text(request.POST.get("text", ""), 200)
    except guardrails.InvalidRequest as exc:
        messages.error(request, str(exc))
        return redirect("team_home", plan_id=plan.pk)
    if len(text) < 5:
        messages.error(request, "Describe the risk in at least 5 characters.")
    else:
        PrivateRisk.objects.create(plan=plan, author=request.user, text=text)
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def remove_risk(request, plan_id, pk):
    plan, _ = get_team_plan(request, plan_id)
    risk = get_object_or_404(PrivateRisk, pk=pk, plan=plan, author=request.user)
    if not get_session(plan).revealed and not _my_member(request, plan).submitted:
        risk.delete()
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def submit(request, plan_id):
    plan, _ = get_team_plan(request, plan_id)
    member = _my_member(request, plan)
    if get_session(plan).revealed:
        return redirect("team_home", plan_id=plan.pk)
    if request.POST.get("undo"):
        member.submitted = False
        member.save(update_fields=["submitted"])
        messages.info(request, "Your risks are editable again.")
    elif not plan.private_risks.filter(author=request.user).exists():
        messages.error(request, "Add at least one risk before submitting.")
    else:
        member.mark_submitted()
        messages.success(request, "Submitted. Your risks stay private until the team reveals them.")
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def invite(request, plan_id):
    plan = _owner_only(request, plan_id)
    who = request.POST.get("who", "").strip()
    user = User.objects.filter(Q(username__iexact=who) | Q(email__iexact=who)).first() if who else None
    if not user:
        messages.error(request, "No account with that username or e-mail. Ask your teammate to sign up first, then invite them.")
    elif user.pk == plan.owner_id:
        messages.error(request, "You are already on the team.")
    elif get_session(plan).revealed:
        messages.error(request, "This round is already revealed. Start a new round to add people.")
    else:
        _, created = TeamMember.objects.get_or_create(plan=plan, user=user)
        messages.success(request, f"{user.get_full_name() or user.username} added to the team." if created else "Already on the team.")
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def remove_member(request, plan_id, pk):
    plan = _owner_only(request, plan_id)
    member = get_object_or_404(TeamMember, pk=pk, plan=plan)
    if member.user_id != plan.owner_id:
        plan.private_risks.filter(author=member.user).delete()
        member.delete()
        messages.success(request, "Teammate removed.")
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def remind(request, plan_id):
    plan = _owner_only(request, plan_id)
    sent = 0
    for m in plan.team_members.select_related("user").filter(submitted=False).exclude(user=plan.owner):
        m.reminded_at = timezone.now()
        m.save(update_fields=["reminded_at"])
        if m.user.email:
            link = request.build_absolute_uri(reverse("team_home", args=[plan.pk]))
            send_mail(f"Reminder: add your risks to “{plan.name}”",
                      f"Hi {m.user.first_name or m.user.username},\n\n{plan.owner.first_name or plan.owner.username} is waiting for your "
                      f"private risks for the pre-mortem of “{plan.name}”.\n\n{link}\n\nPreMortem", None, [m.user.email], fail_silently=True)
        sent += 1
    messages.success(request, f"Reminder sent to {sent} teammate{'s' if sent != 1 else ''}." if sent else "Everyone has submitted.")
    return redirect("team_home", plan_id=plan.pk)


def _cluster(risks):
    """Group near-duplicate texts. Returns a list of lists of PrivateRisk, biggest groups first."""
    clusters = []
    for r in risks:
        for c in clusters:
            if _similar(r.text, c[0].text):
                c.append(r)
                break
        else:
            clusters.append([r])
    clusters.sort(key=lambda c: -len(c))
    return clusters


@login_required
@require_POST
def reveal(request, plan_id):
    plan = _owner_only(request, plan_id)
    session = get_session(plan)
    if session.revealed:
        return redirect("team_home", plan_id=plan.pk)
    rows = participants(plan)
    override = request.POST.get("override") == "1"
    if not all(r["submitted"] for r in rows) and not override:
        messages.error(request, "Reveal unlocks when everyone has submitted. As the owner you can override it.")
        return redirect("team_home", plan_id=plan.pk)
    risks = list(plan.private_risks.select_related("author"))
    if not risks:
        messages.error(request, "Nobody has added a risk yet.")
        return redirect("team_home", plan_id=plan.pk)
    plan.team_groups.all().delete()
    for n, cluster in enumerate(_cluster(risks)):
        g = TeamRiskGroup.objects.create(plan=plan, title=cluster[0].text, order=n)
        PrivateRisk.objects.filter(pk__in=[r.pk for r in cluster]).update(group=g)
    session.phase, session.revealed_at = "revealed", timezone.now()
    session.save()
    plan.team_members.filter(user=plan.owner).update(submitted=True)
    messages.success(request, "Revealed. Review the merged duplicates below.")
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def group_update(request, plan_id, pk):
    plan = _owner_only(request, plan_id)
    g = get_object_or_404(TeamRiskGroup, pk=pk, plan=plan)
    if request.POST.get("merge") in ("yes", "no"):
        g.merged = request.POST["merge"] == "yes"
    if request.POST.get("include") in ("yes", "no"):
        g.include = request.POST["include"] == "yes"
    g.save()
    return redirect("team_home", plan_id=plan.pk)


@login_required
@require_POST
def send_to_quantifier(request, plan_id):
    plan = _owner_only(request, plan_id)
    if not get_session(plan).revealed or not plan.team_groups.filter(include=True).exists():
        messages.error(request, "Reveal the risks and keep at least one selected first.")
        return redirect("team_home", plan_id=plan.pk)
    if not (plan.goal and plan.launch_date):
        messages.error(request, "Finish the plan intake before running the agents.")
        return redirect("plan_intake", plan_id=plan.pk)
    if available_backends() and not guardrails.allow_request(request.user.pk, settings.AI_RUNS_PER_HOUR):
        messages.error(request, "You have reached the hourly limit of AI runs. Please try again later.")
        return redirect("team_home", plan_id=plan.pk)
    busy = runner.active_run(plan)
    if busy:
        return redirect("run_progress", plan_id=plan.pk, number=busy.number)
    run = runner.launch(plan)
    if run.status == "running":
        return redirect("run_progress", plan_id=plan.pk, number=run.number)
    messages.success(request, f"Run #{run.number} complete: the team's risks were scored with everything else.")
    return redirect("risk_list", plan_id=plan.pk)


@login_required
@require_POST
def new_round(request, plan_id):
    plan = _owner_only(request, plan_id)
    plan.private_risks.all().delete()
    plan.team_groups.all().delete()
    plan.team_members.update(submitted=False, submitted_at=None)
    session = get_session(plan)
    session.phase, session.revealed_at = "collect", None
    session.save()
    messages.info(request, "New round started. Everyone can add private risks again.")
    return redirect("team_home", plan_id=plan.pk)
