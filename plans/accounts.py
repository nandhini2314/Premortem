"""
Accounts: log in, sign up and log out with a username and password (plus optional Google via allauth).

    /accounts/login/    Django's LoginView with our template
    /accounts/signup/   create an account, then sign straight in
    /accounts/logout/   POST only: signs out
    /accounts/demo/     one-click demo account with a pre-analysed sample plan
"""
from django.conf import settings
from django.contrib import messages
from django import forms
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, UserCreationForm
from django.contrib.auth.models import User
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView

from .seed import create_demo_plan


class PreMortemLoginView(LoginView):
    """Login form. A visitor who is already signed in is sent on instead of seeing the form again."""

    template_name = "accounts/login.html"
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if not self.request.POST.get("remember"):
            self.request.session.set_expiry(0)  # "Remember me" unticked: the session ends when the browser closes
        return response


class SignUpForm(UserCreationForm):
    first_name = forms.CharField(max_length=60, required=False, label="Your name (optional)")
    email = forms.EmailField(required=False, help_text="Used for password reset and team invitations.")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "email")

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this e-mail already exists.")
        return email


class SignUpView(CreateView):
    form_class = SignUpForm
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


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        labels = {"first_name": "First name", "last_name": "Last name", "email": "E-mail"}

    def clean_email(self):
        email = self.cleaned_data.get("email", "").strip()
        if email and User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("Another account already uses this e-mail.")
        return email


class PasswordChange(PasswordChangeView):
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("account")

    def form_valid(self, form):
        messages.success(self.request, "Password changed.")
        return super().form_valid(form)


@login_required
def settings_page(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("account")
    plans = request.user.plans.count()
    return render(request, "accounts/settings.html", {
        "form": form, "plan_count": plans, "is_demo": request.user.username == "demo",
        "has_password": request.user.has_usable_password(),
    })


@login_required
@require_POST
def delete_account(request):
    user = request.user
    if user.username == "demo":
        messages.error(request, "The shared demo account cannot be deleted.")
        return redirect("account")
    if user.has_usable_password() and not authenticate(request, username=user.username, password=request.POST.get("password", "")):
        messages.error(request, "Wrong password: your account was not deleted.")
        return redirect("account")
    if request.POST.get("confirm", "").strip().lower() != "delete":
        messages.error(request, "Type DELETE to confirm.")
        return redirect("account")
    logout(request)
    user.delete()
    messages.success(request, "Your account and all its plans were deleted.")
    return redirect("login")
