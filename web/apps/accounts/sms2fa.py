"""One-time SMS codes (sign-in second step and phone verification). Codes live hashed in the session."""
import hashlib
import hmac
import secrets
import time

from django.conf import settings
from django.utils.translation import gettext as _

from apps.siteadmin import sms
from apps.siteadmin.models import SiteSettings

TTL, MAX_TRIES, RESEND_GAP = 600, 5, 60


def _h(code):
    return hmac.new(settings.SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def send_code(request, key, number):
    """Text a fresh 6-digit code to `number`; returns (ok, error message)."""
    st = request.session.get(key) or {}
    if st.get("sent") and time.time() - st["sent"] < RESEND_GAP:
        return False, _("Just a moment — please wait a few seconds before asking for another code.")
    code = f"{secrets.randbelow(1000000):06d}"
    try:
        sms.send(number, _("%(code)s is your %(site)s code. It expires in 10 minutes.") %
                 {"code": code, "site": SiteSettings.get().site_name}, otp=code)
    except sms.SMSError as e:
        return False, _("The text message could not be sent (%(e)s).") % {"e": e}
    request.session[key] = {"h": _h(code), "exp": time.time() + TTL, "tries": 0, "sent": time.time(), "to": sms.normalise(number)}
    return True, ""


def send_code_email(request, key, user):
    """Fallback when the text message doesn't arrive: same kind of code, by email."""
    from django.core.mail import send_mail
    st = request.session.get(key) or {}
    if st.get("sent") and time.time() - st["sent"] < RESEND_GAP:
        return False, _("Just a moment — please wait a few seconds before asking for another code.")
    code = f"{secrets.randbelow(1000000):06d}"
    site = SiteSettings.get().site_name
    try:
        from django.utils import translation
        with translation.override(getattr(user, "language", None) or translation.get_language()):
            subj = _("Your %(site)s sign-in code") % {"site": site}
            body = _("%(code)s is your %(site)s code. It expires in 10 minutes.") % {"code": code, "site": site}
        send_mail(subj, body, None, [user.email], fail_silently=False)
    except Exception as e:  # noqa: BLE001
        return False, _("The email could not be sent (%(e)s).") % {"e": e}
    request.session[key] = {"h": _h(code), "exp": time.time() + TTL, "tries": 0, "sent": time.time(), "to": st.get("to", "")}
    return True, ""


def seconds_to_resend(request, key):
    st = request.session.get(key) or {}
    return max(0, int(RESEND_GAP - (time.time() - st.get("sent", 0)))) if st.get("sent") else 0


def check_code(request, key, code):
    st = request.session.get(key)
    if not st or time.time() > st["exp"]:
        return False, _("That code has expired — no problem, just ask for a new one.")
    if st["tries"] >= MAX_TRIES:
        return False, _("That's a few too many tries. Please ask for a new code.")
    st["tries"] += 1
    request.session[key] = st
    import re
    if hmac.compare_digest(st["h"], _h(re.sub(r"\D", "", code or ""))):          # "123 456", "#123456" … all fine
        del request.session[key]
        return True, st["to"]
    return False, _("That code doesn't match — please check it and try again.")


def mask(number):
    n = sms.normalise(number)
    return n[:3] + "•" * max(0, len(n) - 6) + n[-3:] if len(n) > 6 else n
