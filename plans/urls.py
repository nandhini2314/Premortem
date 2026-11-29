from django.urls import path

from . import views

urlpatterns = [
    path("new/", views.plan_create, name="plan_create"),
    path("<int:plan_id>/", views.plan_overview, name="plan_overview"),
    path("<int:plan_id>/intake/", views.plan_intake, name="plan_intake"),
    path("<int:plan_id>/intake/autosave/", views.intake_autosave, name="intake_autosave"),
    path("<int:plan_id>/archive/", views.plan_archive, name="plan_archive"),
    path("<int:plan_id>/delete/", views.plan_delete, name="plan_delete"),
]
