from django.contrib import admin

from .models import AgentMessage, AgentRun


class AgentMessageInline(admin.TabularInline):
    model = AgentMessage
    extra = 0
    fields = ("order", "agent", "kind", "source", "summary", "latency_ms")
    readonly_fields = fields
    can_delete = False


@admin.register(AgentRun)
class AgentRunAdmin(admin.ModelAdmin):
    list_display = ("plan", "number", "status", "mode", "model_name", "risk_count", "total_score", "residual_score", "started_at")
    list_filter = ("status", "mode")
    inlines = [AgentMessageInline]
