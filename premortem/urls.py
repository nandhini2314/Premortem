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
    path("accounts/password-reset/", auth_views.PasswordResetView.as_view(
        template_name="accounts/password_reset.html", email_template_name="accounts/password_reset_email.txt",
        subject_template_name="accounts/password_reset_subject.txt"), name="password_reset"),
    path("accounts/password-reset/sent/", auth_views.PasswordResetDoneView.as_view(
        template_name="accounts/password_reset_done.html"), name="password_reset_done"),
    path("accounts/reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="accounts/password_reset_confirm.html"), name="password_reset_confirm"),
    path("accounts/reset/done/", auth_views.PasswordResetCompleteView.as_view(
        template_name="accounts/password_reset_complete.html"), name="password_reset_complete"),
    path("account/", accounts.settings_page, name="account"),
    path("account/password/", accounts.PasswordChange.as_view(), name="password_change"),
    path("account/delete/", accounts.delete_account, name="account_delete"),
    path("help/", plan_views.help_page, name="help"),
    path("help/<slug:slug>/", plan_views.help_page, name="help_topic"),
    path("accounts/demo/", accounts.demo_login, name="demo"),
    path("accounts/", include("allauth.urls")),
    path("", plan_views.landing, name="home"),
    path("dashboard/", plan_views.dashboard, name="dashboard"),
    path("plans/", include("plans.urls")),
    path("plans/<int:plan_id>/", include("agents.urls")),
    path("plans/<int:plan_id>/risks/", include("risks.urls")),
    path("plans/<int:plan_id>/mitigations/", include("mitigations.urls")),
    path("plans/<int:plan_id>/team/", include("teams.urls")),
    path("plans/<int:plan_id>/report/", include("reports.urls")),
]

handler404 = "plans.views.not_found"
handler500 = "plans.views.server_error"
