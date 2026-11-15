from django.conf import settings
from django.db import models
from django.urls import reverse


class Plan(models.Model):
    TEMPLATE_CHOICES = [
        ("event", "Event"),
        ("business", "Small business"),
        ("software", "Software project"),
        ("custom", "Custom"),
    ]
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("analyzed", "Analyzed"),
        ("archived", "Archived"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plans"
    )
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=300, blank=True)
    template = models.CharField(max_length=20, choices=TEMPLATE_CHOICES, default="custom")
    goal = models.TextField(blank=True)
    launch_date = models.DateField(null=True, blank=True)
    budget = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    team_size = models.PositiveSmallIntegerField(default=1)
    constraints = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="draft")
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("plan_overview", args=[self.pk])

    @property
    def latest_run(self):
        return self.runs.filter(status="complete").order_by("-number").first()


class IntakeAnswer(models.Model):
    """An answer to one of the Interviewer agent's follow-up questions."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="answers")
    question = models.CharField(max_length=300)
    answer = models.TextField(blank=True)
    skipped = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]
        unique_together = [("plan", "question")]

    def __str__(self):
        return f"{self.plan_id}: {self.question[:40]}"
