"""Background-run helpers: stage tracking, busy guard, access control."""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from plans.factories import make_plan, make_user, offline

from .ai.pipeline import run_pipeline, start_run
from .runner import STAGES, active_run, launch, progress


@offline
class ProgressTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.plan = make_plan(self.user)

    def test_complete_run_has_every_stage_done(self):
        run = run_pipeline(self.plan)
        data = progress(run)
        self.assertEqual(data["status"], "complete")
        self.assertEqual(data["percent"], 100)
        self.assertEqual(len(data["stages"]), len(STAGES))
        self.assertTrue(all(s["state"] == "done" for s in data["stages"]))

    def test_new_run_has_first_stage_active(self):
        run = start_run(self.plan)
        data = progress(run)
        self.assertEqual(data["status"], "running")
        self.assertEqual(data["stages"][0]["state"], "active")
        self.assertEqual(data["percent"], 0)

    def test_stale_run_is_marked_failed(self):
        run = start_run(self.plan)
        run.started_at = timezone.now() - timedelta(minutes=30)
        run.save()
        self.assertEqual(progress(run)["status"], "failed")
        self.assertIsNone(active_run(self.plan))

    def test_launch_inline_when_background_is_off(self):
        run = launch(self.plan)
        self.assertEqual(run.status, "complete")

    def test_run_view_redirects_to_story_when_inline(self):
        r = self.client.post(reverse("run_agents", args=[self.plan.pk]))
        self.assertRedirects(r, reverse("plan_story", args=[self.plan.pk]))

    @override_settings(AGENT_RUNS_IN_BACKGROUND=True)
    def test_busy_plan_redirects_to_the_running_run(self):
        run = start_run(self.plan)  # a run that is still "running"
        r = self.client.post(reverse("run_agents", args=[self.plan.pk]))
        self.assertRedirects(r, reverse("run_progress", args=[self.plan.pk, run.number]), fetch_redirect_response=False)
        self.assertEqual(self.plan.runs.count(), 1)  # no second run was started

    def test_status_json_and_page(self):
        run = run_pipeline(self.plan)
        j = self.client.get(reverse("run_status", args=[self.plan.pk, run.number])).json()
        self.assertEqual(j["status"], "complete")
        self.assertContains(self.client.get(reverse("run_progress", args=[self.plan.pk, run.number])), "stage-list")

    def test_other_users_cannot_watch_a_run(self):
        run = run_pipeline(self.plan)
        make_user("bob")
        self.client.logout()
        self.client.login(username="bob", password="pw12345!x")
        self.assertEqual(self.client.get(reverse("run_status", args=[self.plan.pk, run.number])).status_code, 404)
