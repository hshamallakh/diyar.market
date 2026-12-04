from django.shortcuts import render

ALLOWED = ("/accounts/", "/static/", "/healthz", "/console/", "/admin/", "/i18n/", "/me/sms-verify/", "/.well-known/", "/privacy/", "/delete-account/", "/api/v1/auth/")


class SitePauseMiddleware:
    """While the site is paused, everyone except staff sees a maintenance page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from .models import SiteSettings
        s = SiteSettings.get()
        if s.site_paused and (not request.path.startswith(ALLOWED) or request.path.startswith("/accounts/signup")):
            user = getattr(request, "user", None)
            if not (user is not None and user.is_authenticated and user.is_staff):
                return render(request, "siteadmin/paused.html", {"conf": s}, status=503)
        return self.get_response(request)
