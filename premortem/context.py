from django.conf import settings


def site(request):
    """Values every template needs: product name and whether Google sign-in is configured."""
    return {"SITE_NAME": settings.SITE_NAME, "google_enabled": settings.GOOGLE_ENABLED}
