from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import render


class RequiredEnvMiddleware:
    """Block the app with a setup screen while required env vars are missing."""

    def __init__(self, get_response):
        self.get_response = get_response
        self.asset_prefixes = tuple(
            "/" + url.lstrip("/") for url in (settings.STATIC_URL, settings.MEDIA_URL) if url
        )

    def __call__(self, request):
        if request.path.startswith(self.asset_prefixes):
            return self.get_response(request)

        missing = [name for name in settings.REQUIRED_ENV_VARS if not getattr(settings, name, "")]
        if missing:
            return render(request, "core/config_warning.html", {"missing": missing})
        return self.get_response(request)


class StaffRequiredMiddleware:
    """Allow only staff accounts; anonymous users are handled by the login gate."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and not request.user.is_staff:
            return HttpResponseForbidden()
        return self.get_response(request)
