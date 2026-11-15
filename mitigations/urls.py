from django.urls import path

from . import views

urlpatterns = [
    path("", views.board, name="plan_mitigations"),
    path("add/", views.add, name="mitigation_add"),
    path("<int:pk>/status/", views.update_status, name="mitigation_status"),
    path("<int:pk>/details/", views.update_details, name="mitigation_details"),
    path("<int:pk>/delete/", views.delete, name="mitigation_delete"),
    path("signals/<int:pk>/toggle/", views.toggle_signal, name="signal_toggle"),
]
