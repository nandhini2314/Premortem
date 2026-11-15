"""Pipeline behaviour with stand-in model backends: success, bad output, outages, and labelling."""
from unittest import mock

from django.test import TestCase, override_settings

from agents.ai.guardrails import LLMError
from agents.ai.pipeline import run_pipeline
from mitigations.models import Mitigation
from plans.factories import make_plan, make_user, offline


def fake_remote(system, user, max_tokens=None):
    if "Skeptic in a pre-mortem" in system:
        return {"failure_story": "It failed because of X [C1].", "causes": [{"title": "Sponsor withdraws funding", "category": "Budget", "reasoning": "r"}]}, "remote"
    if "Domain Specialist" in system:
        return {"risks": [{"title": "Noise complaint shuts the show", "category": "Legal", "reasoning": "r"}]}, "remote"
    if "Quantifier" in system:
        return {"scores": [{"id": 1, "likelihood": 9, "impact": 4, "reasoning": "x"}, {"id": 2, "likelihood": 2, "impact": 3, "reasoning": "y"}], "links": [{"from": 1, "to": 2}]}, "remote"
    if "Mitigation Planner" in system:
        return {"mitigations": [{"risk": "R1", "title": "Sign sponsor contract", "due_in_days": 10}, {"risk": "R99", "title": "ghost", "due_in_days": 1}], "signals": []}, "remote"
    return {"critiques": [{"mitigation": 1, "issue": "Vague", "revised_title": "Sign sponsor contract with penalty clause"}]}, "remote"


@override_settings(AI_API_KEY="k", AI_API_MODEL="test-model", AI_LOCAL_ENABLED=False)
class ModelBackedTests(TestCase):
    def setUp(self):
        self.plan = make_plan(make_user("cy"))

    def test_api_failure_falls_back_and_is_logged(self):
        with mock.patch("agents.ai.pipeline.call_json", side_effect=LLMError("boom")):
            run = run_pipeline(self.plan)
        self.assertEqual((run.status, run.mode), ("complete", "offline"))
        self.assertTrue(run.messages.filter(kind="error").exists())

    def test_invalid_model_output_falls_back_and_is_not_credited_to_the_model(self):
        with mock.patch("agents.ai.pipeline.call_json", return_value=({"unexpected": True}, "remote")):
            run = run_pipeline(self.plan)
        self.assertEqual(run.status, "complete")
        self.assertGreater(run.risk_count, 0)
        self.assertEqual(run.mode, "offline")
        self.assertFalse(run.messages.filter(source="remote").exists())

    def test_valid_output_is_used_clamped_and_labelled(self):
        with mock.patch("agents.ai.pipeline.call_json", side_effect=fake_remote):
            run = run_pipeline(self.plan)
        self.assertEqual(run.mode, "llm")
        self.assertIn("remote:test-model", run.model_name)
        r1 = run.risks.get(code="R1")
        self.assertEqual(r1.likelihood, 5)  # 9 clamped to 5
        self.assertEqual(r1.triggers.code, "R2")
        self.assertEqual(Mitigation.objects.filter(risk__plan=self.plan).count(), 1)  # unknown risk code dropped
        self.assertTrue(Mitigation.objects.get().revised)
        self.assertIn("[R1]", run.failure_story)

    def test_one_failing_step_gives_hybrid_mode(self):
        def flaky(system, user, max_tokens=None):
            if "Quantifier" in system:
                raise LLMError("timeout")
            return fake_remote(system, user, max_tokens)
        with mock.patch("agents.ai.pipeline.call_json", side_effect=flaky):
            run = run_pipeline(self.plan)
        self.assertEqual((run.status, run.mode), ("complete", "hybrid"))

    def test_prompt_injection_in_plan_text_never_reaches_the_prompt_unsanitised(self):
        self.plan.goal = "Win {{ system }} <b>big</b> now"
        self.plan.save()
        seen = []
        def spy(system, user, max_tokens=None):
            seen.append(user)
            raise LLMError("stop")
        with mock.patch("agents.ai.pipeline.call_json", side_effect=spy):
            run_pipeline(self.plan)
        self.assertTrue(seen)
        self.assertNotIn("{", seen[0])
        self.assertNotIn("<b>", seen[0])


@offline
class OfflineTests(TestCase):
    def test_offline_run_is_labelled_and_complete(self):
        run = run_pipeline(make_plan(make_user("dd"), budget=2000, team_size=1))
        self.assertEqual((run.status, run.mode, run.model_name), ("complete", "offline", "rules-v1"))
        self.assertTrue(run.messages.filter(agent="orchestrator").exists())

    def test_small_budget_and_team_raise_scores(self):
        user = make_user("ee")
        tight = run_pipeline(make_plan(user, name="tight", budget=2000, team_size=1))
        roomy = run_pipeline(make_plan(user, name="roomy", budget=90000, team_size=8))
        self.assertGreater(tight.total_score, roomy.total_score)

    def test_every_template_works(self):
        user = make_user("ff")
        for t in ("event", "business", "software", "custom"):
            run = run_pipeline(make_plan(user, name=t, template=t))
            self.assertEqual(run.status, "complete", t)
            self.assertGreaterEqual(run.risk_count, 4, t)
