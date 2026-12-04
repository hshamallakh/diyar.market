from allauth.mfa.utils import is_mfa_enabled
from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .middleware import PENDING


@receiver(user_logged_in)
def require_sms_code(sender, request, user, **kwargs):
    if request is None or not getattr(user, "sms_login_possible", False):
        return               # not chosen, or texting not possible now: the emailed code is used instead (adapter)
    if is_mfa_enabled(user):
        return
    request.session[PENDING] = True
    from .sms2fa import send_code
    ok, err = send_code(request, "sms2fa_login", user.phone)
    request.session["sms2fa_err"] = "" if ok else err
