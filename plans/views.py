from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from agents.ai.library import INTERVIEWER_QUESTIONS
from risks.selectors import current_risks, plan_summary, upcoming_mitigations

from .access import get_owned_plan
from .forms import FollowUpForm, GoalStepForm, PlanCreateForm, TimelineStepForm
from .models import IntakeAnswer

STEPS = [(1, "Goal"), (2, "Timeline & budget"), (3, "Interviewer"), (4, "Review")]

TEMPLATE_CARDS = [
    ("event", "Event", "Weddings, fests, fundraisers"),
    ("business", "Small business", "Shops, food trucks, studios"),
    ("software", "Software project", "Apps, class projects"),
    ("custom", "Custom", "Start from a blank plan"),
]


def landing(request):
    return redirect("dashboard" if request.user.is_authenticated else "login")


@login_required
def dashboard(request):
    show_archived = request.GET.get("archived") == "1"
    plans = request.user.plans.all() if show_archived else request.user.plans.exclude(status="archived")
    cards = []
    for p in plans:
        s = plan_summary(p)
        cards.append({"plan": p, **s, "pct_total": min(100, round(100 * s["total"] / (s["count"] * 25))) if s["count"] else 0,
                      "pct_residual": min(100, round(100 * s["residual"] / (s["count"] * 25))) if s["count"] else 0})
    upcoming, due_week = upcoming_mitigations(request.user)
    active = [c for c in cards if c["plan"].status != "archived"]
    analysed = [c for c in active if c["count"]]
    return render(request, "plans/dashboard.html", {
        "cards": cards,
        "stats": {
            "active": len(active),
            "high": sum(c["high"] for c in active),
            "due_week": due_week,
            "avg_health": round(sum(c["health"] for c in analysed) / len(analysed)) if analysed else None,
        },
        "upcoming": upcoming,
        "show_archived": show_archived,
    })


@login_required
def plan_create(request):
    form = PlanCreateForm(request.POST or None, initial={"template": request.GET.get("template", "event")})
    if request.method == "POST" and form.is_valid():
        plan = form.save(commit=False)
        plan.owner = request.user
        plan.save()
        return redirect("plan_intake", plan_id=plan.pk)
    return render(request, "plans/plan_new.html", {
        "form": form, "cards": TEMPLATE_CARDS, "questions": INTERVIEWER_QUESTIONS,
    })


@login_required
def plan_intake(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    try:
        step = max(1, min(4, int(request.GET.get("step", 1))))
    except ValueError:
        step = 1
    questions = INTERVIEWER_QUESTIONS.get(plan.template, INTERVIEWER_QUESTIONS["custom"])
    existing = {a.question: a.answer for a in plan.answers.all()}
    form = None

    if step == 1:
        form = GoalStepForm(request.POST or None, instance=plan)
    elif step == 2:
        form = TimelineStepForm(request.POST or None, instance=plan)
    elif step == 3:
        form = FollowUpForm(request.POST or None, questions=questions, initial_answers=existing)

    if request.method == "POST" and step < 4 and form.is_valid():
        if step == 3:
            for q, a in form.answers():
                IntakeAnswer.objects.update_or_create(plan=plan, question=q, defaults={"answer": a, "skipped": not a})
        else:
            form.save()
        if "save_draft" in request.POST:
            messages.success(request, "Draft saved.")
            return redirect("dashboard")
        return redirect(f"{request.path}?step={step + 1}")

    return render(request, "plans/intake.html", {
        "plan": plan, "step": step, "steps": STEPS, "form": form,
        "answers": plan.answers.all(),
        "ready": bool(plan.goal and plan.launch_date),
    })


@login_required
def plan_overview(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    summary = plan_summary(plan)
    top = sorted(current_risks(plan), key=lambda r: -r.score)[:5]
    return render(request, "plans/overview.html", {"plan": plan, "active_tab": "overview", **summary, "top_risks": top})


@login_required
@require_POST
def plan_archive(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    plan.status = "analyzed" if plan.status == "archived" else "archived"
    plan.save(update_fields=["status", "updated_at"])
    messages.success(request, f"“{plan.name}” {'archived' if plan.status == 'archived' else 'restored'}.")
    return redirect("dashboard")


@login_required
@require_POST
def plan_delete(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    name = plan.name
    plan.delete()
    messages.success(request, f"Deleted “{name}”.")
    return redirect("dashboard")


def not_found(request, exception=None):
    return render(request, "404.html", status=404)


def server_error(request):
    return render(request, "500.html", status=500)
