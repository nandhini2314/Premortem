"""Production settings: debug off, hosts and database taken from the environment."""
from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F401,F403

DEBUG = False

if not SECRET_KEY:  # noqa: F405
    raise ImproperlyConfigured("Set SECRET_KEY in .env (a long random string) before running in production.")

# Comma-separated list in .env, e.g. ALLOWED_HOSTS=yourname.pythonanywhere.com
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[".pythonanywhere.com", "localhost", "127.0.0.1"])  # noqa: F405
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])  # noqa: F405

# SQLite by default; set DATABASE_URL (for example a Postgres URL) to switch databases.
DATABASES = {"default": env.db("DATABASE_URL", default=f'sqlite:///{BASE_DIR / "db.sqlite3"}')}  # noqa: F405

# Set HTTPS_ONLY=True once the site is served over HTTPS so cookies are never sent in clear text.
HTTPS_ONLY = env.bool("HTTPS_ONLY", default=False)  # noqa: F405
SESSION_COOKIE_SECURE = HTTPS_ONLY
CSRF_COOKIE_SECURE = HTTPS_ONLY

# PythonAnywhere / Render terminate HTTPS at a proxy, so Django sees plain HTTP. These make allauth send Google
# an https:// callback URL (otherwise: redirect_uri_mismatch).
ACCOUNT_DEFAULT_HTTP_PROTOCOL = env("OAUTH_PROTOCOL", default="https")  # noqa: F405
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# WhiteNoise serves the collected static files straight from Django (no separate web server needed).
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405

# Hashed static file names let browsers cache assets safely. Requires `collectstatic` to have run.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# With HTTPS_ONLY=True: redirect http -> https and tell browsers to stick to https (1 hour to start; raise once stable).
SECURE_SSL_REDIRECT = HTTPS_ONLY
SECURE_HSTS_SECONDS = 3600 if HTTPS_ONLY else 0
