from django.db import models


class AgentRun(models.Model):
    """One execution of the multi-agent pipeline for a plan."""

    STATUS_CHOICES = [
        ("running", "Running"),
        ("complete", "Complete"),
        ("failed", "Failed"),
    ]
    MODE_CHOICES = [
        ("llm", "LLM (all agents)"),
        ("hybrid", "Hybrid (some agents used offline fallback)"),
        ("offline", "Offline rules (no LLM)"),
    ]

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="runs")
    number = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="running")
    mode = models.CharField(max_length=10, choices=MODE_CHOICES, default="offline")
    model_name = models.CharField(max_length=80, blank=True)
    tone = models.CharField(max_length=10, default="realistic")
    failure_story = models.TextField(blank=True)
    total_score = models.PositiveIntegerField(default=0)
    residual_score = models.PositiveIntegerField(default=0)
    risk_count = models.PositiveIntegerField(default=0)
    error = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-number"]
        unique_together = [("plan", "number")]

    def __str__(self):
        return f"{self.plan.name} run #{self.number}"

    @property
    def health(self):
        """0-100 plan health of this run's snapshot (see risks.scoring.health_for)."""
        from risks.scoring import health_for

        return health_for(self.total_score, self.residual_score, self.risk_count)


class AgentMessage(models.Model):
    """A logged step of a run: what an agent produced (kept for transparency)."""

    AGENTS = [
        ("interviewer", "Interviewer"),
        ("skeptic", "Skeptic"),
        ("specialist", "Domain Specialist"),
        ("quantifier", "Quantifier"),
        ("planner", "Mitigation Planner"),
        ("orchestrator", "Orchestrator"),
    ]
    KINDS = [
        ("output", "Output"),
        ("critique", "Critique"),
        ("revision", "Revision"),
        ("error", "Error / fallback"),
    ]

    run = models.ForeignKey(AgentRun, on_delete=models.CASCADE, related_name="messages")
    order = models.PositiveIntegerField()
    agent = models.CharField(max_length=20, choices=AGENTS)
    kind = models.CharField(max_length=10, choices=KINDS, default="output")
    source = models.CharField(max_length=10, default="offline")  # "llm" or "offline"
    summary = models.CharField(max_length=300)
    payload = models.JSONField(default=dict, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.run} / {self.agent}: {self.summary[:40]}"


class HealthSnapshot(models.Model):
    """One point on the Plan Health chart: the plan's scores at the moment the member pressed Recalculate."""

    plan = models.ForeignKey("plans.Plan", on_delete=models.CASCADE, related_name="health_snapshots")
    run = models.ForeignKey(AgentRun, null=True, blank=True, on_delete=models.SET_NULL, related_name="snapshots")
    total_score = models.PositiveIntegerField(default=0)
    residual_score = models.PositiveIntegerField(default=0)
    risk_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.plan} snapshot {self.created_at:%Y-%m-%d %H:%M}"

    @property
    def health(self):
        from risks.scoring import health_for

        return health_for(self.total_score, self.residual_score, self.risk_count)
