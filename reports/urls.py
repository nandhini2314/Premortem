from django.urls import path

from . import views

urlpatterns = [
    path("", views.report, name="plan_report"),
    path("report.md", views.report_markdown, name="plan_report_md"),
]
