"""Landing, help, account pages, alerts, autosave and the JSON fast paths used by the front end."""
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from agents.ai.pipeline import run_pipeline
from mitigations.models import EarlySignal, Mitigation

from .factories import make_plan, make_user, offline
from .models import IntakeAnswer, Plan

FETCH = {"HTTP_X_REQUESTED_WITH": "fetch"}


class PublicPageTests(TestCase):
    def test_landing_is_public_and_signed_in_users_go_to_dashboard(self):
        self.assertContains(self.client.get("/"), "before it starts")
        make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.assertRedirects(self.client.get("/"), reverse("dashboard"))

    def test_help_page_public_and_signed_in(self):
        self.assertContains(self.client.get(reverse("help")), "What is a pre-mortem")
        make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.assertContains(self.client.get(reverse("help")), "How scoring works")

    def test_help_topics_show_only_their_own_content(self):
        marks = {"what": "prospective hindsight", "steps": "Describe the plan", "agents": "Opposing incentives",
                 "features": "Interactive 5×5 heatmap", "scoring": "capped at 75%", "team": "Send to Quantifier", "faq": "Do I need an AI key"}
        for slug, mark in marks.items():
            html = self.client.get(reverse("help_topic", args=[slug])).content.decode()
            self.assertIn(mark, html, slug)
            for other, other_mark in marks.items():
                if other != slug and other_mark not in mark:
                    # the page body (not the sidebar/pills, which only hold titles) must not carry other topics' text
                    self.assertNotIn(other_mark, html, f"{other} leaked into {slug}")

    def test_help_default_is_first_topic_and_unknown_topic_404s(self):
        self.assertContains(self.client.get(reverse("help")), "prospective hindsight")
        self.assertEqual(self.client.get("/help/nope/").status_code, 404)

    def test_help_has_no_keyboard_shortcuts_card_and_sidebar_lists_topics(self):
        make_user()
        self.client.login(username="ann", password="pw12345!x")
        html = self.client.get(reverse("help_topic", args=["scoring"])).content.decode()
        self.assertNotIn("Keyboard shortcuts", html)
        for title in ("What is a pre-mortem?", "The three steps", "The six agents", "What you can do", "How scoring works", "Team mode", "FAQ"):
            self.assertIn(title, html)
        self.assertIn('aria-current="page"', html)

    def test_assets_are_versioned_so_browsers_do_not_serve_stale_files(self):
        html = self.client.get("/").content.decode()
        self.assertRegex(html, r"css/style\.css\?v=\d+")
        self.assertRegex(html, r"js/app\.js\?v=\d+")

    def test_pages_render_for_anonymous_visitors(self):
        for name in ("login", "signup", "password_reset", "password_reset_done", "password_reset_complete"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)

    def test_404_page_is_branded(self):
        self.assertContains(self.client.get("/nope/"), "could not be found", status_code=404)


class AccountTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")

    def test_profile_update_and_duplicate_email(self):
        make_user("bob").__class__.objects.filter(username="bob").update(email="bob@example.com")
        r = self.client.post(reverse("account"), {"first_name": "Ann", "last_name": "L", "email": "bob@example.com"})
        self.assertContains(r, "already uses this e-mail")
        self.client.post(reverse("account"), {"first_name": "Ann", "last_name": "L", "email": "ann@example.com"})
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.email), ("Ann", "ann@example.com"))

    def test_signup_form_accepts_name_and_email(self):
        self.client.logout()
        r = self.client.post(reverse("signup"), {"username": "newbie", "first_name": "New", "email": "n@example.com",
                                                 "password1": "S3cure-pass-9", "password2": "S3cure-pass-9"})
        self.assertRedirects(r, reverse("plan_create"))
        self.assertEqual(User.objects.get(username="newbie").email, "n@example.com")

    def test_delete_account_needs_password_and_confirmation(self):
        self.client.post(reverse("account_delete"), {"password": "wrong", "confirm": "DELETE"})
        self.assertTrue(User.objects.filter(username="ann").exists())
        self.client.post(reverse("account_delete"), {"password": "pw12345!x", "confirm": "nope"})
        self.assertTrue(User.objects.filter(username="ann").exists())
        self.client.post(reverse("account_delete"), {"password": "pw12345!x", "confirm": "DELETE"})
        self.assertFalse(User.objects.filter(username="ann").exists())

    def test_demo_account_cannot_be_deleted(self):
        self.client.logout()
        self.client.get(reverse("demo"))
        self.client.post(reverse("account_delete"), {"confirm": "DELETE"})
        self.assertTrue(User.objects.filter(username="demo").exists())

    def test_password_reset_sends_email(self):
        from django.core import mail

        User.objects.filter(username="ann").update(email="ann@example.com")
        self.client.logout()
        self.client.post(reverse("password_reset"), {"email": "ann@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)

    def test_remember_me_remembers_username_only(self):
        self.client.logout()
        r = self.client.post(reverse("login"), {"username": "ann", "password": "pw12345!x", "remember": "1"})
        self.assertEqual(r.cookies["pm_username"].value, "ann")
        self.client.logout()  # also clears the test client's cookies, so replay the cookie by hand
        self.client.cookies["pm_username"] = "ann"
        page = self.client.get(reverse("login"))
        self.assertContains(page, 'value="ann"')
        self.assertContains(page, 'value="1" checked')
        self.client.logout()
        r = self.client.post(reverse("login"), {"username": "ann", "password": "pw12345!x"})
        self.assertEqual(r.cookies["pm_username"].value, "")  # unticked clears it


@offline
class FrontEndEndpointTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.plan = make_plan(self.user)
        run_pipeline(self.plan)

    def test_risk_update_json(self):
        risk = self.plan.latest_run.risks.get(code="R1")
        r = self.client.post(reverse("risk_update", args=[self.plan.pk, risk.pk]), {"likelihood": 2, "impact": 5, "status": "open"}, **FETCH)
        j = r.json()
        self.assertTrue(j["ok"])
        self.assertEqual((j["score"], j["severity"]), (10, "MED"))

    def test_risk_update_json_rejects_bad_numbers(self):
        risk = self.plan.latest_run.risks.get(code="R1")
        r = self.client.post(reverse("risk_update", args=[self.plan.pk, risk.pk]), {"likelihood": 9, "impact": 5, "status": "open"}, **FETCH)
        self.assertEqual(r.status_code, 400)
        self.assertFalse(r.json()["ok"])

    def test_mitigation_status_json_returns_new_totals(self):
        m = Mitigation.objects.filter(risk__plan=self.plan).first()
        r = self.client.post(reverse("mitigation_status", args=[self.plan.pk, m.pk]), {"status": "done"}, **FETCH)
        j = r.json()
        self.assertTrue(j["ok"])
        self.assertEqual(j["counts"]["done"], 1)
        self.assertLess(j["residual"], j["total"])

    def test_mitigation_status_plain_post_still_redirects(self):
        m = Mitigation.objects.filter(risk__plan=self.plan).first()
        r = self.client.post(reverse("mitigation_status", args=[self.plan.pk, m.pk]), {"status": "in_progress"})
        self.assertEqual(r.status_code, 302)

    def test_intake_autosave_saves_valid_and_ignores_invalid(self):
        plan = make_plan(self.user, name="Draft", goal="", launch_date=None, budget=None)
        url = reverse("intake_autosave", args=[plan.pk])
        j = self.client.post(url, {"goal": "Open a pop-up shop downtown", "budget": "abc", "team_size": "4", "launch_date": "not-a-date"}).json()
        plan.refresh_from_db()
        self.assertTrue(j["ok"])
        self.assertEqual((plan.goal, plan.team_size, plan.budget, plan.launch_date), ("Open a pop-up shop downtown", 4, None, None))

    def test_intake_autosave_stores_follow_up_answers(self):
        plan = make_plan(self.user, name="Draft2")
        self.client.post(reverse("intake_autosave", args=[plan.pk]), {"q0": "Permit approved"})
        self.assertEqual(IntakeAnswer.objects.get(plan=plan).answer, "Permit approved")

    def test_autosave_is_owner_only(self):
        other = make_plan(make_user("bob"), name="Bobs")
        self.assertEqual(self.client.post(reverse("intake_autosave", args=[other.pk]), {"goal": "x"}).status_code, 404)

    def test_bell_lists_triggered_signals_and_overdue_actions(self):
        sig = EarlySignal.objects.filter(risk__plan=self.plan).first()
        sig.triggered = True
        sig.save()
        r = self.client.get(reverse("dashboard"))
        self.assertGreaterEqual(r.context["alert_count"], 1)
        self.assertContains(r, "Early-warning signal triggered")
        self.assertContains(r, "early-warning signal")  # dashboard banner

    def test_dashboard_lists_shared_plans(self):
        from teams.models import TeamMember

        other = make_plan(make_user("bob"), name="Bobs shared plan")
        TeamMember.objects.create(plan=other, user=self.user)
        self.assertContains(self.client.get(reverse("dashboard")), "Bobs shared plan")

    def test_every_plan_page_renders(self):
        for name in ("plan_overview", "plan_story", "risk_list", "plan_heatmap", "plan_mitigations", "team_home",
                     "plan_transcript", "plan_health", "plan_report"):
            self.assertEqual(self.client.get(reverse(name, args=[self.plan.pk])).status_code, 200, name)
