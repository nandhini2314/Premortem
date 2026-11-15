"""Settings shared by every environment. development.py and production.py extend this module."""
from pathlib import Path

from premortem.secrets_environment import env

BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Required in production (production.py refuses to start without it); development.py supplies a throwaway key.
SECRET_KEY = env("SECRET_KEY", default="")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # django-allauth: optional "Continue with Google" (OAuth 2.0); the button only shows when keys are set
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "plans",
    "agents",
    "risks",
    "mitigations",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
]

ROOT_URLCONF = "premortem.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "premortem.context.site",
            ],
        },
    },
]

WSGI_APPLICATION = "premortem.wsgi.application"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/Chicago"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Static files: site-wide CSS lives in one project-level folder; `collectstatic` gathers it into STATIC_ROOT
# (git-ignored, rebuilt on every deploy).
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "premortem" / "ui-ux" / "static"]
STATIC_ROOT = BASE_DIR / "premortem" / "ui-ux" / "staticfiles"

# Authentication: pages marked @login_required send visitors to LOGIN_URL.
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# Google OAuth (optional). Credentials come from Google Cloud Console -> APIs & Services -> Credentials.
# Authorised redirect URIs to register there:
#   http://127.0.0.1:8000/accounts/google/login/callback/
#   https://<your-host>/accounts/google/login/callback/
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", default="")
GOOGLE_CLIENT_SECRET = env("GOOGLE_CLIENT_SECRET", default="")
GOOGLE_ENABLED = bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)
SOCIALACCOUNT_PROVIDERS = {
    "google": {
        "APP": {"client_id": GOOGLE_CLIENT_ID, "secret": GOOGLE_CLIENT_SECRET, "key": ""},
        "SCOPE": ["profile", "email"],
        "AUTH_PARAMS": {"access_type": "online", "prompt": "select_account"},
    }
}
SOCIALACCOUNT_AUTO_SIGNUP = True
SOCIALACCOUNT_LOGIN_ON_GET = False
SOCIALACCOUNT_EMAIL_AUTHENTICATION = True
SOCIALACCOUNT_EMAIL_AUTHENTICATION_AUTO_CONNECT = True
ACCOUNT_EMAIL_VERIFICATION = "none"
ACCOUNT_LOGOUT_REDIRECT_URL = LOGOUT_REDIRECT_URL

# --------------------------------------------------------------------------------------------- AI features
SITE_NAME = "PreMortem"

# Order in which model backends are tried for every agent step: "remote" (hosted, OpenAI-compatible API),
# "local" (open model from Hugging Face running inside this server). Whatever is not configured is skipped.
# If every backend is missing or fails, that step uses the deterministic offline rules (agents/ai/library.py).
AI_BACKENDS = env.list("AI_BACKENDS", default=["remote", "local"])

# Hosted language-model service. Works with any provider that offers an OpenAI-compatible endpoint. Leave
# AI_API_KEY empty to switch it off. The key lives in .env, never in git.
AI_API_KEY = env("AI_API_KEY", default="")
AI_API_BASE_URL = env("AI_API_BASE_URL", default="")   # empty = the OpenAI endpoint
AI_API_MODEL = env("AI_API_MODEL", default="")
AI_API_TIMEOUT_SECONDS = env.int("AI_API_TIMEOUT_SECONDS", default=30)

# On-device model (optional, needs `pip install -r requirements-local.txt`). Weights download from Hugging Face on
# first use and are cached on disk (never committed).
AI_LOCAL_ENABLED = env.bool("AI_LOCAL_ENABLED", default=False)
AI_LOCAL_MODEL = env("AI_LOCAL_MODEL", default="HuggingFaceTB/SmolLM2-1.7B-Instruct")
AI_LOCAL_TIMEOUT_SECONDS = env.int("AI_LOCAL_TIMEOUT_SECONDS", default=120)

# Limits per signed-in member: full agent runs per hour (one run = ~6 model calls) and a cap on model output.
AI_RUNS_PER_HOUR = env.int("AI_RUNS_PER_HOUR", default=6)
AI_MAX_NEW_TOKENS = env.int("AI_MAX_NEW_TOKENS", default=1200)
