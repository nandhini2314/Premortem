"""Backend selection, the hosted client (with a stand-in OpenAI client) and the AI-run rate limit."""
from io import StringIO
from types import SimpleNamespace
from unittest import mock

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from agents.ai import client, guardrails, remote
from plans.factories import make_plan, make_user, offline


def reply(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class SelectionTests(TestCase):
    @offline
    def test_nothing_configured_means_no_backend(self):
        self.assertEqual(client.available_backends(), [])
        with self.assertRaises(guardrails.LLMError):
            client.call_json("s", "u")

    @override_settings(AI_API_KEY="k", AI_API_MODEL="m", AI_LOCAL_ENABLED=True)
    def test_order_follows_setting(self):
        with override_settings(AI_BACKENDS=["remote", "local"]):
            self.assertEqual(client.available_backends(), ["remote", "local"])
        with override_settings(AI_BACKENDS=["local", "remote"]):
            self.assertEqual(client.available_backends(), ["local", "remote"])

    @override_settings(AI_API_KEY="k", AI_API_MODEL="", AI_LOCAL_ENABLED=False)
    def test_key_without_model_name_is_not_configured(self):
        self.assertFalse(remote.configured())

    @override_settings(AI_API_KEY="k", AI_API_MODEL="m", AI_LOCAL_ENABLED=True, AI_BACKENDS=["remote", "local"])
    def test_falls_through_to_local_when_remote_fails(self):
        with mock.patch.object(remote, "chat_json", side_effect=remote.ApiFailed("down")), \
             mock.patch("agents.ai.model.generate_text", return_value='{"ok": 1}'):
            data, backend = client.call_json("s", "u")
        self.assertEqual((data, backend), ({"ok": 1}, "local"))


@override_settings(AI_API_KEY="k", AI_API_MODEL="m", AI_API_BASE_URL="https://example.test/v1")
class RemoteTests(TestCase):
    def fake_openai(self, *replies):
        create = mock.Mock(side_effect=list(replies))
        fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
        return fake, create

    def test_parses_json_reply(self):
        fake, create = self.fake_openai(reply('```json\n{"a": 2}\n```'))
        with mock.patch.object(remote, "_client", return_value=fake):
            self.assertEqual(remote.chat_json([{"role": "user", "content": "x"}]), {"a": 2})
        self.assertEqual(create.call_args.kwargs["model"], "m")

    def test_retries_once_then_succeeds(self):
        fake, create = self.fake_openai(RuntimeError("rate limited"), reply('{"a": 3}'))
        with mock.patch.object(remote, "_client", return_value=fake):
            self.assertEqual(remote.chat_json([]), {"a": 3})
        self.assertEqual(create.call_count, 2)

    def test_gives_up_after_two_failures(self):
        fake, _ = self.fake_openai(RuntimeError("a"), reply("not json"))
        with mock.patch.object(remote, "_client", return_value=fake), self.assertRaises(remote.ApiFailed):
            remote.chat_json([])


class RateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")

    @override_settings(AI_API_KEY="k", AI_API_MODEL="m", AI_RUNS_PER_HOUR=2)
    def test_model_runs_are_limited_per_member(self):
        plan = make_plan(self.user)
        with mock.patch("agents.ai.pipeline.call_json", side_effect=guardrails.LLMError("x")):
            for _ in range(2):
                self.client.post(reverse("run_agents", args=[plan.pk]))
            before = plan.runs.count()
            r = self.client.post(reverse("run_agents", args=[plan.pk]), follow=True)
        self.assertEqual(plan.runs.count(), before)
        self.assertContains(r, "limit of 2 AI runs per hour")

    @offline
    def test_offline_runs_are_never_limited(self):
        plan = make_plan(self.user)
        with override_settings(AI_RUNS_PER_HOUR=1):
            for _ in range(3):
                self.client.post(reverse("run_agents", args=[plan.pk]))
        self.assertEqual(plan.runs.count(), 3)


class CommandTests(TestCase):
    @offline
    def test_check_ai_without_backends(self):
        out = StringIO()
        call_command("check_ai", stdout=out)
        self.assertIn("No model backend is configured", out.getvalue())

    @override_settings(AI_API_KEY="k", AI_API_MODEL="m")
    def test_check_ai_reports_a_working_backend(self):
        out = StringIO()
        with mock.patch.object(remote, "chat_json", return_value={"ok": True, "word": "fire"}):
            call_command("check_ai", stdout=out)
        self.assertIn("OK via remote", out.getvalue())
