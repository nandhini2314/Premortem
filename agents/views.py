import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from plans.access import get_owned_plan
from risks.models import Risk
from risks.selectors import current_risks

from .ai import guardrails
from .ai.client import available_backends
from .ai.pipeline import _similar
from .models import AgentRun
from .runner import active_run, launch, progress


AGENT_ORDER = ["interviewer", "skeptic", "specialist", "quantifier", "planner", "orchestrator"]


@login_required
@require_POST
def run_agents(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    if not (plan.goal and plan.launch_date):
        messages.error(request, "Finish the intake (goal and target date) before running the agents.")
        return redirect("plan_intake", plan_id=plan.pk)
    busy = active_run(plan)
    if busy:  # never start two runs of the same plan at once
        messages.info(request, f"Run #{busy.number} is already in progress.")
        return redirect("run_progress", plan_id=plan.pk, number=busy.number)
    # Checked after the in-progress test so a bounced click does not use up the allowance.
    # Model calls cost money and time, so they are limited per member. Offline runs are free and never limited.
    if available_backends() and not guardrails.allow_request(request.user.pk, settings.AI_RUNS_PER_HOUR):
        messages.error(request, f"You have reached the limit of {settings.AI_RUNS_PER_HOUR} AI runs per hour. Please try again later.")
        return redirect("plan_overview", plan_id=plan.pk)
    tone = "harsh" if request.POST.get("tone") == "harsh" else "realistic"
    run = launch(plan, tone)
    if run.status == "running":  # background thread: show live progress
        return redirect("run_progress", plan_id=plan.pk, number=run.number)
    return _finish(request, plan, run)


def _finish(request, plan, run):
    if run.status == "complete":
        label = {"llm": "AI agents", "hybrid": "AI agents (some steps used offline rules)", "offline": "offline rule-based agents"}[run.mode]
        messages.success(request, f"Run #{run.number} complete using {label}: {run.risk_count} risks found.")
        return redirect("plan_story", plan_id=plan.pk)
    messages.error(request, "The analysis could not be completed. Your plan is unchanged; please try again.")
    return redirect("plan_overview", plan_id=plan.pk)


@login_required
def run_progress(request, plan_id, number):
    """Live progress page: polls run_status until the run finishes, then continues to the failure story."""
    plan = get_owned_plan(request, plan_id)
    run = get_object_or_404(AgentRun, plan=plan, number=number)
    return render(request, "agents/progress.html", {"plan": plan, "run": run, "data": progress(run)})


@login_required
def run_status(request, plan_id, number):
    plan = get_owned_plan(request, plan_id)
    run = get_object_or_404(AgentRun, plan=plan, number=number)
    return JsonResponse(progress(run))


@login_required
def story(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    run = plan.latest_run
    causes = [r for r in current_risks(plan) if r.source_agent == "skeptic"]
    return render(request, "agents/story.html", {"plan": plan, "run": run, "causes": causes, "active_tab": "story"})


@login_required
def transcript(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    runs = list(plan.runs.all())
    selected = None
    if request.GET.get("run", "").isdigit():
        selected = next((r for r in runs if r.number == int(request.GET["run"])), None)
    selected = selected or (runs[0] if runs else None)
    agent_filter = request.GET.get("agent", "")
    msgs = list(selected.messages.all()) if selected else []
    agents_present = []
    for a in AGENT_ORDER:
        n = sum(1 for m in msgs if m.agent == a)
        if n:
            agents_present.append({"key": a, "label": dict(selected.messages.model.AGENTS)[a], "count": n})
    if agent_filter:
        msgs = [m for m in msgs if m.agent == agent_filter]
    for m in msgs:
        m.pretty = json.dumps(m.payload, indent=2, ensure_ascii=False)
    return render(request, "agents/transcript.html", {
        "plan": plan, "runs": runs, "run": selected, "messages_list": msgs,
        "agents_present": agents_present, "agent_filter": agent_filter, "active_tab": "transcript",
    })


@login_required
def transcript_download(request, plan_id, number):
    plan = get_owned_plan(request, plan_id)
    run = get_object_or_404(AgentRun, plan=plan, number=number)
    data = {
        "plan": plan.name, "run": run.number, "mode": run.mode, "model": run.model_name,
        "messages": [{"order": m.order, "agent": m.agent, "kind": m.kind, "source": m.source,
                      "summary": m.summary, "payload": m.payload, "latency_ms": m.latency_ms} for m in run.messages.all()],
    }
    resp = HttpResponse(json.dumps(data, indent=2, ensure_ascii=False), content_type="application/json")
    resp["Content-Disposition"] = f'attachment; filename="premortem-plan{plan.pk}-run{run.number}.json"'
    return resp


@login_required
def health(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    runs = list(plan.runs.filter(status="complete").order_by("number"))
    # inline SVG line chart (no JS library needed)
    w, h, pad = 640, 260, 40
    peak = max([r.total_score for r in runs] + [25])
    pts = []
    for n, r in enumerate(runs):
        x = pad + (n * (w - 2 * pad) / max(1, len(runs) - 1) if len(runs) > 1 else (w - 2 * pad) / 2)
        pts.append({
            "run": r, "x": round(x, 1),
            "yt": round(h - pad - (h - 2 * pad) * r.total_score / peak, 1),
            "yr": round(h - pad - (h - 2 * pad) * r.residual_score / peak, 1),
        })
    ticks = [{"y": round(h - pad - (h - 2 * pad) * f, 1), "label": round(peak * f)} for f in (0, .25, .5, .75, 1)]
    total_area = (f"{pts[0]['x']},{h - pad} " + " ".join(f"{p['x']},{p['yt']}" for p in pts) + f" {pts[-1]['x']},{h - pad}") if pts else ""
    total_line = " ".join(f"{p['x']},{p['yt']}" for p in pts)
    resid_line = " ".join(f"{p['x']},{p['yr']}" for p in pts)

    compare = None
    a, b = request.GET.get("a"), request.GET.get("b")
    by_num = {str(r.number): r for r in runs}
    if a in by_num and b in by_num and a != b:
        ra, rb = by_num[a], by_num[b]
        ta = list(Risk.objects.filter(plan=plan, run=ra).values_list("title", flat=True))
        tb = list(Risk.objects.filter(plan=plan, run=rb).values_list("title", flat=True))
        added = [t for t in tb if not any(_similar(t, x) for x in ta)]
        resolved = [t for t in ta if not any(_similar(t, x) for x in tb)]
        compare = {"a": ra, "b": rb, "added": added, "resolved": resolved,
                   "d_total": rb.total_score - ra.total_score, "d_resid": rb.residual_score - ra.residual_score}
    return render(request, "agents/health.html", {
        "plan": plan, "runs": list(reversed(runs)), "pts": pts, "total_line": total_line,
        "resid_line": resid_line, "ticks": ticks, "total_area": total_area, "w": w, "h": h, "pad": pad, "peak": peak, "compare": compare,
        "active_tab": "health",
    })
