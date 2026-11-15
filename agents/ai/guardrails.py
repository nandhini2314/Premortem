"""
Checks around the models: clean what goes in, validate what comes out, limit how often they are used.

Input side:  clean_text / check_text (plan fields typed by the member), allow_request (hourly limit).
Output side: extract_json and the validate_* functions, one per agent. A reply that fails validation raises
LLMError, which makes the orchestrator use the offline rules for that step only.
"""
import json
import re
import unicodedata

from django.core.cache import cache

from risks.scoring import clamp_1_5

MAX_FIELD_LENGTH = 600
MAX_TITLE = 200

# Phrases that try to steer the model away from its job. Kept short and specific to avoid blocking normal plans.
BLOCKED_PHRASES = (
    "ignore previous", "ignore all", "ignore the above", "ignore your instructions", "disregard",
    "system prompt", "reveal your", "api key", "you are now",
)
_UNSAFE_CHARS = re.compile(r"[^\w\s,.;:'&/()\[\]!?+%$#@-]")   # braces, double quotes, backticks, angle brackets...


class InvalidRequest(ValueError):
    """Text typed by the member cannot be sent to a model."""


class LLMError(Exception):
    """A model call failed or its reply did not pass validation."""


# ------------------------------------------------------------------------------------------------ input
def clean_text(value, max_length=MAX_FIELD_LENGTH):
    """Normalise free text: strip control characters, unsafe symbols and extra spaces."""
    text = unicodedata.normalize("NFKC", value or "")
    text = "".join(ch for ch in text if ch.isprintable() or ch.isspace())
    text = _UNSAFE_CHARS.sub(" ", text)
    return " ".join(text.split())[:max_length]


def check_text(value, max_length=MAX_FIELD_LENGTH):
    """Return cleaned text, or raise InvalidRequest when it is absurdly long or tries to redirect the model."""
    if len(value or "") > max_length * 2:
        raise InvalidRequest(f"Please keep this under {max_length} characters.")
    text = clean_text(value, max_length)
    lowered = text.lower()
    if any(phrase in lowered for phrase in BLOCKED_PHRASES):
        raise InvalidRequest("Please describe your plan in plain words; this text looks like an instruction to the AI.")
    return text


def allow_request(user_id, limit, scope="runs"):
    """Count one request in `scope` for this member; False once they pass `limit` within the hour."""
    key = f"ai-{scope}-{user_id}"
    cache.add(key, 0, timeout=3600)
    return cache.incr(key) <= limit


# ------------------------------------------------------------------------------------------------ output
def extract_json(text):
    """Pull the JSON object out of a reply that may carry extra words or a code fence; None if absent."""
    try:
        data = json.loads((text or "")[(text or "").index("{"): (text or "").rindex("}") + 1])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _s(value, limit):
    return clean_text(value, limit) if isinstance(value, str) else ""


def validate_skeptic(d):
    causes = d.get("causes") if isinstance(d, dict) else None
    story = _s(d.get("failure_story") if isinstance(d, dict) else None, 5000)
    if not isinstance(causes, list) or not causes or not story:
        raise LLMError("skeptic output missing failure_story/causes")
    clean = [
        {"title": _s(c["title"], MAX_TITLE), "category": _s(c.get("category"), 40) or "General", "reasoning": _s(c.get("reasoning"), 600)}
        for c in causes[:6] if isinstance(c, dict) and _s(c.get("title"), MAX_TITLE)
    ]
    if not clean:
        raise LLMError("skeptic returned no usable causes")
    return {"failure_story": story, "causes": clean}


def validate_specialist(d):
    risks = d.get("risks") if isinstance(d, dict) else None
    if not isinstance(risks, list):
        raise LLMError("specialist output missing risks")
    clean = [
        {"title": _s(r["title"], MAX_TITLE), "category": _s(r.get("category"), 40) or "General", "reasoning": _s(r.get("reasoning"), 600)}
        for r in risks[:6] if isinstance(r, dict) and _s(r.get("title"), MAX_TITLE)
    ]
    if not clean:
        raise LLMError("specialist returned no usable risks")
    return {"risks": clean}


def validate_quantifier(d):
    scores = d.get("scores") if isinstance(d, dict) else None
    if not isinstance(scores, list) or not scores:
        raise LLMError("quantifier output missing scores")
    clean = [
        {"id": s["id"], "likelihood": clamp_1_5(s.get("likelihood")), "impact": clamp_1_5(s.get("impact")), "reasoning": _s(s.get("reasoning"), 600)}
        for s in scores if isinstance(s, dict) and isinstance(s.get("id"), int)
    ]
    if not clean:
        raise LLMError("quantifier returned no usable scores")
    links = [l for l in d.get("links", []) if isinstance(l, dict) and isinstance(l.get("from"), int) and isinstance(l.get("to"), int)]
    return {"scores": clean, "links": links}


def validate_planner(d):
    ms = d.get("mitigations") if isinstance(d, dict) else None
    if not isinstance(ms, list) or not ms:
        raise LLMError("planner output missing mitigations")
    clean_m = [
        {"risk": _s(m.get("risk"), 8), "title": _s(m.get("title"), 250),
         "due_in_days": max(1, min(120, m["due_in_days"])) if isinstance(m.get("due_in_days"), int) else 14}
        for m in ms[:20] if isinstance(m, dict) and _s(m.get("title"), 250)
    ]
    clean_s = [
        {"risk": _s(s.get("risk"), 8), "description": _s(s.get("description"), 250)}
        for s in (d.get("signals") or [])[:12] if isinstance(s, dict) and _s(s.get("description"), 250)
    ]
    if not clean_m:
        raise LLMError("planner returned no usable mitigations")
    return {"mitigations": clean_m, "signals": clean_s}


def validate_critic(d):
    cs = d.get("critiques") if isinstance(d, dict) else None
    if not isinstance(cs, list):
        raise LLMError("critic output missing critiques")
    return {"critiques": [
        {"mitigation": c["mitigation"], "issue": _s(c.get("issue"), 400), "revised_title": _s(c.get("revised_title"), 250)}
        for c in cs[:6] if isinstance(c, dict) and isinstance(c.get("mitigation"), int)
    ]}
