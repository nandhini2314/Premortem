from django.db import models
from django.utils import timezone


class Mitigation(models.Model):
    STATUS_CHOICES = [
        ("todo", "To do"),
        ("in_progress", "In progress"),
        ("done", "Done"),
    ]
    SOURCE_CHOICES = [("agent", "Suggested by agent"), ("user", "Added by user")]

    risk = models.ForeignKey("risks.Risk", on_delete=models.CASCADE, related_name="mitigations")
    title = models.CharField(max_length=250)
    owner = models.CharField(max_length=80, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS_CHOICES, default="todo")
    source = models.CharField(max_length=10, choices=SOURCE_CHOICES, default="agent")
    critique = models.TextField(blank=True)  # Skeptic's attack on this mitigation
    revised = models.BooleanField(default=False)  # True if Planner revised it after critique
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return self.title

    @property
    def is_overdue(self):
        return bool(self.due_date and self.status != "done" and self.due_date < timezone.localdate())


class EarlySignal(models.Model):
    """A watchlist item: an observable sign that a risk is materializing."""

    risk = models.ForeignKey("risks.Risk", on_delete=models.CASCADE, related_name="signals")
    description = models.CharField(max_length=250)
    triggered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["triggered", "id"]

    def __str__(self):
        return self.description
