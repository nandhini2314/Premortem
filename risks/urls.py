from django.urls import path

from . import views

urlpatterns = [
    path("", views.risk_list, name="risk_list"),
    path("add/", views.risk_add, name="risk_add"),
    path("<int:risk_id>/update/", views.risk_update, name="risk_update"),
    path("<int:risk_id>/delete/", views.risk_delete, name="risk_delete"),
    path("heatmap/", views.heatmap, name="plan_heatmap"),
    path("export.csv", views.export_csv, name="risk_export"),
    path("api/risks.json", views.api_risks, name="api_risks"),
    path("api/heatmap.json", views.api_heatmap, name="api_heatmap"),
]
