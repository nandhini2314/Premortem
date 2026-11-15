import csv
import io

from django.test import TestCase
from django.urls import reverse

from agents.ai.pipeline import run_pipeline
from plans.factories import make_plan, make_user, offline

from .exports import _safe_cell


@offline
class ExportTests(TestCase):
    def setUp(self):
        self.user = make_user()
        self.client.login(username="ann", password="pw12345!x")
        self.plan = make_plan(self.user)
        run_pipeline(self.plan)

    def test_csv_has_header_and_rows(self):
        r = self.client.get(reverse("risk_export", args=[self.plan.pk]))
        self.assertEqual(r["Content-Type"], "text/csv")
        rows = list(csv.reader(io.StringIO(r.content.decode())))
        self.assertEqual(rows[0][:3], ["id", "risk", "category"])
        self.assertEqual(len(rows) - 1, self.plan.latest_run.risk_count)

    def test_csv_respects_filters(self):
        r = self.client.get(reverse("risk_export", args=[self.plan.pk]), {"severity": "HIGH"})
        rows = list(csv.reader(io.StringIO(r.content.decode())))[1:]
        self.assertTrue(all(row[6] == "HIGH" for row in rows))

    def test_formula_cells_are_neutralised(self):
        self.assertEqual(_safe_cell("=HYPERLINK(...)"), "'=HYPERLINK(...)")
        self.assertEqual(_safe_cell("Normal"), "Normal")

    def test_other_users_cannot_export(self):
        self.client.logout()
        make_user("zed")
        self.client.login(username="zed", password="pw12345!x")
        self.assertEqual(self.client.get(reverse("risk_export", args=[self.plan.pk])).status_code, 404)
