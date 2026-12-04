import re

PHONE_UA = re.compile(r"iPhone|iPod|Android.+Mobile|Windows Phone|BlackBerry|BB10|Opera Mini|IEMobile|Mobile.+Firefox|webOS", re.I)
COOKIE = "pms_view"


class DeviceMiddleware:
    """Sets request.mobile: phones get the phone layout; tablets and computers the full one.
    The user can switch with the link in the footer (stored in a cookie)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        choice = request.COOKIES.get(COOKIE)
        if choice in ("m", "d"):
            request.mobile = choice == "m"
        else:
            request.mobile = bool(PHONE_UA.search(request.META.get("HTTP_USER_AGENT", "")))
        return self.get_response(request)


APP_UA = "DiyarApp/"


class AppSessionMiddleware:
    """The Android app identifies itself in its user agent ("DiyarApp/1.0"). Members sign in to the app once:
    their session there lasts SiteSettings.app_session_days (renewed weekly while they use it) instead of 12 hours.
    Signing out, changing the password or an admin suspending the account still ends it."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.in_app = APP_UA in request.META.get("HTTP_USER_AGENT", "")
        response = self.get_response(request)
        user = getattr(request, "user", None)
        if request.in_app and user is not None and user.is_authenticated and hasattr(request, "session"):
            import time
            now = int(time.time())
            if now - int(request.session.get("app_long", 0) or 0) > 7 * 86400:
                from apps.siteadmin.models import SiteSettings
                days = SiteSettings.get().app_session_days or 365
                request.session.set_expiry(days * 86400)
                request.session["app_long"] = now
        return response
