from datetime import date

from allauth.mfa.utils import is_mfa_enabled
from apps.core.security import safe_redirect, throttled
from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.properties.models import BankAccount, Document, Property

from apps.siteadmin.models import SiteSettings

from . import dataio, sms2fa
from .forms import DeleteAccountForm, ImportForm, NotificationsForm, PreferencesForm, ProfileForm, SecurityForm

SECTIONS = [("profile", _("Profile")), ("preferences", _("Preferences")), ("notifications", _("Notifications")),
            ("security", _("Security")), ("verify", _("Seller verification")), ("accounts", _("Bank accounts")),
            ("data", _("Your data"))]


def _render(request, section, **ctx):
    return render(request, f"accounts/{section}.html", {"section": section, "sections": [(k, _(str(v))) for k, v in SECTIONS], **ctx})


def _simple(form_cls, section, msg):
    @login_required
    def view(request):
        form = form_cls(request.POST or None, instance=request.user)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, _(msg))
            return redirect(f"accounts:{section}")
        extra = {}
        if section == "notifications":
            extra["sms_ready"] = SiteSettings.get().sms_ready
        return _render(request, section, form=form, **extra)
    return view


profile = _simple(ProfileForm, "profile", "Profile saved.")
preferences = _simple(PreferencesForm, "preferences", "Preferences saved.")
notifications = _simple(NotificationsForm, "notifications", "Notification settings saved.")


@login_required
def security(request):
    u, conf = request.user, SiteSettings.get()
    form = SecurityForm(request.POST if request.POST.get("action") == "method" else None, user=u, sms_ready=conf.sms_ready)
    act = request.POST.get("action")
    if act == "method" and form.is_valid():
        form.save()
        messages.success(request, _("Security settings saved."))
        return redirect("accounts:security")
    if act == "phone_send":
        number = request.POST.get("phone", "").strip() or u.phone
        if number and number != u.phone:
            u.phone = number[:40]
            u.save(update_fields=["phone"])
        if throttled(request, "sms_phone", 5, 3600) or throttled(request, "sms_day", 15, 86400):
            ok, err = False, _("Too many text messages requested. Please try again later.")
        else:
            ok, err = sms2fa.send_code(request, "sms_phone", u.phone) if u.phone else (False, _("Please add your mobile number first."))
        messages.success(request, _("We texted a code to %(n)s.") % {"n": sms2fa.mask(u.phone)}) if ok else messages.error(request, err)
        return redirect("accounts:security")
    if act == "phone_check":
        ok, res = sms2fa.check_code(request, "sms_phone", request.POST.get("code"))
        if ok:
            u.phone_verified = res
            u.save(update_fields=["phone_verified"])
            messages.success(request, _("Mobile number verified."))
        else:
            messages.error(request, res)
        return redirect("accounts:security")
    return _render(request, "security", form=form, mfa_on=is_mfa_enabled(u), sms_ready=conf.sms_ready,
                   code_sent=bool(request.session.get("sms_phone")))


@login_required
def sms_verify(request):
    from .middleware import PENDING
    if not request.session.get(PENDING):
        return redirect("properties:dashboard")
    u = request.user
    if request.method == "POST":
        if request.POST.get("resend"):
            if throttled(request, "sms_login", 6, 3600) or throttled(request, "sms_day", 15, 86400):
                ok, err = False, _("Too many text messages requested. Please try again later.")
            else:
                ok, err = sms2fa.send_code(request, "sms2fa_login", u.phone)
            request.session["sms2fa_err"] = "" if ok else err
            if not ok:
                messages.error(request, err)
        elif request.POST.get("by_email"):
            ok, err = sms2fa.send_code_email(request, "sms2fa_login", u)
            if ok:
                request.session["sms2fa_by_email"] = True
                messages.success(request, _("We emailed a code to %(e)s.") % {"e": u.email})
            else:
                messages.error(request, err)
        else:
            ok, res = sms2fa.check_code(request, "sms2fa_login", request.POST.get("code"))
            if ok:
                del request.session[PENDING]
                request.session.pop("sms2fa_by_email", None)
                return safe_redirect(request, request.GET.get("next"))
            messages.error(request, res)
        return redirect("accounts:sms_verify")
    return render(request, "accounts/sms_verify.html", {"masked": sms2fa.mask(u.phone), "email": u.email, "send_err": request.session.get("sms2fa_err"),
                  "by_email": request.session.get("sms2fa_by_email"), "wait": sms2fa.seconds_to_resend(request, "sms2fa_login")})


@login_required
def verify(request):
    """Identity check before listing property for sale."""
    from django.utils import timezone

    from apps.listings.forms import VerificationForm
    from apps.listings.models import SellerVerification
    from apps.siteadmin import notify
    v = SellerVerification.objects.filter(user=request.user).first()
    form = None
    if v is None or v.status in ("none", "rejected") or request.GET.get("update"):
        form = VerificationForm(request.POST or None, request.FILES or None, instance=v)
        if request.method == "POST" and form.is_valid():
            v = form.save(commit=False)
            v.user, v.status, v.submitted = request.user, "pending", timezone.now()
            v.save()
            notify.to_admins(lambda: (_("Seller verification to review: %(u)s") % {"u": request.user.email},
                                      _("%(u)s sent their ID for seller verification.") % {"u": request.user.email}), path="/console/verifications/")
            messages.success(request, _("Thank you — we'll review your details and email you, usually within 2 working days."))
            return redirect("accounts:verify")
    return _render(request, "verify", v=v, form=form)


@login_required
def bank_accounts(request):
    if request.method == "POST":
        if request.POST.get("delete"):
            get_object_or_404(BankAccount, pk=request.POST["delete"], owner=request.user).delete()
        elif request.POST.get("name", "").strip():
            BankAccount.objects.create(owner=request.user, name=request.POST["name"].strip()[:80])
        return redirect("accounts:accounts")
    return _render(request, "accounts", items=BankAccount.objects.filter(owner=request.user))


@login_required
def data(request):
    form = ImportForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            payload, files = dataio.load_any(form.cleaned_data["file"])
            res = dataio.import_data(request.user, payload, files, replace=form.cleaned_data["replace"])
            messages.success(request, _("Imported %(p)s properties, %(n)s payments and %(d)s files.") %
                             {"p": res["properties"], "n": res["payments"], "d": res["documents"]})
            return redirect("properties:dashboard")
        except Exception as e:  # noqa: BLE001
            messages.error(request, _("That file could not be imported: %(e)s") % {"e": e})
    return _render(request, "data", form=form, delete_form=DeleteAccountForm(),
                   counts={"properties": Property.objects.filter(owner=request.user).count(),
                           "documents": Document.objects.filter(property__owner=request.user).count()})


@login_required
def export_zip(request):
    resp = HttpResponse(dataio.export_zip(request.user), content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="Diyar export {date.today()}.zip"'
    return resp


@login_required
def export_xlsx(request):
    resp = HttpResponse(dataio.export_xlsx(request.user),
                        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    resp["Content-Disposition"] = f'attachment; filename="Diyar {date.today()}.xlsx"'
    return resp


@login_required
@require_POST
def delete_account(request):
    form = DeleteAccountForm(request.POST)
    from apps.deals.models import Thread
    if Thread.objects.filter(buyer=request.user).exists() or Thread.objects.filter(property__owner=request.user).exists():
        messages.error(request, _("Your account has recorded conversations between buyers and owners. Those records have to be kept, "
                                  "so the account can't be deleted here — please contact us and we'll help."))
        return redirect("accounts:data")
    if form.is_valid() and form.cleaned_data["confirm"].strip().upper() == "DELETE":
        u = request.user
        for d in Document.objects.filter(property__owner=u):
            d.delete()
        logout(request)
        u.delete()
        messages.success(request, _("Your account and all its data have been deleted."))
        return redirect("core:landing")
    messages.error(request, _("Type DELETE to confirm."))
    return redirect("accounts:data")


@require_POST
def set_theme(request):
    t = request.POST.get("theme", "auto")
    if request.user.is_authenticated and t in ("auto", "light", "dark"):
        request.user.theme = t
        request.user.save(update_fields=["theme"])
    return HttpResponse(status=204)


@require_POST
def set_currency(request):
    c = request.POST.get("currency", "EGP")
    if request.user.is_authenticated and c in ("EGP", "GBP", "USD", "EUR"):
        request.user.currency = c
        request.user.save(update_fields=["currency"])
    return safe_redirect(request, request.POST.get("next"))


@require_POST
def set_language(request):
    lang = request.POST.get("language", "en")
    resp = safe_redirect(request, request.POST.get("next"), "/")
    if lang in ("en", "ar"):
        if request.user.is_authenticated:
            request.user.language = lang
            request.user.save(update_fields=["language"])
        from django.conf import settings
        resp.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang, max_age=365 * 86400, samesite="Lax")
    return resp


def _code_process(request):
    """The pending emailed sign-in code for this visitor (only the step that follows a correct password)."""
    from allauth.account.internal.flows.login_by_code import LoginCodeVerificationProcess
    from allauth.account.stages import LoginByCodeStage
    stage = getattr(request, "_login_stage", None)
    if stage is None or stage.key != LoginByCodeStage.key:
        return None
    process = LoginCodeVerificationProcess.resume(stage)
    if not process or process.state.get("initiated_by_user"):
        return None          # "email me a sign-in code" needs no password, so it never offers a text message
    return process


def sms_code_state(request):
    """What the "enter the code" page can offer: ("send", masked number) when the code can be texted,
    ("add", "") when texting works but this account has no mobile number yet, ("", "") otherwise."""
    process = _code_process(request)
    user = process.user if process else None
    if not user or not SiteSettings.get().sms_ready:
        return "", ""
    from apps.siteadmin.sms import normalise
    if len(normalise(user.phone or "").lstrip("+")) >= 7:
        return "send", sms2fa.mask(user.phone)
    return "add", ""


def sms_code_wait(request):
    """Seconds left before the code can be texted again (60 after each text)."""
    import time
    sent = request.session.get("code_sms_sent")
    return max(0, int(sms2fa.RESEND_GAP - (time.time() - sent))) if sent else 0


def sms_code_target(request):
    state, masked = sms_code_state(request)
    return masked if state == "send" else ""


def _code_by_sms(request):
    from apps.siteadmin import sms
    process = _code_process(request)
    user = process.user if process else None
    if request.method != "POST" or not user or not sms_code_target(request):
        return redirect("account_confirm_login_code")
    import time
    from apps.core.security import too_many
    wait = sms_code_wait(request)
    if wait:
        messages.info(request, _("Please wait %(s)s seconds before asking for another text message.") % {"s": wait})
        return redirect("account_confirm_login_code")
    if throttled(request, "code_sms", 3, 900, per_user=False) or too_many("code_sms:u", user.pk, 3, 900) or too_many("sms_day:u", user.pk, 15, 86400):
        messages.error(request, _("That's a few too many text messages. Please wait a little, or use the code in your email."))
        return redirect("account_confirm_login_code")
    try:
        sms.send(user.phone, _("%(code)s is your %(site)s sign-in code.") % {"code": process.code, "site": SiteSettings.get().site_name},
                 otp=process.code)
        request.session["code_sms_sent"] = time.time()          # the page shows "SMS sent to …" next to the button
    except sms.SMSError as e:
        messages.error(request, _("Sorry, the text message could not be sent (%(e)s). Please use the code in your email.") % {"e": e})
    return redirect("account_confirm_login_code")


def code_by_sms(request):
    from allauth.account.internal.decorators import login_stage_required
    from allauth.account.stages import LoginByCodeStage
    return login_stage_required(stage=LoginByCodeStage.key, redirect_urlname="account_login")(_code_by_sms)(request)
