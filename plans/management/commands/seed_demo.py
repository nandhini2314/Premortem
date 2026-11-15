from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from plans.seed import create_demo_plan


class Command(BaseCommand):
    help = "Create the demo user and a pre-analysed sample plan (offline agents, no API key needed)."

    def handle(self, *args, **options):
        user, _ = User.objects.get_or_create(username="demo", defaults={"first_name": "Demo"})
        plan = create_demo_plan(user)
        self.stdout.write(self.style.SUCCESS(f"Demo plan ready: {plan.name} (id={plan.pk})"))
