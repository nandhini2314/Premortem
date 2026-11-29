"""
Access control shared by pages and the JSON API.

Pages use Django's @login_required, which redirects a visitor who is not signed in to the login page. A script
reading a JSON API cannot follow a login page, so protected APIs answer with a 401 JSON error instead.
"""
from functools import wraps

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, resolve_url

from .models import Plan


def get_owned_plan(request, plan_id) -> Plan:
    """404 (not 403) for plans that belong to someone else, so ids are not leaked."""
    return get_object_or_404(Plan, pk=plan_id, owner=request.user)


def api_login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse(
                {"error": "Authentication required. Log in to use this API.", "login_url": resolve_url(settings.LOGIN_URL)},
                status=401,
            )
        return view_func(request, *args, **kwargs)

    return wrapper


def wants_json(request) -> bool:
    """True for requests made by our own JavaScript (fetch sets this header); plain form posts keep redirecting."""
    return request.headers.get("X-Requested-With") == "fetch"
