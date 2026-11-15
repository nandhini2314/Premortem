from django.contrib import admin

from .models import EarlySignal, Mitigation


@admin.register(Mitigation)
class MitigationAdmin(admin.ModelAdmin):
    list_display = ("title", "risk", "owner", "due_date", "status", "source", "revised")
    list_filter = ("status", "source", "revised")


@admin.register(EarlySignal)
class EarlySignalAdmin(admin.ModelAdmin):
    list_display = ("description", "risk", "triggered")
    list_filter = ("triggered",)
