from django.contrib import admin

from .models import Risk


@admin.register(Risk)
class RiskAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "plan", "category", "likelihood", "impact", "score", "status", "source_agent")
    list_filter = ("category", "status", "source_agent")
    search_fields = ("title", "plan__name")
