from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from plans.access import api_login_required, get_owned_plan, wants_json

from . import exports
from .forms import RiskCreateForm, RiskScoreForm
from .models import Risk
from .scoring import LOW_MAX, MEDIUM_MAX, residual_likelihood_for, residual_score_for
from .selectors import current_risks, sync_run_snapshot

SORTS = {"score": lambda r: -r.score, "code": lambda r: int(r.code[1:] or 0), "category": lambda r: r.category,
         "likelihood": lambda r: -r.likelihood, "impact": lambda r: -r.impact, "status": lambda r: r.status}
PAGE_SIZE = 8
COLUMNS = [("code", "#"), ("", "Risk"), ("category", "Category"), ("likelihood", "L"), ("impact", "I"), ("score", "Score"), ("", "Agent"), ("status", "Status")]


def filtered_risks(plan, params):
    risks = list(current_risks(plan))
    q = (params.get("q") or "").strip().lower()
    if q:
        risks = [r for r in risks if q in r.title.lower() or q in r.reasoning.lower()]
    cat = params.get("category")
    if cat:
        risks = [r for r in risks if r.category == cat]
    sev = params.get("severity")
    if sev in ("HIGH", "MED", "LOW"):
        risks = [r for r in risks if r.severity == sev]
    cell = params.get("cell")  # "L4I5" from the heatmap
    if cell and len(cell) == 4 and cell[0] == "L" and cell[2] == "I" and cell[1].isdigit() and cell[3].isdigit():
        risks = [r for r in risks if r.likelihood == int(cell[1]) and r.impact == int(cell[3])]
    sort = params.get("sort", "score")
    risks.sort(key=SORTS.get(sort, SORTS["score"]))
    return risks


@login_required
def risk_list(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    all_risks = list(current_risks(plan))
    risks = filtered_risks(plan, request.GET)
    try:
        page = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        page = 1
    pages = max(1, -(-len(risks) // PAGE_SIZE))
    page = min(page, pages)
    shown = risks[(page - 1) * PAGE_SIZE: page * PAGE_SIZE]
    for r in shown:
        r.residual = residual_score_for(r)
    params = request.GET.copy()
    params.pop("page", None)
    nosort = request.GET.copy()
    for k in ("page", "sort"):
        nosort.pop(k, None)
    return render(request, "risks/risk_list.html", {
        "cols": COLUMNS, "sort": request.GET.get("sort", "score"), "qs_nosort": nosort.urlencode(),
        "plan": plan, "risks": shown, "total_count": len(all_risks), "filtered_count": len(risks),
        "categories": sorted({r.category for r in all_risks}), "page": page, "pages": pages,
        "has_prev": page > 1, "has_next": page < pages, "qs": params.urlencode(),
        "f": request.GET, "focus": request.GET.get("focus", ""), "active_tab": "risks",
        "add_form": RiskCreateForm(initial={"likelihood": 3, "impact": 3, "category": "General"}),
    })


@login_required
@require_POST
def risk_update(request, plan_id, risk_id):
    plan = get_owned_plan(request, plan_id)
    risk = get_object_or_404(Risk, pk=risk_id, plan=plan)
    form = RiskScoreForm(request.POST, instance=risk)
    if form.is_valid():
        risk = form.save(commit=False)
        risk.user_edited = True
        risk.save()
        sync_run_snapshot(plan)
        if wants_json(request):
            return JsonResponse({"ok": True, "code": risk.code, "score": risk.score, "severity": risk.severity,
                                 "likelihood": risk.likelihood, "impact": risk.impact, "status": risk.status,
                                 "status_label": risk.get_status_display(), "residual": residual_score_for(risk)})
        messages.success(request, f"{risk.code} updated: score is now {risk.score} ({risk.severity}).")
    else:
        if wants_json(request):
            return JsonResponse({"ok": False, "error": "; ".join(e for errs in form.errors.values() for e in errs)}, status=400)
        messages.error(request, "Could not update: " + "; ".join(e for errs in form.errors.values() for e in errs))
    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("risk_list", plan_id=plan.pk)


@login_required
@require_POST
def risk_add(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    run = plan.latest_run
    if not run:
        messages.error(request, "Run the agents first, then add your own risks.")
        return redirect("plan_overview", plan_id=plan.pk)
    form = RiskCreateForm(request.POST)
    if form.is_valid():
        n = max([int(c[1:]) for c in Risk.objects.filter(plan=plan, run=run).values_list("code", flat=True)] + [0]) + 1
        risk = form.save(commit=False)
        risk.plan, risk.run, risk.code, risk.source_agent, risk.user_edited = plan, run, f"R{n}", "user", True
        risk.reasoning = "Added by you."
        risk.save()
        sync_run_snapshot(plan)
        messages.success(request, f"Added {risk.code}: {risk.title}")
    else:
        messages.error(request, "Could not add risk: " + "; ".join(e for errs in form.errors.values() for e in errs))
    return redirect("risk_list", plan_id=plan.pk)


@login_required
@require_POST
def risk_delete(request, plan_id, risk_id):
    plan = get_owned_plan(request, plan_id)
    risk = get_object_or_404(Risk, pk=risk_id, plan=plan)
    risk.delete()
    sync_run_snapshot(plan)
    messages.success(request, f"Removed {risk.code}.")
    return redirect("risk_list", plan_id=plan.pk)


@login_required
def heatmap(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    after = request.GET.get("view") == "after"
    risks = list(current_risks(plan))
    grid = {(l, i): [] for l in range(1, 6) for i in range(1, 6)}
    for r in risks:
        l = residual_likelihood_for(r) if after else r.likelihood
        grid[(l, r.impact)].append(r)
    rows = []
    for l in range(5, 0, -1):  # likelihood high at top
        rows.append({"l": l, "cells": [
            {"l": l, "i": i, "score": l * i, "risks": grid[(l, i)],
             "sev": "HIGH" if l * i > MEDIUM_MAX else "MED" if l * i > LOW_MAX else "LOW"}
            for i in range(1, 6)]})
    links = [(r, r.triggers) for r in risks if r.triggers_id]
    return render(request, "risks/heatmap.html", {
        "plan": plan, "rows": rows, "after": after, "links": links, "has_risks": bool(risks), "active_tab": "heatmap",
    })


# ----------------------------------------------------------------- JSON API
def _risk_json(r):
    return {"id": r.pk, "code": r.code, "title": r.title, "category": r.category, "likelihood": r.likelihood,
            "impact": r.impact, "score": r.score, "severity": r.severity, "status": r.status,
            "source_agent": r.source_agent, "residual_score": residual_score_for(r),
            "triggers": r.triggers.code if r.triggers_id else None}


@api_login_required
def api_risks(request, plan_id):
    """GET /plans/<id>/risks/api/risks.json?q=&category=&severity=&sort=  (same filters as the register)."""
    plan = get_owned_plan(request, plan_id)
    risks = filtered_risks(plan, request.GET)
    return JsonResponse({"plan": plan.name, "count": len(risks), "risks": [_risk_json(r) for r in risks]})


@api_login_required
def api_heatmap(request, plan_id):
    """GET /plans/<id>/risks/api/heatmap.json?view=before|after -> cell counts and the risk codes in each cell."""
    plan = get_owned_plan(request, plan_id)
    after = request.GET.get("view") == "after"
    cells = {}
    for r in current_risks(plan):
        l = residual_likelihood_for(r) if after else r.likelihood
        cells.setdefault(f"L{l}I{r.impact}", []).append(r.code)
    return JsonResponse({"view": "after" if after else "before", "cells": cells})


@login_required
def export_csv(request, plan_id):
    """GET /plans/<id>/risks/export.csv  -> the register (same filters as the table) as a CSV download."""
    plan = get_owned_plan(request, plan_id)
    return exports.risks_csv(plan, filtered_risks(plan, request.GET))
