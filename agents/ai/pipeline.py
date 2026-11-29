"""Orchestrator: runs the six-agent pre-mortem pipeline for one plan.

Skeptic -> Domain Specialist -> (merge + de-duplicate) -> Quantifier ->
Mitigation Planner -> Skeptic critique -> Planner revision.

Each agent step tries the LLM first. If the LLM is not configured, errors, or
returns output that fails validation, that single step falls back to the
offline rules in library.py and the failure is logged as an AgentMessage so
the transcript stays honest about what produced what.
"""
import logging
import time
from datetime import timedelta
from difflib import SequenceMatcher

from django.db import transaction
from django.utils import timezone

from mitigations.models import EarlySignal, Mitigation
from plans.models import Plan
from risks.models import Risk
from risks.scoring import clamp_1_5, plan_scores

from . import prompts
from .library import items_for
from . import guardrails
from .client import available_backends, call_json, describe_backends
from .guardrails import LLMError

logger = logging.getLogger(__name__)

DUPLICATE_THRESHOLD = 0.72


# --------------------------------------------------------------------------- context
def build_context(plan: Plan) -> dict:
    today = timezone.localdate()
    days = (plan.launch_date - today).days if plan.launch_date else None
    answers = {a.question: a.answer for a in plan.answers.all() if a.answer and not a.skipped}
    return {
        "name": guardrails.clean_text(plan.name, 120),
        "template": plan.get_template_display(),
        "description": guardrails.clean_text(plan.description, 300),
        "goal": guardrails.clean_text(plan.goal),
        "target_date": plan.launch_date.isoformat() if plan.launch_date else None,
        "days_until_target": days,
        "budget_usd": str(plan.budget) if plan.budget is not None else None,
        "team_size": plan.team_size,
        "hard_constraints": guardrails.clean_text(plan.constraints),
        "follow_up_answers": "; ".join(f"{q} -> {guardrails.clean_text(a)}" for q, a in answers.items()) or None,
    }


# --------------------------------------------------------------------------- helpers
CATEGORY_KEYWORDS = [
    ("Legal", ("permit", "licen", "legal", "insurance", "compliance", "regulat", "contract", "liabil")),
    ("Budget", ("budget", "cost", "price", "money", "fund", "cash", "overrun", "expens", "refund")),
    ("People", ("quit", "volunteer", "staff", "hire", "team", "burn", "sick", "no-show", "turnover", "cook")),
    ("Schedule", ("late", "delay", "deadline", "schedul", "timeline", "double-book", "overrun")),
    ("Market", ("sales", "customer", "demand", "rsvp", "audience", "turnout", "competitor", "marketing")),
    ("Weather", ("weather", "rain", "storm", "snow", "heat")),
    ("Operations", ("vendor", "supplier", "equipment", "break", "logistic", "venue", "power", "supply")),
    ("Technical", ("bug", "server", "outage", "security", "data", "integration", "deploy", "api")),
]


def guess_category(text: str) -> str:
    low = text.lower()
    for name, words in CATEGORY_KEYWORDS:
        if any(w in low for w in words):
            return name
    return "General"


def team_concerns(plan: Plan) -> list[dict]:
    """Revealed team concerns marked for inclusion, shaped like the Skeptic's/Specialist's candidates."""
    from teams.models import TeamRiskGroup  # local import: teams depends on this package's helpers

    def item(title, n):
        return {
            "title": guardrails.clean_text(title, 200), "category": guess_category(title),
            "reasoning": f"Raised independently by {n} teammate{'s' if n != 1 else ''} in team mode.",
            "agent": "team",
            # starting scores for the offline Quantifier: concerns several people raised alone are more likely
            "_meta": {"l": min(5, 2 + n), "i": 3,
                      "reason": f"Raised independently by {n} teammate{'s' if n != 1 else ''} in team mode, so it is taken seriously."},
        }

    items = []
    for g in TeamRiskGroup.objects.filter(plan=plan, include=True).prefetch_related("entries"):
        if g.merged:
            items.append(item(g.title, g.entries.count()))
        else:  # the owner said these are different risks: each entry stands alone
            items.extend(item(e.text, 1) for e in g.entries.all())
    return items


def _similar(a: str, b: str) -> bool:
    a, b = a.lower().strip(), b.lower().strip()
    if SequenceMatcher(None, a, b).ratio() >= DUPLICATE_THRESHOLD:
        return True
    ta, tb = set(a.split()), set(b.split())
    return bool(ta and tb) and len(ta & tb) / len(ta | tb) >= 0.6


def dedupe(items: list[dict]) -> list[dict]:
    """Keep the first of any near-duplicate pair (earlier = Skeptic)."""
    kept: list[dict] = []
    for item in items:
        if not any(_similar(item["title"], k["title"]) for k in kept):
            kept.append(item)
    return kept


def _text(value, limit) -> str:
    return str(value or "").strip()[:limit]


# --------------------------------------------------------------------------- offline agents
def offline_skeptic(ctx, template, tone):
    specialist = items_for(template, "specialist")
    generic = items_for(template, "skeptic")
    causes = ([specialist[0]] if specialist else []) + generic[:3]
    harsh = tone == "harsh"
    opener = (
        f"It is {(timezone.localdate() + timedelta(days=180)).strftime('%B')}. {ctx['name']} has failed"
        + (" badly and publicly." if harsh else ".")
    )
    parts = [opener]
    for n, c in enumerate(causes, start=1):
        verb = "Then" if n > 1 else "First,"
        parts.append(f"{verb} {c['title'][0].lower() + c['title'][1:]} [C{n}]. {c['reason']}")
    parts.append(
        "None of this was unforeseeable; each warning sign was visible weeks earlier."
        if not harsh
        else "Every one of these was visible in advance, and nobody acted on any of them."
    )
    return {
        "failure_story": " ".join(parts),
        "causes": [
            {"title": c["title"], "category": c["category"], "reasoning": c["reason"], "_meta": c}
            for c in causes
        ],
    }


def offline_specialist(ctx, template, tone):
    specialist = items_for(template, "specialist")[1:]
    generic = items_for(template, "skeptic")[3:]
    rest = specialist + generic
    return {
        "risks": [
            {"title": c["title"], "category": c["category"], "reasoning": c["reason"], "_meta": c}
            for c in rest
        ]
    }


def offline_quantifier(ctx, risks):
    scores, links = [], []
    for n, r in enumerate(risks, start=1):
        meta = r.get("_meta") or {}
        l, i = meta.get("l", 3), meta.get("i", 3)
        notes = []
        budget = ctx.get("budget_usd")
        if r["category"] == "Budget" and budget is not None and float(budget) < 10000:
            l += 1
            notes.append("budget under $10,000 leaves little slack")
        if r["category"] == "People" and ctx.get("team_size", 1) <= 2:
            l += 1
            notes.append(f"team of {ctx['team_size']} has no spare capacity")
        days = ctx.get("days_until_target")
        if r["category"] in ("Schedule", "Legal") and days is not None and days < 90:
            l += 1
            notes.append(f"only {days} days until the target date")
        l, i = clamp_1_5(l), clamp_1_5(i)
        base = meta.get("reason", r.get("reasoning", ""))
        reasoning = base + (" Adjusted: " + "; ".join(notes) + "." if notes else "")
        scores.append({"id": n, "likelihood": l, "impact": i, "reasoning": reasoning})
        target = meta.get("triggers")
        if target:
            for m, other in enumerate(risks, start=1):
                if other["category"] == target and m != n:
                    links.append({"from": n, "to": m})
                    break
    return {"scores": scores, "links": links}


def offline_planner(ctx, risk_rows):
    mitigations, signals = [], []
    for rank, row in enumerate(risk_rows):
        meta = row.get("_meta") or {}
        steps = meta.get("mitigations") or [f"Assign an owner and define the first concrete step to reduce: {row['title']}"]
        for k, step in enumerate(steps[:2]):
            mitigations.append({"risk": row["code"], "title": step, "due_in_days": min(90, 7 * (rank + 1) + 7 * k)})
        signals.append({"risk": row["code"], "description": meta.get("signal") or f"Early signs that '{row['title']}' is happening"})
    return {"mitigations": mitigations, "signals": signals}


def offline_critic(mitigation_rows):
    critiques = []
    for row in mitigation_rows[:4]:
        critiques.append(
            {
                "mitigation": row["n"],
                "issue": "Has a single owner and no deadline buffer; if this slips, the risk stays fully open.",
                "revised_title": f"{row['title']} (name a backup owner and finish one week before the deadline)",
            }
        )
    return {"critiques": critiques}


# --------------------------------------------------------------------------- orchestration
class Runner:
    def __init__(self, plan: Plan, tone: str, allow_llm: bool = True):
        self.plan = plan
        self.tone = tone
        self.allow_llm = allow_llm and bool(available_backends())
        self.ctx = build_context(plan)
        self.order = 0
        self.sources: list[str] = []
        self.run = None

    def log(self, agent, summary, payload, source, kind="output", latency=0):
        self.order += 1
        self.run.messages.create(
            order=self.order, agent=agent, kind=kind, source=source,
            summary=summary[:300], payload=payload, latency_ms=latency,
        )

    def step(self, agent, system, user, validate, offline, summarize, kind="output"):
        """Run one agent: LLM first, offline rules on any failure. Returns the validated dict."""
        started = time.monotonic()
        source = "offline"
        try:
            if not self.allow_llm:
                raise LLMError("LLM disabled for this run")
            data, backend = call_json(system, user)
            result = validate(data)
            source = backend  # only credited to the model once its reply passed validation
        except LLMError as exc:
            result = offline()
            if self.allow_llm:  # only worth recording as a failure if we actually tried
                self.log(agent, f"LLM step failed, used offline rules: {str(exc)[:160]}", {"error": str(exc)}, "offline", "error")
                logger.warning("agent %s fell back to offline: %s", agent, exc)
        latency = int((time.monotonic() - started) * 1000)
        self.sources.append(source)
        payload = {k: v for k, v in result.items()}
        self.log(agent, summarize(result), _strip_meta(payload), source, kind, latency)
        return result

    def user_block(self, extra=""):
        tone_note = "\nTone: be harsh and blunt." if self.tone == "harsh" else ""
        return prompts.plan_block(self.ctx) + tone_note + (("\n" + extra) if extra else "")


def _strip_meta(obj):
    if isinstance(obj, dict):
        return {k: _strip_meta(v) for k, v in obj.items() if k != "_meta"}
    if isinstance(obj, list):
        return [_strip_meta(v) for v in obj]
    return obj


def start_run(plan: Plan, tone: str = "realistic", allow_llm: bool = True):
    """Create the AgentRun row (status "running") so a page can show progress before the work finishes."""
    number = (plan.runs.order_by("-number").values_list("number", flat=True).first() or 0) + 1
    return plan.runs.create(
        number=number, tone=tone, model_name=", ".join(describe_backends()) if (allow_llm and available_backends()) else "rules-v1"
    )


def run_pipeline(plan: Plan, tone: str = "realistic", allow_llm: bool = True, run=None):
    """Execute the whole pipeline and persist the results. Returns the AgentRun.

    Pass a run made by start_run() to execute it (used by the background thread); otherwise one is created here.
    """
    run = run or start_run(plan, tone, allow_llm)
    runner = Runner(plan, tone, allow_llm)
    runner.run = run
    try:
        _execute(runner, plan, run, tone)
    except Exception as exc:  # last-resort guard: never leave a run "running"
        logger.exception("pipeline crashed")
        run.status, run.error, run.finished_at = "failed", f"{type(exc).__name__}: {exc}", timezone.now()
        run.save()
    return run


def _execute(r: Runner, plan: Plan, run, tone):
    template = plan.template

    sk = r.step(
        "skeptic", prompts.SKEPTIC, r.user_block(), guardrails.validate_skeptic,
        lambda: offline_skeptic(r.ctx, template, tone),
        lambda d: f"Failure story written: {len(d['causes'])} causes found.",
    )
    sp = r.step(
        "specialist", prompts.SPECIALIST,
        r.user_block("Causes already found: " + "; ".join(c["title"] for c in sk["causes"])),
        guardrails.validate_specialist, lambda: offline_specialist(r.ctx, template, tone),
        lambda d: f"Added {len(d['risks'])} plan-type risks.",
    )

    merged = []
    for n, c in enumerate(sk["causes"], start=1):
        merged.append({**c, "agent": "skeptic", "cause_no": n})
    merged += [{**c, "agent": "specialist"} for c in sp["risks"]]
    before = len(merged)
    merged = dedupe(merged)
    agent_count = len(merged)
    # Concerns the team raised privately and then revealed together (teams app). The owner already decided in team
    # mode which entries are duplicates of each other, so they are not de-duplicated again here. A concern an agent
    # already found is not added twice: that agent risk is annotated instead, and the Orchestrator says so.
    team_items = team_concerns(plan)
    folded = 0
    for t in team_items:
        twin = next((m for m in merged[:agent_count] if _similar(m["title"], t["title"])), None)
        if twin:
            folded += 1
            twin["reasoning"] = (twin.get("reasoning", "") + " Also raised by the team.").strip()
            if twin.get("_meta"):
                twin["_meta"] = {**twin["_meta"], "reason": twin["_meta"].get("reason", "") + " Also raised by the team."}
        else:
            merged.append(t)
    added = len(team_items) - folded
    message = f"Merged {before} candidate risks into {agent_count} (removed {before - agent_count} duplicates)."
    if team_items:
        message += f" Added {added} team concern(s); {folded} already covered by agent risks."
    r.log("orchestrator", message, {"before": before, "after": len(merged), "team_added": added, "team_folded": folded}, "offline")

    numbered = "\n".join(f"{n}. [{m['category']}] {m['title']}" for n, m in enumerate(merged, start=1))
    qt = r.step(
        "quantifier", prompts.QUANTIFIER, r.user_block("Risks:\n" + numbered), guardrails.validate_quantifier,
        lambda: offline_quantifier(r.ctx, merged),
        lambda d: f"Scored {len(d['scores'])} risks; flagged {len(d['links'])} compounding link(s).",
    )
    by_id = {s["id"]: s for s in qt["scores"]}

    with transaction.atomic():
        rows = []
        for n, m in enumerate(merged, start=1):
            s = by_id.get(n, {"likelihood": 3, "impact": 3, "reasoning": "Not scored by the Quantifier; default 3x3 used."})
            rows.append({**m, "n": n, "likelihood": s["likelihood"], "impact": s["impact"], "why": s["reasoning"] or m.get("reasoning", "")})
        rows.sort(key=lambda x: (-(x["likelihood"] * x["impact"]), x["n"]))
        code_for_n = {}
        created = {}
        for rank, row in enumerate(rows, start=1):
            code = f"R{rank}"
            row["code"] = code
            code_for_n[row["n"]] = code
            created[code] = Risk.objects.create(
                plan=plan, run=run, code=code, title=row["title"], category=row["category"],
                likelihood=row["likelihood"], impact=row["impact"], reasoning=row["why"],
                source_agent=row["agent"],
            )
        for link in qt["links"]:
            a, b = code_for_n.get(link["from"]), code_for_n.get(link["to"])
            if a and b and a != b:
                created[a].triggers = created[b]
                created[a].save(update_fields=["triggers"])

        story = sk["failure_story"]
        for row in rows:
            if row.get("cause_no"):
                story = story.replace(f"[C{row['cause_no']}]", f"[{row['code']}]")
        run.failure_story = story

    # --- Mitigation Planner
    top = rows[:6]
    table = "\n".join(f"{x['code']}: {x['title']} (L{x['likelihood']} x I{x['impact']})" for x in top)
    pl = r.step(
        "planner", prompts.PLANNER, r.user_block("Top risks:\n" + table), guardrails.validate_planner,
        lambda: offline_planner(r.ctx, top),
        lambda d: f"Proposed {len(d['mitigations'])} actions and {len(d['signals'])} warning signals.",
    )
    owner = (plan.owner.first_name or plan.owner.username)[:80]
    today = timezone.localdate()
    made = []
    with transaction.atomic():
        for m in pl["mitigations"]:
            risk = created.get(m["risk"])
            if risk:
                made.append(Mitigation.objects.create(
                    risk=risk, title=m["title"], owner=owner,
                    due_date=today + timedelta(days=m["due_in_days"]), source="agent"))
        for s in pl["signals"]:
            risk = created.get(s["risk"])
            if risk:
                EarlySignal.objects.create(risk=risk, description=s["description"])

    # --- Devil's advocate: one critique round, one revision
    if made:
        mrows = [{"n": n, "title": m.title, "risk": m.risk.code} for n, m in enumerate(made, start=1)]
        listing = "\n".join(f"{x['n']}. ({x['risk']}) {x['title']}" for x in mrows)
        cr = r.step(
            "skeptic", prompts.CRITIC, r.user_block("Proposed mitigations:\n" + listing), guardrails.validate_critic,
            lambda: offline_critic(mrows),
            lambda d: f"Critiqued {len(d['critiques'])} mitigation(s).", kind="critique",
        )
        revised = 0
        for c in cr["critiques"]:
            if 1 <= c["mitigation"] <= len(made):
                m = made[c["mitigation"] - 1]
                m.critique = c["issue"]
                if c["revised_title"]:
                    m.title, m.revised = c["revised_title"], True
                    revised += 1
                m.save()
        r.log("planner", f"Revised {revised} mitigation(s) after the critique.", {"revised": revised},
              r.sources[-1], "revision")

    scores = plan_scores(created.values())
    run.total_score, run.residual_score, run.risk_count = scores["total"], scores["residual"], scores["count"]
    llm_steps = sum(1 for x in r.sources if x != "offline")
    run.mode = "llm" if llm_steps == len(r.sources) else "offline" if llm_steps == 0 else "hybrid"
    run.status, run.finished_at = "complete", timezone.now()
    run.save()
    plan.status = "analyzed"
    plan.save(update_fields=["status", "updated_at"])
    r.log("orchestrator", f"Run complete: {scores['count']} risks, total score {scores['total']}, mode {run.mode}.",
          scores, "offline")
