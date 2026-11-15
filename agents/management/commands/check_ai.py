"""Report which AI backends are configured and time one real call: `python manage.py check_ai`."""
import time

from django.conf import settings
from django.core.management.base import BaseCommand

from agents.ai import guardrails
from agents.ai.client import available_backends, call_json, describe_backends

SYSTEM = 'Reply with ONE JSON object and nothing else: {"ok": true, "word": "<one word describing risk>"}'


class Command(BaseCommand):
    help = "Show configured AI backends and run one tiny test call through them."

    def handle(self, *args, **options):
        self.stdout.write(f"AI_BACKENDS setting: {settings.AI_BACKENDS}")
        backends = available_backends()
        if not backends:
            self.stdout.write(self.style.WARNING(
                "No model backend is configured. The agents will use the offline rules.\n"
                "Set AI_API_KEY + AI_API_MODEL (+ AI_API_BASE_URL) in .env for a hosted model, "
                "or AI_LOCAL_ENABLED=True for the on-device model."))
            return
        self.stdout.write("Configured: " + ", ".join(describe_backends()))
        start = time.time()
        try:
            data, backend = call_json(SYSTEM, "Say ok.", max_tokens=60)
        except guardrails.LLMError as exc:
            self.stdout.write(self.style.ERROR(f"Test call failed after {time.time() - start:.1f}s: {exc}"))
            return
        self.stdout.write(self.style.SUCCESS(f"OK via {backend} in {time.time() - start:.1f}s: {data}"))
