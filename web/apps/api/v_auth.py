"""Sign in to the app with a one-time code (email and/or SMS), plus an authenticator code if the member uses one."""
import hmac
import re
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.shortcuts import redirect
from django.utils import timezone, translation
from django.utils.translation import gettext as _

from apps.core.security import client_ip, throttled, too_many
from apps.siteadmin.models import SiteSettings

from .base import ApiError, api, body
from .models import AppCode, AppToken, WebLink, digest

EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _user(email):
    return get_user_model().objects.filter(email__iexact=email).first()


def _review(email):
    """The Google Play reviewer account (Site admin → Android app) signs in with a fixed code and gets nothing sent."""
    conf = SiteSettings.get()
    return bool(conf.app_review_email and conf.app_review_code and email.lower() == conf.app_review_email.lower())


def _send(email, user):
    """Send a fresh code; returns (channels, masked phone)."""
    if _review(email):
        AppCode.objects.filter(email__iexact=email, used=False).update(used=True)
        AppCode.objects.create(email=email.lower(), code=digest(SiteSettings.get().app_review_code))
        return ["email"], ""
    from django.core.mail import send_mail

    from apps.accounts.sms2fa import mask
    from apps.siteadmin import sms
    conf = SiteSettings.get()
    code = f"{secrets.randbelow(1000000):06d}"
    lang = (getattr(user, "language", "") or translation.get_language() or "en")
    channels, phone = [], ""
    by_sms = bool(user and user.phone_is_verified and conf.sms_ready)
    with translation.override(lang):
        text = _("%(code)s is your %(site)s code. It expires in 10 minutes.") % {"code": code, "site": conf.site_name}
        if by_sms:
            try:
                sms.send(user.phone, text, otp=code)
                channels.append("sms")
                phone = mask(user.phone)
            except sms.SMSError:
                by_sms = False
        if not (by_sms and user.sms_2fa):            # members who chose SMS sign-in get the code by SMS only
            subj = _("Your %(site)s sign-in code") % {"site": conf.site_name}
            send_mail(subj, text, None, [email], fail_silently=False)
            channels.append("email")
    AppCode.objects.filter(email__iexact=email, used=False).update(used=True)
    AppCode.objects.create(email=email.lower(), code=digest(code), via_sms=by_sms)
    return channels, phone


@api(methods=("POST",), auth=False)
def start(request):
    d = body(request)
    email = str(d.get("email", "")).strip().lower()
    if not EMAIL.match(email):
        raise ApiError(_("Please enter a valid email address."))
    if throttled(request, "app_code_ip", 10, 900, per_user=False) or too_many("app_code_em", email, 5, 900):
        raise ApiError(_("That's a few too many codes. Please wait a few minutes and try again."), 429)
    user = _user(email)
    if user is None and not SiteSettings.get().registration_open:
        raise ApiError(_("There is no account with this email address."), 404)
    if user is not None and not user.is_active:
        raise ApiError(_("This account is suspended. Please contact us."), 403)
    last = AppCode.objects.filter(email__iexact=email).order_by("-created").first()
    if last and timezone.now() - last.created < timedelta(seconds=30):
        raise ApiError(_("Just a moment — please wait a few seconds before asking for another code."), 429,
                       wait=30 - int((timezone.now() - last.created).total_seconds()))
    try:
        channels, phone = _send(email, user)
    except Exception as e:  # noqa: BLE001
        raise ApiError(_("The email could not be sent (%(e)s).") % {"e": e}, 502)
    return {"channels": channels, "phone": phone, "new_account": user is None, "wait": 60, "length": 6}


@api(methods=("POST",), auth=False)
def verify(request):
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator
    d = body(request)
    email = str(d.get("email", "")).strip().lower()
    code = re.sub(r"\D", "", str(d.get("code", "")))
    rec = AppCode.objects.filter(email__iexact=email, used=False).order_by("-created").first()
    if not rec or rec.expired:
        raise ApiError(_("That code has expired — no problem, just ask for a new one."), 400, expired=True)
    if not hmac.compare_digest(rec.code, digest(code)):
        AppCode.objects.filter(pk=rec.pk).update(tries=rec.tries + 1)
        raise ApiError(_("That code doesn't match — please check it and try again."))
    user = _user(email)
    if user is not None:
        totp = Authenticator.objects.filter(user=user, type=Authenticator.Type.TOTP).first()
        if totp:
            from allauth.mfa.totp.internal.auth import TOTP
            t = re.sub(r"\D", "", str(d.get("totp", "")))
            if not t:
                return {"need_totp": True}
            if throttled(request, "app_totp", 10, 900, per_user=False) or not TOTP(totp).validate_code(t):
                AppCode.objects.filter(pk=rec.pk).update(tries=rec.tries + 1)
                raise ApiError(_("The authenticator code is not right. Please try again."), 400, need_totp=True)
    AppCode.objects.filter(pk=rec.pk).update(used=True)
    if user is None:
        if not SiteSettings.get().registration_open:
            raise ApiError(_("There is no account with this email address."), 404)
        user = get_user_model().objects.create_user(email=email, password=None,
                                                    language=(translation.get_language() or "en")[:2])
    ea = EmailAddress.objects.filter(user=user, email__iexact=email).first()
    if ea is None:
        EmailAddress.objects.create(user=user, email=email, primary=not EmailAddress.objects.filter(user=user, primary=True).exists(),
                                    verified=not rec.via_sms)
    elif not rec.via_sms and not ea.verified:          # the emailed code proves the address
        ea.verified = True
        ea.save(update_fields=["verified"])
    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])
    from .v_me import me_data
    token = AppToken.issue(user, str(d.get("device", ""))[:120])
    return {"token": token, "me": me_data(user)}


@api(methods=("POST",))
def logout(request):
    if request.app_token:
        request.app_token.delete()
    return {"ok": True}


@api(methods=("POST",))
def web_link(request):
    """A one-time link that opens a website page in the app, already signed in (for screens the app doesn't have yet)."""
    path = str(body(request).get("path", "/")).strip() or "/"
    if not path.startswith("/") or path.startswith("//") or "\\" in path:
        raise ApiError("Bad path.")
    raw = secrets.token_urlsafe(24)
    WebLink.objects.filter(created__lt=timezone.now() - timedelta(minutes=10)).delete()
    WebLink.objects.create(user=request.user, key=digest(raw), path=path[:500])
    from .base import absolute
    return {"url": absolute(f"/api/v1/web/{raw}/")}


def web_enter(request, key):
    """Used by the app only: signs the in-app browser in as the token's member and opens the page."""
    from django.contrib.auth import login
    w = WebLink.objects.select_related("user").filter(key=digest(key)).first()
    if not w or timezone.now() - w.created > timedelta(minutes=2) or not w.user.is_active:
        return redirect("account_login")
    path = w.path
    w.delete()
    if not (request.user.is_authenticated and request.user.pk == w.user_id):
        login(request, w.user, backend="django.contrib.auth.backends.ModelBackend")
    request.session["app_long"] = 0          # AppSessionMiddleware sets the long app session on this response
    return redirect(path)
