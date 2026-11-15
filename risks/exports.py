"""CSV export of the risk register (for sharing with a mentor, or opening in a spreadsheet)."""
import csv

from django.http import HttpResponse
from django.utils.text import slugify

from .scoring import residual_score_for

HEADER = ["id", "risk", "category", "likelihood", "impact", "score", "severity", "residual_score", "status", "source_agent", "mitigations_done", "mitigations_total"]


def _safe_cell(value):
    """Stop spreadsheet formula injection: a cell that starts with = + - @ is read as a formula by Excel."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def risks_csv(plan, risks):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="premortem-{slugify(plan.name) or plan.pk}-risks.csv"'
    writer = csv.writer(response)
    writer.writerow(HEADER)
    for r in risks:
        ms = list(r.mitigations.all())
        writer.writerow([
            r.code, _safe_cell(r.title), _safe_cell(r.category), r.likelihood, r.impact, r.score, r.severity,
            residual_score_for(r), r.status, r.source_agent, sum(1 for m in ms if m.status == "done"), len(ms),
        ])
    return response
