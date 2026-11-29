import os
from functools import lru_cache

from django.conf import settings
from django.contrib.staticfiles import finders

# Topics of the "How it works" guide: (slug, sidebar title). The first one is the default page.
HELP_TOPICS = [
    ("what", "What is a pre-mortem?"),
    ("steps", "The three steps"),
    ("agents", "The six agents"),
    ("features", "What you can do"),
    ("scoring", "How scoring works"),
    ("team", "Team mode"),
    ("faq", "FAQ"),
]


@lru_cache(maxsize=None)
def _asset_path(name):
    return finders.find(name)


def asset_version():
    """Newest modification time of the CSS/JS/logo files, so a changed file is never served from a stale browser cache."""
    stamps = []
    for name in ("css/style.css", "js/app.js", "img/logo.png", "img/logo-on-dark.png", "img/favicon.png"):
        path = _asset_path(name)
        if path:
            try:
                stamps.append(int(os.path.getmtime(path)))
            except OSError:
                pass
    return max(stamps) if stamps else 1


def site(request):
    """Values every template needs: product name, Google sign-in flag, guide topics, asset version."""
    match = getattr(request, "resolver_match", None)
    in_help = bool(match and match.url_name in ("help", "help_topic"))
    return {
        "SITE_NAME": settings.SITE_NAME,
        "google_enabled": settings.GOOGLE_ENABLED,
        "help_topics": HELP_TOPICS,
        "help_active": (match.kwargs.get("slug") or HELP_TOPICS[0][0]) if in_help else None,
        "ASSET_V": asset_version(),
    }
