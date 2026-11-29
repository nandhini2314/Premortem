"""Printable report (use the browser's Print > Save as PDF) and a Markdown download of the same content."""
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from mitigations.models import EarlySignal, Mitigation
from plans.access import get_owned_plan
from risks.scoring import residual_score_for
from risks.selectors import current_risks, plan_summary


def _data(plan):
    risks = sorted(current_risks(plan), key=lambda r: -r.score)
    for r in risks:
        r.residual = residual_score_for(r)
    tasks = [m for r in risks for m in r.mitigations.all()]
    tasks.sort(key=lambda m: (m.status == "done", m.due_date is None, m.due_date))
    signals = [s for r in risks for s in r.signals.all()]
    grid = {(l, i): [] for l in range(1, 6) for i in range(1, 6)}
    for r in risks:
        grid[(r.likelihood, r.impact)].append(r.code)
    rows = []
    for l in range(5, 0, -1):
        rows.append({"l": l, "cells": [{"i": i, "codes": grid[(l, i)], "score": l * i,
                                       "sev": "HIGH" if l * i > 15 else "MED" if l * i > 8 else "LOW"} for i in range(1, 6)]})
    return {
        "plan": plan, "run": plan.latest_run, "risks": risks, "tasks": tasks, "signals": signals, "grid": rows,
        "runs": list(plan.runs.filter(status="complete").order_by("-number")[:8]),
        "summary": plan_summary(plan), "generated": timezone.now(),
        "done": sum(1 for m in tasks if m.status == "done"),
    }


@login_required
def report(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    return render(request, "reports/report.html", {**_data(plan), "active_tab": "report"})


@login_required
def report_markdown(request, plan_id):
    plan = get_owned_plan(request, plan_id)
    d = _data(plan)
    run, sm = d["run"], d["summary"]
    out = [f"# Pre-mortem report: {plan.name}", "",
           f"*{plan.get_template_display()} · generated {d['generated']:%b %d, %Y} · PreMortem*", ""]
    out += ["## Plan", "", f"- **Goal:** {plan.goal or 'n/a'}", f"- **Target date:** {plan.launch_date or 'n/a'}",
            f"- **Budget:** {'$' + str(plan.budget) if plan.budget is not None else 'n/a'}", f"- **Team size:** {plan.team_size}",
            f"- **Constraints:** {plan.constraints or 'none'}", ""]
    if not run:
        out += ["_This plan has not been analysed yet._"]
    else:
        out += ["## Summary", "",
                f"- {sm['count']} risks, {sm['high']} high severity",
                f"- Total risk score {sm['total']} → residual {sm['residual']} after mitigations",
                f"- Plan health {sm['health']}/100 (run #{run.number}, {run.get_mode_display()})", "",
                "## Failure story", "", run.failure_story, "",
                "## Risk register", "", "| # | Risk | Category | L | I | Score | Residual | Status |", "|---|---|---|---|---|---|---|---|"]
        out += [f"| {r.code} | {r.title} | {r.category} | {r.likelihood} | {r.impact} | {r.score} {r.severity} | {r.residual} | {r.get_status_display()} |" for r in d["risks"]]
        out += ["", "## Mitigations", ""]
        out += [f"- [{'x' if m.status == 'done' else ' '}] **{m.risk.code}** {m.title} — {m.owner or 'unassigned'}, "
                f"{('due ' + m.due_date.strftime('%b %d')) if m.due_date else 'no date'} ({m.get_status_display()})" for m in d["tasks"]]
        out += ["", "## Early-warning signals", ""]
        out += [f"- {'**TRIGGERED**' if s.triggered else 'Not triggered'}: {s.description} ({s.risk.code})" for s in d["signals"]]
        out += ["", "---", "PreMortem is decision support, not a guarantee. AI-generated risks are suggestions the user can edit or reject."]
    resp = HttpResponse("\n".join(out) + "\n", content_type="text/markdown; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="premortem-{plan.pk}-report.md"'
    return resp
