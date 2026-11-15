from django.db import models
from django.urls import reverse

from .scoring import severity_for


class Risk(models.Model):
    STATUS_CHOICES = [
        ("open", "Open"),
        ("mitigating", "Mitigating"),
        ("resolved", "Resolved"),
    ]

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="risks")
    run = models.ForeignKey(
        "agents.AgentRun", on_delete=models.CASCADE, related_name="risks", null=True, blank=True
    )
    code = models.CharField(max_length=8)
    title = models.CharField(max_length=200)
    category = models.CharField(max_length=40, default="General")
    likelihood = models.PositiveSmallIntegerField(default=3)
    impact = models.PositiveSmallIntegerField(default=3)
    reasoning = models.TextField(blank=True)
    source_agent = models.CharField(max_length=20, default="user")
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="open")
    user_edited = models.BooleanField(default=False)
    triggers = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="triggered_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-likelihood", "-impact", "code"]
        unique_together = [("plan", "run", "code")]

    def __str__(self):
        return f"{self.code} {self.title}"

    @property
    def score(self):
        return self.likelihood * self.impact

    @property
    def severity(self):
        return severity_for(self.score)

    def get_absolute_url(self):
        return reverse("risk_list", args=[self.plan_id]) + f"#{self.code}"
