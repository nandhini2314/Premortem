"""
One entry point for every agent step: try each configured backend in AI_BACKENDS order.

    call_json(system, user) -> (data, backend)   backend is "remote" or "local"
Raises LLMError when no backend is configured or all of them fail, so the caller can use the offline rules.
"""
from django.conf import settings

from . import guardrails, model, remote
from .guardrails import LLMError

__all__ = ["LLMError", "available_backends", "call_json", "describe_backends"]


def available_backends():
    """Backends that are switched on and configured, in the order they will be tried."""
    out = []
    for name in settings.AI_BACKENDS:
        if name == "remote" and remote.configured():
            out.append("remote")
        elif name == "local" and settings.AI_LOCAL_ENABLED:
            out.append("local")
    return out


def describe_backends():
    names = {"remote": f"remote:{settings.AI_API_MODEL}", "local": f"local:{settings.AI_LOCAL_MODEL}"}
    return [names[b] for b in available_backends()]


def call_json(system, user, max_tokens=None):
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    errors = []
    for backend in available_backends():
        try:
            if backend == "remote":
                return remote.chat_json(messages, max_tokens), "remote"
            data = guardrails.extract_json(model.generate_text(messages, max_tokens))
            if data is None:
                raise LLMError("reply was not a JSON object")
            return data, "local"
        except (remote.ApiFailed, remote.ApiNotConfigured, model.ModelUnavailable, LLMError) as exc:
            errors.append(f"{backend}: {exc}")
    raise LLMError("; ".join(errors) or "no AI backend configured")
