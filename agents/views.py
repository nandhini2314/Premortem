import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from plans.access import get_owned_plan
from risks.models import Risk
from risks.scoring import health_for, plan_scores
from risks.selectors import current_risks, sync_run_snapshot

from .ai import guardrails
from .ai.client import available_backends
from .ai.pipeline import _similar
from .models import AgentRun, HealthSnapshot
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
@require_POST
def recalculate(request, plan_id):
    """Save a new point on the health chart from the current scores and tasks. No agents are called."""
    plan = get_owned_plan(request, plan_id)
    run = plan.latest_run
    if not run:
        messages.error(request, "Run the agents first, then you can recalculate.")
        return redirect("plan_health", plan_id=plan.pk)
    sync_run_snapshot(plan)  # keeps the run history table in step with the same numbers
    run.refresh_from_db()
    last = plan.health_snapshots.order_by("-created_at", "-id").first()
    now = (run.total_score, run.residual_score, run.risk_count)
    if last and last.run_id == run.pk and (last.total_score, last.residual_score, last.risk_count) == now:
        messages.info(request, f"Nothing has changed since the last calculation. Health is {last.health}/100.")
        return redirect("plan_health", plan_id=plan.pk)
    snap = HealthSnapshot.objects.create(
        plan=plan, run=run, total_score=now[0], residual_score=now[1], risk_count=now[2])
    if last:
        messages.success(
            request,
            f"Recalculated without running the agents. Health {last.health} → {snap.health}/100, "
            f"total risk {last.total_score} → {snap.total_score}, residual {last.residual_score} → {snap.residual_score}, "
            f"risks {last.risk_count} → {snap.risk_count}.")
    else:
        messages.success(
            request,
            f"First calculation saved: health {snap.health}/100, total risk {snap.total_score}, "
            f"residual {snap.residual_score}, {snap.risk_count} risks.")
    return redirect("plan_health", plan_id=plan.pk)


@login_required
def health(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    runs = list(plan.runs.filter(status="complete").order_by("number"))
    # inline SVG line chart (no JS library needed)
    w, h, pad = 640, 260, 40
    snaps = list(plan.health_snapshots.select_related("run").order_by("created_at", "id"))
    peak = max([s.total_score for s in snaps] + [25])
    pts = []
    for n, r in enumerate(snaps):
        x = pad + (n * (w - 2 * pad) / max(1, len(snaps) - 1) if len(snaps) > 1 else (w - 2 * pad) / 2)
        pts.append({
            "snap": r, "n": n + 1, "x": round(x, 1),
            "yt": round(h - pad - (h - 2 * pad) * r.total_score / peak, 1),
            "yr": round(h - pad - (h - 2 * pad) * r.residual_score / peak, 1),
        })
    ticks = [{"y": round(h - pad - (h - 2 * pad) * f, 1), "label": round(peak * f)} for f in (0, .25, .5, .75, 1)]
    total_area = (f"{pts[0]['x']},{h - pad} " + " ".join(f"{p['x']},{p['yt']}" for p in pts) + f" {pts[-1]['x']},{h - pad}") if pts else ""
    total_line = " ".join(f"{p['x']},{p['yt']}" for p in pts)
    resid_line = " ".join(f"{p['x']},{p['yr']}" for p in pts)

    stale = False
    if runs:
        live = plan_scores(current_risks(plan))
        last = snaps[-1] if snaps else None
        stale = last is None or (live["total"], live["residual"], live["count"]) != (last.total_score, last.residual_score, last.risk_count)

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
        "active_tab": "health", "stale": stale, "history": list(reversed(pts)),
    })
