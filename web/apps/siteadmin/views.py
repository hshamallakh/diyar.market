import io
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.mail import send_mail
from django.core.management import call_command
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.core import rates
from apps.listings.models import Enquiry
from apps.properties.models import Document, Payment, Property

from . import sms
from .forms import EmailForm, GeneralForm, SMSForm
from .models import SiteSettings

SECTIONS = [("overview", "📊", _("Overview")), ("general", "⚙", _("Site")), ("email", "✉", _("Email")), ("sms", "📱", _("SMS")), ("app", "📲", _("Android app")),
            ("users", "👥", _("Users")), ("listings", "🏷", _("Listings")), ("verifications", "🪪", _("Seller verification")),
            ("solicitors", "⚖", _("Solicitors")), ("appearance", "🎨", _("Appearance")), ("zones", "🗺", _("Map zones")), ("guide", "🏗", _("Developers guide")),
            ("feedback", "💬", _("Feedback")), ("jobs", "⏱", _("Jobs & rates"))]


def _render(request, section, **ctx):
    return render(request, f"siteadmin/{section}.html", {"section": section, "conf": SiteSettings.get(),
                                                         "sections": [(k, i, _(str(v))) for k, i, v in SECTIONS], **ctx})


@staff_member_required(login_url="account_login")
def overview(request):
    month = timezone.now() - timedelta(days=30)
    stats = {"users": User.objects.count(), "active30": User.objects.filter(last_login__gte=month).count(),
             "new30": User.objects.filter(date_joined__gte=month).count(), "suspended": User.objects.filter(is_active=False).count(),
             "properties": Property.objects.count(), "payments": Payment.objects.count(), "files": Document.objects.count(),
             "listed": Property.objects.filter(is_listed=True).count(), "enquiries": Enquiry.objects.count()}
    return _render(request, "overview", stats=stats, rate=rates.latest(), version=settings.APP_VERSION)


@staff_member_required(login_url="account_login")
def general(request):
    form = GeneralForm(request.POST or None, instance=SiteSettings.get())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Site settings saved."))
        return redirect("siteadmin:general")
    return _render(request, "general", form=form)


@staff_member_required(login_url="account_login")
@require_POST
def toggle_pause(request):
    s = SiteSettings.get()
    s.site_paused = not s.site_paused
    s.save()
    messages.success(request, _("The website is paused. Only admins can use it.") if s.site_paused else _("The website is live again."))
    return redirect(request.POST.get("next") or "siteadmin:overview")


@staff_member_required(login_url="account_login")
def email(request):
    form = EmailForm(request.POST or None, instance=SiteSettings.get())
    if request.method == "POST":
        if request.POST.get("test"):
            to = request.POST.get("test_to") or request.user.email
            try:
                send_mail(_("Test email from %(s)s") % {"s": SiteSettings.get().site_name},
                          _("If you can read this, email sending works."), None, [to], fail_silently=False)
                messages.success(request, _("Test email sent to %(to)s.") % {"to": to})
            except Exception as e:  # noqa: BLE001
                messages.error(request, _("Sending failed: %(e)s") % {"e": e})
            return redirect("siteadmin:email")
        if form.is_valid():
            form.save()
            messages.success(request, _("Email settings saved. Send a test email to check them."))
            return redirect("siteadmin:email")
    return _render(request, "email", form=form, env_host=getattr(settings, "EMAIL_HOST", ""))


@staff_member_required(login_url="account_login")
def sms_settings(request):
    form = SMSForm(request.POST or None, instance=SiteSettings.get())
    if request.method == "POST":
        if request.POST.get("test"):
            to = request.POST.get("test_to") or request.user.phone
            try:
                res = sms.send(to, _("Test message from %(s)s.") % {"s": SiteSettings.get().site_name})
                messages.success(request, _("Test SMS sent to %(to)s. Device replied: %(r)s") % {"to": to, "r": res})
            except sms.SMSError as e:
                messages.error(request, _("Sending failed: %(e)s") % {"e": e})
            return redirect("siteadmin:sms")
        if form.is_valid():
            form.save()
            messages.success(request, _("SMS settings saved. Send a test message to check them."))
            return redirect("siteadmin:sms")
    return _render(request, "sms", form=form)


@staff_member_required(login_url="account_login")
def app_settings(request):
    from .forms import AppForm
    form = AppForm(request.POST or None, instance=SiteSettings.get())
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Android app settings saved."))
        return redirect("siteadmin:app")
    return _render(request, "app", form=form, site_url=settings.SITE_URL.rstrip("/"))


@staff_member_required(login_url="account_login")
def users(request):
    q = request.GET.get("q", "").strip()
    st = request.GET.get("status", "")
    qs = User.objects.annotate(nprops=Count("properties", distinct=True)).order_by("-date_joined")
    if q:
        qs = qs.filter(Q(email__icontains=q) | Q(full_name__icontains=q) | Q(phone__icontains=q))
    if st == "suspended":
        qs = qs.filter(is_active=False)
    elif st == "staff":
        qs = qs.filter(is_staff=True)
    from allauth.account.models import EmailAddress
    from allauth.mfa.models import Authenticator
    verified = set(EmailAddress.objects.filter(verified=True).values_list("user_id", flat=True))
    mfa = set(Authenticator.objects.values_list("user_id", flat=True))
    rows = list(qs[:300])
    for u in rows:
        u.v, u.mfa = u.pk in verified, u.pk in mfa
    return _render(request, "users", rows=rows, q=q, st=st)


@staff_member_required(login_url="account_login")
@require_POST
def user_action(request, pk):
    u = get_object_or_404(User, pk=pk)
    a = request.POST.get("action")
    if u == request.user and a in ("suspend", "unstaff", "delete"):
        messages.error(request, _("You can't do that to your own account."))
        return redirect("siteadmin:users")
    if a == "suspend":
        u.is_active = False
        u.save(update_fields=["is_active"])
        from django.contrib.sessions.models import Session
        for s in Session.objects.filter(expire_date__gte=timezone.now()):
            if s.get_decoded().get("_auth_user_id") == str(u.pk):
                s.delete()
        messages.success(request, _("%(u)s is suspended and signed out.") % {"u": u.email})
    elif a == "activate":
        u.is_active = True
        u.save(update_fields=["is_active"])
        messages.success(request, _("%(u)s can sign in again.") % {"u": u.email})
    elif a in ("staff", "unstaff"):
        u.is_staff = a == "staff"
        u.save(update_fields=["is_staff"])
        messages.success(request, _("Admin access updated for %(u)s.") % {"u": u.email})
    elif a == "reset2fa":
        from allauth.mfa.models import Authenticator
        Authenticator.objects.filter(user=u).delete()
        u.sms_2fa = False
        u.save(update_fields=["sms_2fa"])
        messages.success(request, _("Two-factor methods removed for %(u)s. They will get an email code at sign-in.") % {"u": u.email})
    elif a == "verify":
        from allauth.account.models import EmailAddress
        EmailAddress.objects.update_or_create(user=u, email=u.email, defaults={"verified": True, "primary": True})
        messages.success(request, _("Email marked as verified for %(u)s.") % {"u": u.email})
    return redirect(request.POST.get("next") or "siteadmin:users")


@staff_member_required(login_url="account_login")
def jobs(request):
    out = None
    if request.method == "POST":
        buf = io.StringIO()
        job = request.POST.get("job")
        try:
            if job == "rates":
                call_command("fetch_rates", stdout=buf, stderr=buf)
            elif job == "remind_dry":
                call_command("send_reminders", "--dry-run", stdout=buf, stderr=buf)
            elif job == "nearby_clear":
                from apps.core.models import NearbyCache
                buf.write(f"Removed {NearbyCache.objects.all().delete()[0]} saved nearby searches.")
            elif job == "remind":
                call_command("send_reminders", stdout=buf, stderr=buf)
        except Exception as e:  # noqa: BLE001
            buf.write(f"\nError: {e}")
        out = buf.getvalue() or _("Done.")
    return _render(request, "jobs", out=out, rate=rates.latest())


# ---------------------------------------------------------------- Sell module: verifications & listings
@staff_member_required(login_url="account_login")
def verifications(request):
    from apps.listings.models import SellerVerification
    from . import notify
    if request.method == "POST":
        v = get_object_or_404(SellerVerification, pk=request.POST.get("id"))
        act, note = request.POST.get("action"), request.POST.get("note", "").strip()
        if act in ("verify", "reject"):
            v.status, v.note, v.reviewed, v.reviewed_by = ("verified" if act == "verify" else "rejected"), note, timezone.now(), request.user
            v.save()
            if act == "verify":
                notify.to_user(v.user, lambda: (_("You're verified as a seller"),
                               _("Good news — your identity is verified. You can now request your properties to be listed for sale.")), path="/app/")
            else:
                notify.to_user(v.user, lambda: (_("Seller verification: more information needed"), note or _("Please check your details.")),
                               path="/me/verify/")
            messages.success(request, _("Saved."))
        return redirect(request.get_full_path())
    st = request.GET.get("status", "pending")
    qs = SellerVerification.objects.select_related("user", "reviewed_by").order_by("-submitted")
    if st:
        qs = qs.filter(status=st)
    return _render(request, "verifications", rows=qs[:200], st=st,
                   pending=SellerVerification.objects.filter(status="pending").count())


@staff_member_required(login_url="account_login")
def listings(request):
    from apps.listings.readiness import checklist
    from apps.listings.valuation import valuate
    from . import notify
    if request.method == "POST":
        p = get_object_or_404(Property, pk=request.POST.get("id"))
        act, note = request.POST.get("action"), request.POST.get("note", "").strip()
        seller = getattr(p.owner, "seller", None)
        if act == "approve" and not (seller and seller.is_verified):
            messages.error(request, _("Verify the seller first (Seller verification)."))
            return redirect(request.get_full_path())
        if act == "approve":
            p.listing_status, p.listing_note = "approved", note
            p.over_allowed = bool(request.POST.get("over_allowed"))
            p.save(update_fields=["listing_status", "listing_note", "over_allowed"])
            notify.to_user(p.owner, lambda: (_("Your listing is approved: %(p)s") % {"p": p.display_name},
                           (note + "\n\n" if note else "") + _("You can now show it on the For sale page from the property's Sell / listing tab.")),
                           path=f"/app/p/{p.pk}/listing/")
        elif act in ("reject", "unlist"):
            p.listing_status, p.listing_note, p.is_listed = "rejected", note, False
            p.save(update_fields=["listing_status", "listing_note", "is_listed"])
            notify.to_user(p.owner, lambda: (_("Your listing needs changes: %(p)s") % {"p": p.display_name}, note or ""),
                           path=f"/app/p/{p.pk}/listing/")
        elif act == "feature":
            p.featured_until = timezone.localdate() + timedelta(days=SiteSettings.get().featured_days or 14)
            p.save(update_fields=["featured_until"])
        elif act == "unfeature":
            p.featured_until = None
            p.save(update_fields=["featured_until"])
        elif act == "over":
            p.over_allowed = not p.over_allowed
            p.save(update_fields=["over_allowed"])
        messages.success(request, _("Saved."))
        return redirect(request.get_full_path())
    st = request.GET.get("status", "requested")
    qs = Property.objects.exclude(listing_status="draft").select_related("owner").prefetch_related("units", "payments", "documents")
    if st:
        qs = qs.filter(listing_status=st)
    rows = list(qs.order_by("-listing_requested_at")[:200])
    for p in rows:
        p.chk, p.v = checklist(p), valuate(p)
        p.seller = getattr(p.owner, "seller", None)
    return _render(request, "listings", rows=rows, st=st,
                   pending=Property.objects.filter(listing_status="requested").count())


@staff_member_required(login_url="account_login")
def solicitors(request):
    from apps.legal.models import LegalRequest, Review, Solicitor
    if request.method == "POST":
        if request.POST.get("toggle"):
            s = get_object_or_404(Solicitor, pk=request.POST["toggle"])
            s.approved = not s.approved
            s.save(update_fields=["approved"])
        elif request.POST.get("review"):
            r = get_object_or_404(Review, pk=request.POST["review"])
            r.approved = not r.approved
            r.save(update_fields=["approved"])
        messages.success(request, _("Saved."))
        return redirect(request.get_full_path())
    return _render(request, "solicitors", sols=Solicitor.objects.all(), reqs=LegalRequest.objects.select_related("user", "solicitor")[:100],
                   reviews=Review.objects.select_related("user", "solicitor")[:100])


@staff_member_required(login_url="account_login")
def guide(request):
    from apps.guide.models import Developer
    return _render(request, "guide", devs=Developer.objects.prefetch_related("projects"))


@staff_member_required(login_url="account_login")
def appearance(request):
    from .forms import AppearanceForm
    from .models import SiteImage
    from .forms import CertificateForm
    from .models import Certificate
    form = AppearanceForm(request.POST or None, instance=SiteSettings.get())
    cform = CertificateForm(prefix="c")
    if request.method == "POST" and request.POST.get("cert_delete"):
        c = get_object_or_404(Certificate, pk=request.POST["cert_delete"])
        if c.badge:
            c.badge.delete(save=False)
        c.delete()
        messages.success(request, _("Removed."))
        return redirect("siteadmin:appearance")
    if request.method == "POST" and request.POST.get("cert_add"):
        from apps.core.security import upload_problem
        cform = CertificateForm(request.POST, request.FILES, prefix="c")
        bad = request.FILES.get("c-badge") and upload_problem(request.FILES["c-badge"], images_only=True, max_mb=3)
        if cform.is_valid() and not bad:
            cform.save()
            messages.success(request, _("Certificate added — it shows on the home page while it is valid."))
            return redirect("siteadmin:appearance")
        if bad:
            messages.error(request, _("Please choose a badge picture (PNG, JPG or WebP) up to 3 MB."))
    if request.method == "POST" and not request.POST.get("cert_add"):
        if request.POST.get("delete_image"):
            img = get_object_or_404(SiteImage, pk=request.POST["delete_image"])
            img.file.delete(save=False)
            if img.original:
                img.original.delete(save=False)
            img.delete()
            from django.core.cache import cache
            cache.delete("pms-site-images")
            return redirect("siteadmin:appearance")
        if request.FILES.get("image"):
            import json

            from apps.core.security import upload_problem

            from . import photos
            f = request.FILES["image"]
            if upload_problem(f, images_only=True, max_mb=20):
                messages.error(request, _("Please choose a picture (JPG, PNG or WebP) up to 20 MB."))
                return redirect("siteadmin:appearance")
            try:
                crop = json.loads(request.POST.get("crop") or "null")
                photos.store_upload(request.POST.get("slot", "hero"), f, crop if isinstance(crop, dict) else None,
                                    request.POST.get("caption", ""))
                messages.success(request, _("Photo added."))
            except (ValueError, photos.PhotoError) as e:
                messages.error(request, _("Could not use that photo: %(err)s") % {"err": e})
            return redirect("siteadmin:appearance")
        if form.is_valid():
            form.save()
            messages.success(request, _("Appearance saved."))
            return redirect("siteadmin:appearance")
    aspects = {k: round(SiteImage.ASPECTS.get(k, SiteImage.DEFAULT_ASPECT), 4) for k, _l in SiteImage.SLOTS}
    return _render(request, "appearance", form=form, images=SiteImage.objects.all(), slots=SiteImage.SLOTS, aspects=aspects,
                   cform=cform, certificates=Certificate.objects.all(),
                   has_pexels=bool(SiteSettings.get().pexels_key_enc))


# ---- v3.8 real photos (Wikimedia Commons, free licences) ----
@staff_member_required(login_url="account_login")
def photo_search(request):
    from django.http import JsonResponse

    from . import photos
    slot, q = request.GET.get("slot", "hero"), request.GET.get("q", "").strip()
    try:
        source = "pexels" if request.GET.get("source") == "pexels" else "commons"
        if source == "pexels":
            items = photos.pexels_search(q) if q else photos.suggestions(slot, "pexels")
        else:
            items = photos.search(q, limit=30) if q else photos.suggestions(slot)
    except Exception as e:  # noqa: BLE001
        return JsonResponse({"error": str(e)[:200]}, status=502)
    return JsonResponse({"items": [{k: c[k] for k in ("title", "thumb", "license", "credit", "page", "width", "height")} for c in items]})


@staff_member_required(login_url="account_login")
def photo_pick(request):
    from . import photos
    if request.method == "POST":
        try:
            img = photos.save(request.POST.get("slot", ""), request.POST.get("title", ""))
            messages.success(request, _("Photo added: %(name)s") % {"name": img.caption})
        except Exception as e:  # noqa: BLE001
            messages.error(request, _("Could not add that photo: %(err)s") % {"err": str(e)[:200]})
    return redirect("siteadmin:appearance")


@staff_member_required(login_url="account_login")
def photo_fill(request):
    """Fill every empty place in the background (takes a minute or two)."""
    if request.method == "POST":
        import threading

        from django.core.cache import cache

        from . import photos
        if cache.add("pms-photo-fill", 1, 300):
            def run():
                from django.db import connection
                try:
                    photos.fill(replace=bool(request.POST.get("replace")), log=lambda *_: None,
                                source="pexels" if request.POST.get("source") == "pexels" else "commons")
                finally:
                    cache.delete("pms-photo-fill")
                    connection.close()
            threading.Thread(target=run, daemon=True).start()
        messages.success(request, _("Downloading photos in the background — refresh this page in a minute or two."))
    return redirect("siteadmin:appearance")


@staff_member_required(login_url="account_login")
def email_preview(request):
    """Show the admin what the site's emails look like."""
    from datetime import date, timedelta

    from django.http import HttpResponse
    from django.template.loader import render_to_string

    from .emailstyle import from_text, shell
    kind = request.GET.get("kind", "reminder")
    name = SiteSettings.get().site_name
    if kind == "code":
        html = from_text(f"Your {name} sign-in code", "Your sign-in code is below. Enter it in your open browser window.\n\n483 920\n\n"
                         "The code expires in 10 minutes. You can ignore this email if you did not try to sign in.")
    elif kind == "message":
        html = from_text("Your listing was approved", "Good news — your listing “Ground-floor chalet with garden” is now visible to buyers.\n\n"
                         f"See it here: {settings.SITE_URL}/listings/")
    else:
        class P:  # sample rows only
            def __init__(self, n): self.display_name = n
        t = date.today()
        ctx = {"user": request.user, "site": settings.SITE_URL, "app": name,
               "over": [{"prop": P("Chalet G-14, North Coast"), "kind": "payment", "title": "Installment", "date": t - timedelta(days=4), "amount_text": "E£245,000"}],
               "soon": [{"prop": P("Townhouse T-9, Sheikh Zayed"), "kind": "payment", "title": "Installment", "date": t + timedelta(days=6), "amount_text": "E£310,000"},
                        {"prop": P("Studio 1104, New Capital"), "kind": "maintenance", "title": "Maintenance & Services", "date": t + timedelta(days=12), "amount_text": "E£18,500"}]}
        html = shell("1 overdue and 2 upcoming payments", render_to_string("emails/reminder.html", ctx), site_name=name)
    return HttpResponse(html)


@staff_member_required(login_url="account_login")
@require_POST
def google_test(request):
    """Try the saved Google key with one real search (hospitals around central Cairo) and say what happened."""
    from apps.core import nearby as nb
    conf = SiteSettings.get()
    if not conf.google_key_enc:
        messages.error(request, _("Save a Google API key first."))
    else:
        try:
            n = len(nb.google(30.0444, 31.2357, "hospitals", 3000, conf.google_key))
            messages.success(request, _("Google Places works: %(n)s hospitals found near central Cairo.") % {"n": n})
            if conf.nearby_provider != "google":
                messages.warning(request, _("Now choose “Google Places” under “nearby places come from” and save."))
        except Exception as e:  # noqa: BLE001
            messages.error(request, _("Google refused the request: %(e)s") % {"e": str(e)[:300]})
    return redirect("siteadmin:general")


# ---------------------------------------------------------------- map zones (governorates and city districts)
@staff_member_required(login_url="account_login")
def zones(request):
    from apps.listings.models import MapZone
    govs = list(MapZone.objects.filter(level="gov").order_by("en").values_list("en", "ar"))
    return _render(request, "zones", govs=govs, n=MapZone.objects.count(),
                   n_changed=sum(1 for z in MapZone.objects.all() if z.changed or z.custom),
                   n_hidden=MapZone.objects.filter(hidden=True).count())


@staff_member_required(login_url="account_login")
def zones_data(request):
    """Every zone, hidden ones included, for the editor."""
    from django.http import JsonResponse

    from apps.listings.models import MapZone
    feats = []
    for z in MapZone.objects.all():
        f = z.feature()
        f["properties"].update(level=z.level, hidden=z.hidden, custom=z.custom, changed=z.changed,
                               updated=z.updated.strftime("%d %b %Y %H:%M"), by=z.updated_by)
        feats.append(f)
    return JsonResponse({"type": "FeatureCollection", "features": feats}, json_dumps_params={"ensure_ascii": False})


@staff_member_required(login_url="account_login")
@require_POST
def zone_save(request):
    """Save one zone from the editor: new shape and names, hide/show, reset to the official shape, delete or add."""
    import json

    from django.http import JsonResponse

    from apps.listings.models import MapZone
    from apps.listings.zones import clean_geometry, forget
    try:
        d = json.loads(request.body.decode() or "{}")
    except ValueError:
        return JsonResponse({"ok": False, "error": _("Bad request.")}, status=400)
    act = d.get("action", "save")
    z = MapZone.objects.filter(pk=d.get("id")).first() if d.get("id") else None
    if act != "add" and z is None:
        return JsonResponse({"ok": False, "error": _("That zone no longer exists.")}, status=404)
    if act == "delete":
        if not z.custom:
            return JsonResponse({"ok": False, "error": _("Official zones can be hidden, not deleted.")}, status=400)
        z.delete()
        forget()
        return JsonResponse({"ok": True, "deleted": True})
    if act == "reset":
        if z.custom:
            return JsonResponse({"ok": False, "error": _("This zone was added here, so it has no official shape.")}, status=400)
        z.geometry = z.original
    if act in ("save", "add"):
        en = (d.get("en") or "").strip()[:120]
        if not en:
            return JsonResponse({"ok": False, "error": _("Please give the zone an English name.")}, status=400)
        try:
            geom = clean_geometry(d.get("geometry"))
        except (ValueError, TypeError, KeyError, IndexError) as e:
            return JsonResponse({"ok": False, "error": _("The shape can't be saved: %(e)s.") % {"e": e}}, status=400)
        if z is None:
            z = MapZone(level="zone" if d.get("level") != "gov" else "gov", original=None)
        gov = MapZone.objects.filter(level="gov", en=d.get("gov_en", "")).first()
        z.en, z.ar, z.geometry, z.hidden = en, (d.get("ar") or "").strip()[:120], geom, bool(d.get("hidden"))
        if z.level == "zone":
            z.gov_en, z.gov_ar = (gov.en, gov.ar) if gov else (z.gov_en, z.gov_ar)
        else:
            z.gov_en, z.gov_ar = z.en, z.ar
    z.updated_by = request.user.email
    z.save()
    forget()
    f = z.feature()
    f["properties"].update(level=z.level, hidden=z.hidden, custom=z.custom, changed=z.changed,
                           updated=z.updated.strftime("%d %b %Y %H:%M"), by=z.updated_by)
    return JsonResponse({"ok": True, "feature": f})


@staff_member_required(login_url="account_login")
def photo_original(request, pk):
    """The full picture behind a site photo, for the crop tool."""
    from apps.core.security import serve

    from .models import SiteImage
    img = get_object_or_404(SiteImage, pk=pk)
    return serve(img.original if img.original else img.file)


@staff_member_required(login_url="account_login")
@require_POST
def photo_crop(request, pk):
    """Change which part of a site photo is shown."""
    import json

    from . import photos
    from .models import SiteImage
    img = get_object_or_404(SiteImage, pk=pk)
    try:
        crop = json.loads(request.POST.get("crop") or "null")
        if request.POST.get("reset"):
            crop = None
        photos.apply_crop(img, crop if isinstance(crop, dict) else None)
        messages.success(request, _("Crop saved."))
    except (ValueError, photos.PhotoError) as e:
        messages.error(request, _("Could not use that photo: %(err)s") % {"err": e})
    return redirect("siteadmin:appearance")
