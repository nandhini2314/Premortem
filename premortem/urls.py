"""URL configuration for the PreMortem project."""
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from plans import accounts
from plans import views as plan_views

urlpatterns = [
    path("admin/", admin.site.urls),
    # Our own login / signup / logout pages come first; allauth only supplies the Google start and callback URLs
    # (/accounts/google/login/ and /accounts/google/login/callback/).
    path("accounts/login/", accounts.PreMortemLoginView.as_view(), name="login"),
    path("accounts/signup/", accounts.SignUpView.as_view(), name="signup"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/demo/", accounts.demo_login, name="demo"),
    path("accounts/", include("allauth.urls")),
    path("", plan_views.landing, name="home"),
    path("dashboard/", plan_views.dashboard, name="dashboard"),
    path("plans/", include("plans.urls")),
    path("plans/<int:plan_id>/", include("agents.urls")),
    path("plans/<int:plan_id>/risks/", include("risks.urls")),
    path("plans/<int:plan_id>/mitigations/", include("mitigations.urls")),
]

handler404 = "plans.views.not_found"
handler500 = "plans.views.server_error"
