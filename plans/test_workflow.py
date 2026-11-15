"""End-to-end workflow with the offline agents: intake -> run -> story / register / heatmap / board."""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from agents.ai.pipeline import run_pipeline
from mitigations.models import Mitigation
from risks.models import Risk

from .factories import make_plan, make_user, offline
from .models import Plan


@offline
class WorkflowTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")

    def test_create_plan_validation_and_redirect(self):
        r = self.client.post(reverse("plan_create"), {"template": "event", "name": "ab"})
        self.assertContains(r, "at least 3 characters")
        r = self.client.post(reverse("plan_create"), {"template": "event", "name": "Charity Concert"})
        plan = Plan.objects.get(name="Charity Concert")
        self.assertRedirects(r, reverse("plan_intake", args=[plan.pk]))

    def test_intake_validation(self):
        plan = make_plan(self.user, goal="")
        url = reverse("plan_intake", args=[plan.pk])
        self.assertContains(self.client.post(url + "?step=1", {"goal": "short"}), "little more detail")
        past = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertContains(self.client.post(url + "?step=2", {"launch_date": past, "team_size": 2}), "must be in the future")

    def test_intake_saves_each_step_and_followups(self):
        plan = make_plan(self.user, goal="", launch_date=None, budget=None)
        url = reverse("plan_intake", args=[plan.pk])
        self.assertRedirects(self.client.post(url + "?step=1", {"goal": "Run a charity concert for 200 people."}), url + "?step=2")
        future = (timezone.localdate() + timedelta(days=50)).isoformat()
        self.client.post(url + "?step=2", {"launch_date": future, "budget": "2500", "team_size": 3})
        self.client.post(url + "?step=3", {"q0": "Permit filed", "q1": "", "q2": ""})
        plan.refresh_from_db()
        self.assertEqual((plan.budget, plan.team_size), (2500, 3))
        self.assertEqual(plan.answers.count(), 3)
        self.assertEqual(plan.answers.filter(skipped=True).count(), 2)

    def test_full_workflow_end_to_end(self):
        plan = make_plan(self.user)
        r = self.client.post(reverse("run_agents", args=[plan.pk]))
        self.assertRedirects(r, reverse("plan_story", args=[plan.pk]))
        run = plan.latest_run
        self.assertEqual(run.mode, "offline")
        self.assertGreaterEqual(run.risk_count, 5)
        self.assertTrue(any(m.critique for m in Mitigation.objects.filter(risk__plan=plan)))
        for name in ["plan_overview", "plan_story", "risk_list", "plan_heatmap", "plan_mitigations", "plan_transcript", "plan_health"]:
            self.assertEqual(self.client.get(reverse(name, args=[plan.pk])).status_code, 200, name)

    def test_story_tags_match_register(self):
        plan = make_plan(self.user)
        run = run_pipeline(plan)
        codes = set(Risk.objects.filter(run=run).values_list("code", flat=True))
        tagged = set(re.findall(r"\[(R\d+)\]", run.failure_story))
        self.assertTrue(tagged and tagged <= codes)
        self.assertNotIn("[C", run.failure_story)

    def test_edit_score_recalculates_and_rejects_bad_values(self):
        plan = make_plan(self.user)
        run_pipeline(plan)
        risk = Risk.objects.filter(plan=plan).first()
        url = reverse("risk_update", args=[plan.pk, risk.pk])
        self.client.post(url, {"likelihood": 5, "impact": 5, "status": "open"})
        risk.refresh_from_db()
        self.assertEqual((risk.score, risk.severity, risk.user_edited), (25, "HIGH", True))
        self.client.post(url, {"likelihood": 9, "impact": 5, "status": "open"})
        risk.refresh_from_db()
        self.assertEqual(risk.likelihood, 5)

    def test_add_and_delete_risk(self):
        plan = make_plan(self.user)
        run_pipeline(plan)
        n = Risk.objects.filter(plan=plan).count()
        self.client.post(reverse("risk_add", args=[plan.pk]), {"title": "Sponsor pulls out", "category": "Budget", "likelihood": 3, "impact": 4})
        self.assertEqual(Risk.objects.filter(plan=plan).count(), n + 1)
        mine = Risk.objects.get(title="Sponsor pulls out")
        self.assertEqual((mine.source_agent, mine.score), ("user", 12))
        self.client.post(reverse("risk_delete", args=[plan.pk, mine.pk]))
        self.assertEqual(Risk.objects.filter(plan=plan).count(), n)

    def test_mitigation_progress_lowers_residual(self):
        plan = make_plan(self.user)
        run = run_pipeline(plan)
        before = run.residual_score
        for m in Mitigation.objects.filter(risk__plan=plan):
            self.client.post(reverse("mitigation_status", args=[plan.pk, m.pk]), {"status": "done"})
        run.refresh_from_db()
        self.assertLess(run.residual_score, before)
        self.assertEqual(run.total_score, before)

    def test_add_task_and_signal_toggle(self):
        plan = make_plan(self.user)
        run_pipeline(plan)
        risk = plan.latest_run.risks.first()
        self.client.post(reverse("mitigation_add", args=[plan.pk]), {"risk": risk.pk, "title": "Call the venue", "owner": "Ann"})
        self.assertTrue(Mitigation.objects.filter(title="Call the venue", source="user").exists())
        sig = risk.signals.first() or plan.latest_run.risks.exclude(signals=None).first().signals.first()
        self.client.post(reverse("signal_toggle", args=[plan.pk, sig.pk]))
        sig.refresh_from_db()
        self.assertTrue(sig.triggered)

    def test_run_requires_intake(self):
        plan = make_plan(self.user, goal="", launch_date=None)
        r = self.client.post(reverse("run_agents", args=[plan.pk]))
        self.assertRedirects(r, reverse("plan_intake", args=[plan.pk]))
        self.assertIsNone(plan.latest_run)

    def test_rerun_creates_new_run_and_health_compare(self):
        plan = make_plan(self.user)
        run_pipeline(plan)
        run_pipeline(plan)
        self.assertEqual(plan.runs.count(), 2)
        r = self.client.get(reverse("plan_health", args=[plan.pk]), {"a": 1, "b": 2})
        self.assertContains(r, "Total score")

    def test_json_api_and_filters(self):
        plan = make_plan(self.user)
        run_pipeline(plan)
        data = self.client.get(reverse("api_risks", args=[plan.pk]), {"severity": "HIGH"}).json()
        self.assertTrue(all(r["severity"] == "HIGH" for r in data["risks"]))
        hm = self.client.get(reverse("api_heatmap", args=[plan.pk])).json()
        self.assertEqual(sum(len(v) for v in hm["cells"].values()), Risk.objects.filter(plan=plan, run=plan.latest_run).count())

    def test_transcript_download(self):
        plan = make_plan(self.user)
        run = run_pipeline(plan)
        r = self.client.get(reverse("transcript_download", args=[plan.pk, run.number]))
        self.assertEqual(r["Content-Type"], "application/json")
        self.assertTrue(r.json()["messages"])
