from django.contrib import messages
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from plans.access import get_owned_plan, wants_json
from risks.selectors import current_risks, plan_summary, sync_run_snapshot

from .forms import MitigationForm
from .models import EarlySignal, Mitigation

COLUMNS = [("todo", "To do"), ("in_progress", "In progress"), ("done", "Done")]


def _back(request, plan):
    nxt = request.POST.get("next", "")
    if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
        return redirect(nxt)
    return redirect("plan_mitigations", plan_id=plan.pk)


def _owned_mitigation(request, plan, pk):
    return get_object_or_404(Mitigation, pk=pk, risk__plan=plan)


def _totals(plan):
    """Numbers shown above the board; returned to the page after a drag-and-drop so it can update without reloading."""
    summary = plan_summary(plan)
    items = [m for r in current_risks(plan) for m in r.mitigations.all()]
    done = sum(1 for m in items if m.status == "done")
    n = summary["count"] * 25
    return {
        "total": summary["total"], "residual": summary["residual"], "health": summary["health"],
        "pct_total": min(100, round(100 * summary["total"] / n)) if n else 0,
        "pct_residual": min(100, round(100 * summary["residual"] / n)) if n else 0,
        "done": done, "n_items": len(items), "pct_done": round(100 * done / len(items)) if items else 0,
        "counts": {k: sum(1 for m in items if m.status == k) for k, _ in COLUMNS},
    }


@login_required
def board(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    risks = list(current_risks(plan))
    items = [m for r in risks for m in r.mitigations.all()]
    items.sort(key=lambda m: (m.due_date is None, m.due_date, m.id))
    columns = [{"key": k, "label": lbl, "items": [m for m in items if m.status == k]} for k, lbl in COLUMNS]
    signals = [s for r in risks for s in r.signals.all()]
    signals.sort(key=lambda s: (not s.triggered, s.id))
    summary = plan_summary(plan)
    done = sum(1 for m in items if m.status == "done")
    return render(request, "mitigations/board.html", {
        "plan": plan, "columns": columns, "signals": signals, "active_tab": "mitigations",
        "total": summary["total"], "residual": summary["residual"], "has_risks": bool(risks),
        "pct_total": min(100, round(100 * summary["total"] / (summary["count"] * 25))) if summary["count"] else 0,
        "pct_residual": min(100, round(100 * summary["residual"] / (summary["count"] * 25))) if summary["count"] else 0,
        "done": done, "n_items": len(items), "pct_done": round(100 * done / len(items)) if items else 0,
        "form": MitigationForm(plan=plan, initial={"owner": request.user.first_name or request.user.username}),
        "status_choices": Mitigation.STATUS_CHOICES,
    })


@login_required
@require_POST
def add(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    form = MitigationForm(request.POST, plan=plan)
    if form.is_valid():
        m = form.save(commit=False)
        m.source = "user"
        m.save()
        messages.success(request, "Task added.")
    else:
        messages.error(request, "Could not add task: " + "; ".join(e for errs in form.errors.values() for e in errs))
    return _back(request, plan)


@login_required
@require_POST
def update_status(request, plan_id, pk):
    plan = get_owned_plan(request, plan_id)
    m = _owned_mitigation(request, plan, pk)
    status = request.POST.get("status")
    if status not in dict(Mitigation.STATUS_CHOICES):
        messages.error(request, "Unknown status.")
        return _back(request, plan)
    m.status = status
    m.save(update_fields=["status"])
    risk = m.risk
    if risk.status != "resolved":
        risk.status = "mitigating" if risk.mitigations.exclude(status="todo").exists() else "open"
        risk.save(update_fields=["status"])
    sync_run_snapshot(plan)
    if wants_json(request):
        return JsonResponse({"ok": True, "status": m.status, "label": m.get_status_display(), **_totals(plan)})
    messages.success(request, f"“{m.title[:50]}” moved to {m.get_status_display()}.")
    return _back(request, plan)


@login_required
@require_POST
def update_details(request, plan_id, pk):
    plan = get_owned_plan(request, plan_id)
    m = _owned_mitigation(request, plan, pk)
    m.owner = request.POST.get("owner", m.owner)[:80]
    due = request.POST.get("due_date")
    if due:
        from datetime import date
        try:
            m.due_date = date.fromisoformat(due)
        except ValueError:
            messages.error(request, "Invalid date.")
            return _back(request, plan)
    m.save()
    return _back(request, plan)


@login_required
@require_POST
def delete(request, plan_id, pk):
    plan = get_owned_plan(request, plan_id)
    m = _owned_mitigation(request, plan, pk)
    m.delete()
    sync_run_snapshot(plan)
    messages.success(request, "Task removed.")
    return _back(request, plan)


@login_required
@require_POST
def toggle_signal(request, plan_id, pk):
    plan = get_owned_plan(request, plan_id)
    s = get_object_or_404(EarlySignal, pk=pk, risk__plan=plan)
    s.triggered = not s.triggered
    s.save(update_fields=["triggered"])
    messages.warning(request, f"Signal marked as triggered: {s.description}") if s.triggered else messages.success(request, "Signal cleared.")
    return _back(request, plan)
