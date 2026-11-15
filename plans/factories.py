"""Small helpers that build model instances for tests and demos."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.utils import timezone

from .models import Plan


def make_user(username="ann", password="pw12345!x"):
    return User.objects.create_user(username, password=password)


def make_plan(user, **kw):
    defaults = dict(owner=user, name="Test Plan", template="event", goal="Run a charity concert for 200 people.",
                    launch_date=timezone.localdate() + timedelta(days=60), budget=5000, team_size=2)
    defaults.update(kw)
    return Plan.objects.create(**defaults)


# Tests must never call a real model, even if the developer's .env has an API key.
from django.test import override_settings  # noqa: E402

offline = override_settings(AI_API_KEY="", AI_API_MODEL="", AI_LOCAL_ENABLED=False)
