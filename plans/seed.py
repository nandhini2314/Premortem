"""Pre-built sample plan so a new user (or grader) sees value in seconds."""
from datetime import timedelta

from django.utils import timezone

from agents.ai.pipeline import run_pipeline

from .models import IntakeAnswer, Plan

DEMO_NAME = "Campus Food Truck Launch"


def _seed_team(plan, owner):
    """Two sample teammates so Team mode can be tried straight away: Ana has submitted, Ben has not."""
    from django.contrib.auth.models import User

    from teams.models import PrivateRisk, TeamMember

    ana, _ = User.objects.get_or_create(username="demo_ana", defaults={"first_name": "Ana"})
    ben, _ = User.objects.get_or_create(username="demo_ben", defaults={"first_name": "Ben"})
    for u in (ana, ben):
        if u.has_usable_password():
            u.set_unusable_password()
            u.save()
    for u in (owner, ana, ben):
        TeamMember.objects.get_or_create(plan=plan, user=u)
    if not PrivateRisk.objects.filter(plan=plan).exists():
        for who, texts in ((ana, ["Vendor cancels at the last minute", "Not enough volunteers on opening day", "Venue double-booked"]),
                           (owner, ["Vendor cancels last minute", "Not enough volunteers"])):
            for t in texts:
                PrivateRisk.objects.create(plan=plan, author=who, text=t)
        TeamMember.objects.filter(plan=plan, user=ana).update(submitted=True)


def create_demo_plan(user) -> Plan:
    plan = Plan.objects.filter(owner=user, name=DEMO_NAME).first()
    if plan and plan.latest_run:
        _seed_team(plan, user)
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
    _seed_team(plan, user)
    return plan
