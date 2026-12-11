from django.urls import path

from . import views

urlpatterns = [
    path("run/", views.run_agents, name="run_agents"),
    path("runs/<int:number>/progress/", views.run_progress, name="run_progress"),
    path("runs/<int:number>/status.json", views.run_status, name="run_status"),
    path("story/", views.story, name="plan_story"),
    path("transcript/", views.transcript, name="plan_transcript"),
    path("transcript/<int:number>/download/", views.transcript_download, name="transcript_download"),
    path("health/", views.health, name="plan_health"),
    path("health/recalculate/", views.recalculate, name="plan_recalculate"),
]
