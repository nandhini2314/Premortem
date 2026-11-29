"""Team mode: collaborators add private risks first, then everyone's risks are revealed together.

This mirrors a real pre-mortem workshop: independent input first, discussion second, so nobody anchors on the
first opinion posted.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class TeamSession(models.Model):
    """One team-mode round for a plan: collecting private risks, then revealed."""

    PHASES = [("collect", "Collecting private risks"), ("revealed", "Revealed")]

    plan = models.OneToOneField("plans.Plan", on_delete=models.CASCADE, related_name="team_session")
    phase = models.CharField(max_length=10, choices=PHASES, default="collect")
    revealed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Team session for {self.plan}"

    @property
    def revealed(self):
        return self.phase == "revealed"


class TeamMember(models.Model):
    """A collaborator on a plan. The plan owner is always a participant (see teams.access.participants)."""

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="team_members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_memberships")
    submitted = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(null=True, blank=True)
    reminded_at = models.DateTimeField(null=True, blank=True)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("plan", "user")]
        ordering = ["added_at"]

    def __str__(self):
        return f"{self.user} on {self.plan}"

    def mark_submitted(self):
        self.submitted, self.submitted_at = True, timezone.now()
        self.save(update_fields=["submitted", "submitted_at"])


class TeamRiskGroup(models.Model):
    """A cluster of near-duplicate private risks, created at reveal time. The owner can split or merge it."""

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="team_groups")
    title = models.CharField(max_length=200)
    merged = models.BooleanField(default=True)   # False = the owner chose "No, these are different risks"
    include = models.BooleanField(default=True)  # sent to the Quantifier on the next run
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class PrivateRisk(models.Model):
    """A worry typed by one collaborator. Invisible to everyone else until the session is revealed."""

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="private_risks")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="private_risks")
    text = models.CharField(max_length=200)
    group = models.ForeignKey(TeamRiskGroup, null=True, blank=True, on_delete=models.SET_NULL, related_name="entries")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return self.text
