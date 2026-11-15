"""Transparent scoring: score = likelihood x impact (each 1-5), range 1-25.

Residual risk: every mitigation linked to a risk reduces that risk's score.
A completed mitigation removes DONE_REDUCTION of the original score and an
in-progress one removes IN_PROGRESS_REDUCTION, capped at MAX_REDUCTION so a
risk is never assumed to be fully eliminated.
"""

LOW_MAX = 8
MEDIUM_MAX = 15

DONE_REDUCTION = 0.25
IN_PROGRESS_REDUCTION = 0.10
MAX_REDUCTION = 0.75


def severity_for(score: int) -> str:
    if score <= LOW_MAX:
        return "LOW"
    if score <= MEDIUM_MAX:
        return "MED"
    return "HIGH"


def clamp_1_5(value, default=3) -> int:
    try:
        value = int(round(float(value)))
    except (TypeError, ValueError):
        return default
    return max(1, min(5, value))


def reduction_for(risk) -> float:
    reduction = sum(
        DONE_REDUCTION if m.status == "done" else IN_PROGRESS_REDUCTION if m.status == "in_progress" else 0
        for m in risk.mitigations.all()
    )
    return min(MAX_REDUCTION, reduction)


def residual_score_for(risk) -> float:
    """Residual score of one risk after its mitigations."""
    return round(risk.score * (1 - reduction_for(risk)), 1)


def residual_likelihood_for(risk) -> int:
    """Likelihood used to place the risk on the 'after mitigations' heatmap."""
    return clamp_1_5(risk.likelihood * (1 - reduction_for(risk)))


def health_for(total: int, residual: int, count: int) -> int:
    """0-100 plan health: 100 when residual risk is 0, 0 when every risk is 5x5."""
    if not count:
        return 100
    return max(0, min(100, round(100 * (1 - residual / (count * 25)))))


def plan_scores(risks) -> dict:
    """Total / residual score for an iterable of risks."""
    risks = list(risks)
    total = sum(r.score for r in risks)
    residual = round(sum(residual_score_for(r) for r in risks))
    return {"total": total, "residual": residual, "count": len(risks)}
