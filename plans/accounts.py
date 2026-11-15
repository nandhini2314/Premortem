"""
Accounts: log in, sign up and log out with a username and password (plus optional Google via allauth).

    /accounts/login/    Django's LoginView with our template
    /accounts/signup/   create an account, then sign straight in
    /accounts/logout/   POST only: signs out
    /accounts/demo/     one-click demo account with a pre-analysed sample plan
"""
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.views.generic import CreateView

from .seed import create_demo_plan


class PreMortemLoginView(LoginView):
    """Login form. A visitor who is already signed in is sent on instead of seeing the form again."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class SignUpView(CreateView):
    form_class = UserCreationForm
    template_name = "accounts/signup.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        user = form.save()
        login(self.request, user, backend="django.contrib.auth.backends.ModelBackend")
        messages.success(self.request, "Welcome to PreMortem! Start your first plan below.")
        return redirect("plan_create")


def demo_login(request):
    """Demo user with a sample plan built by the offline agents (free, deterministic)."""
    user, _ = User.objects.get_or_create(username="demo", defaults={"first_name": "Demo"})
    user.set_unusable_password()
    user.save()
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    plan = create_demo_plan(user)
    messages.info(request, "You are exploring the demo account. Sign up to keep your own plans.")
    return redirect(plan)
