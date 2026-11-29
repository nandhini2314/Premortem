from django.test import TestCase
from django.urls import reverse

from agents.ai.pipeline import run_pipeline
from plans.factories import make_plan, make_user, offline


@offline
class ReportTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.plan = make_plan(self.user)

    def test_report_before_analysis_explains_itself(self):
        r = self.client.get(reverse("plan_report", args=[self.plan.pk]))
        self.assertContains(r, "Not analysed yet")

    def test_report_contains_every_section(self):
        run_pipeline(self.plan)
        r = self.client.get(reverse("plan_report", args=[self.plan.pk]))
        for text in ("Pre-mortem report", "Failure story", "Risk register", "Mitigations", "Early-warning signals", "Print / Save as PDF"):
            self.assertContains(r, text)

    def test_markdown_download(self):
        run_pipeline(self.plan)
        r = self.client.get(reverse("plan_report_md", args=[self.plan.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        body = r.content.decode()
        self.assertIn("# Pre-mortem report: Test Plan", body)
        self.assertIn("| R1 |", body)

    def test_other_users_cannot_read_the_report(self):
        run_pipeline(self.plan)
        make_user("bob")
        self.client.logout()
        self.client.login(username="bob", password="pw12345!x")
        self.assertEqual(self.client.get(reverse("plan_report", args=[self.plan.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("plan_report_md", args=[self.plan.pk])).status_code, 404)
