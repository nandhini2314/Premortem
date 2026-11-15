from django.test import TestCase

from agents.ai.pipeline import run_pipeline
from plans.factories import make_plan, make_user, offline

from .scoring import health_for, residual_likelihood_for, residual_score_for, severity_for


class ScoringTests(TestCase):
    def test_severity_bands(self):
        self.assertEqual([severity_for(s) for s in (1, 8, 9, 15, 16, 25)], ["LOW", "LOW", "MED", "MED", "HIGH", "HIGH"])

    def test_health_bounds(self):
        self.assertEqual(health_for(0, 0, 0), 100)
        self.assertEqual(health_for(25, 25, 1), 0)
        self.assertEqual(health_for(25, 0, 1), 100)

    @offline
    def test_reduction_rules_and_cap(self):
        run = run_pipeline(make_plan(make_user()))
        risk = next(r for r in run.risks.all() if r.mitigations.count() >= 2)
        base = risk.score
        self.assertEqual(residual_score_for(risk), base)
        m1, m2 = list(risk.mitigations.all())[:2]
        m1.status = "done"; m1.save()
        self.assertEqual(residual_score_for(risk), round(base * 0.75, 1))
        m2.status = "in_progress"; m2.save()
        self.assertEqual(residual_score_for(risk), round(base * 0.65, 1))
        for i in range(5):
            risk.mitigations.create(title=f"extra {i}", status="done")
        self.assertEqual(residual_score_for(risk), round(base * 0.25, 1))  # capped at 75% reduction
        self.assertLessEqual(residual_likelihood_for(risk), risk.likelihood)
