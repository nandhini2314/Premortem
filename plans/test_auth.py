"""Accounts, access control and the optional Google button."""
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse

from agents.ai.pipeline import run_pipeline

from .factories import make_plan, make_user, offline
from .models import Plan


class AuthTests(TestCase):
    def test_pages_require_login(self):
        for name in ("dashboard", "plan_create"):
            r = self.client.get(reverse(name))
            self.assertEqual(r.status_code, 302)
            self.assertIn("/accounts/login/", r["Location"])

    def test_signup_logs_in_and_creates_user(self):
        r = self.client.post(reverse("signup"), {"username": "newbie", "password1": "S3cure-pass-77", "password2": "S3cure-pass-77"})
        self.assertRedirects(r, reverse("plan_create"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_signup_rejects_weak_password(self):
        r = self.client.post(reverse("signup"), {"username": "x1", "password1": "12345678", "password2": "12345678"})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "errorlist")

    def test_login_and_logout_post_only(self):
        make_user()
        self.assertEqual(self.client.post(reverse("login"), {"username": "ann", "password": "pw12345!x"}).status_code, 302)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

    @offline
    def test_other_users_cannot_see_plan(self):
        self.client.login(username=make_user("ann").username, password="pw12345!x")
        plan = make_plan(make_user("bob"))
        for name in ["plan_overview", "risk_list", "plan_mitigations", "plan_transcript", "plan_health", "plan_story", "plan_heatmap"]:
            self.assertEqual(self.client.get(reverse(name, args=[plan.pk])).status_code, 404, name)
        self.assertEqual(self.client.post(reverse("run_agents", args=[plan.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("plan_delete", args=[plan.pk])).status_code, 404)
        self.assertTrue(Plan.objects.filter(pk=plan.pk).exists())

    @offline
    def test_cannot_touch_another_users_risk_or_task(self):
        self.client.login(username=make_user("ann").username, password="pw12345!x")
        bob_plan = make_plan(make_user("bob"))
        run_pipeline(bob_plan)
        risk = bob_plan.latest_run.risks.first()
        mit = risk.mitigations.first() or bob_plan.latest_run.risks.exclude(mitigations=None).first().mitigations.first()
        ann_plan = make_plan(User.objects.get(username="ann"))
        # ann cannot reach bob's objects even through her own plan's URL
        r = self.client.post(reverse("risk_update", args=[ann_plan.pk, risk.pk]), {"likelihood": 1, "impact": 1, "status": "open"})
        self.assertEqual(r.status_code, 404)
        r = self.client.post(reverse("mitigation_status", args=[ann_plan.pk, mit.pk]), {"status": "done"})
        self.assertEqual(r.status_code, 404)

    def test_api_answers_401_json_not_a_redirect(self):
        plan = make_plan(make_user("ann"))
        r = self.client.get(reverse("api_risks", args=[plan.pk]))
        self.assertEqual(r.status_code, 401)
        self.assertIn("login_url", r.json())

    @offline
    def test_demo_login_seeds_plan(self):
        r = self.client.get(reverse("demo"))
        plan = Plan.objects.get(owner__username="demo")
        self.assertRedirects(r, reverse("plan_overview", args=[plan.pk]))
        self.assertIsNotNone(plan.latest_run)


class GoogleButtonTests(TestCase):
    @override_settings(GOOGLE_ENABLED=False)  # a developer's real .env may contain Google keys
    def test_hidden_without_keys(self):
        self.assertNotContains(self.client.get(reverse("login")), "Continue with Google")

    def test_shown_with_keys(self):
        with override_settings(GOOGLE_ENABLED=True):
            self.assertContains(self.client.get(reverse("login")), "Continue with Google")
            self.assertContains(self.client.get(reverse("signup")), "Sign up with Google")
