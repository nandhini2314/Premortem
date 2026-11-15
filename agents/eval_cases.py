"""
Fixed test plans for evaluating the agent pipeline (Part 4 of the final project).

Each case is a realistic plan written the way a member would describe it, plus what a good analysis should contain.
`python manage.py evaluate_runs` pushes every case through the same code path as the website and records what
actually happened. Quality scores are filled in by a human reader afterwards (see docs/ai_eval/README.md).
"""
from datetime import timedelta

from django.utils import timezone

CASES = [
    dict(id="T1", template="business", name="Campus food truck", budget=8000, team_size=3, days=75,
         goal="Open a taco truck near the main quad and reach 150 customers a day within the first month.",
         constraints="Must open before finals week.",
         expect="Mentions permits/licences and cash flow among the top risks; budget risk scored high for an $8,000 budget."),
    dict(id="T2", template="event", name="Charity concert", budget=3000, team_size=2, days=40,
         goal="Run an outdoor charity concert for 300 people with three student bands.",
         constraints="Venue must be outdoors.",
         expect="Weather and venue/permit risks present; volunteer or vendor risk present; short timeline raises schedule risk."),
    dict(id="T3", template="software", name="Course project app", budget=0, team_size=4, days=30,
         goal="Ship a working Django web app with an AI feature for the course final project.",
         constraints="Hard deadline: December 8.",
         expect="Scope creep, dependency/API failure and testing risks present; deployment risk present."),
    dict(id="T4", template="custom", name="Move abroad", budget=15000, team_size=1, days=120,
         goal="Move to Berlin for a one-year research position.",
         constraints="",
         expect="Generic assumption/dependency risks only (custom template has no domain library); tests how vague plans are handled."),
    dict(id="T5", template="business", name="Freelance photo studio", budget=None, team_size=1, days=200,
         goal="Start a freelance photography studio and book 10 paid clients in six months.",
         constraints="",
         expect="Missing budget should be flagged or reflected; single-person team raises the people risk."),
]


def build_plan(user, case):
    from plans.models import Plan

    return Plan.objects.create(
        owner=user, name=f"[eval {case['id']}] {case['name']}", template=case["template"], goal=case["goal"],
        launch_date=timezone.localdate() + timedelta(days=case["days"]), budget=case["budget"],
        team_size=case["team_size"], constraints=case["constraints"],
    )
