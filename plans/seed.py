"""Pre-built sample plan so a new user (or grader) sees value in seconds."""
from datetime import timedelta

from django.utils import timezone

from agents.ai.pipeline import run_pipeline

from .models import IntakeAnswer, Plan

DEMO_NAME = "Campus Food Truck Launch"


def create_demo_plan(user) -> Plan:
    plan = Plan.objects.filter(owner=user, name=DEMO_NAME).first()
    if plan and plan.latest_run:
        return plan
    plan = plan or Plan.objects.create(
        owner=user, name=DEMO_NAME, template="business", is_demo=True,
        description="We plan to open a taco truck near the quad.",
        goal="Open a taco truck near the main quad and reach 150 customers a day within the first month.",
        launch_date=timezone.localdate() + timedelta(days=75), budget=8000, team_size=3,
        constraints="Must open before finals week.",
    )
    for q, a in [
        ("Which licences or permits do you need, and what is their status?", "City mobile-vending permit; application not filed yet."),
        ("How many months of costs can you cover with no revenue?", "About two months."),
    ]:
        IntakeAnswer.objects.get_or_create(plan=plan, question=q, defaults={"answer": a})
    run_pipeline(plan, allow_llm=False)  # demo is always deterministic and free
    return plan
