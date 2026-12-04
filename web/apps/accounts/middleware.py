from django.shortcuts import redirect
from django.utils import translation

PENDING = "sms2fa_pending"
OPEN_PATHS = ("/me/sms-verify/", "/accounts/logout/", "/static/", "/i18n/", "/healthz")


class UserLanguageMiddleware:
    """Signed-in users get the language saved on their profile."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and user.language:
            translation.activate(user.language)
            request.LANGUAGE_CODE = user.language
        return self.get_response(request)


class SMSSecondFactorMiddleware:
    """After the password, users with SMS sign-in must enter the texted code before using the site."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (user is not None and user.is_authenticated and request.session.get(PENDING)
                and not request.path.startswith(OPEN_PATHS)):
            return redirect("accounts:sms_verify")
        return self.get_response(request)
