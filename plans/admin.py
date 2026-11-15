from django.contrib import admin

from .models import IntakeAnswer, Plan


class IntakeAnswerInline(admin.TabularInline):
    model = IntakeAnswer
    extra = 0


@admin.register(Plan)
class PlanAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "template", "status", "launch_date", "is_demo", "updated_at")
    list_filter = ("template", "status", "is_demo")
    search_fields = ("name", "owner__username", "goal")
    inlines = [IntakeAnswerInline]
