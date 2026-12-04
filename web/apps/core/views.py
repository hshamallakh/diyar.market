from django.http import JsonResponse
from django.shortcuts import redirect, render

from apps.properties.models import Property


def landing(request):
    if request.user.is_authenticated and request.GET.get("home") != "1":
        return redirect("properties:dashboard")
    from apps.listings.valuation import valuate
    from apps.listings.views import public_qs
    listed = list(public_qs().select_related("owner").prefetch_related("units", "documents").order_by("-listed_at")[:6])
    for p in listed:
        p.v = valuate(p)
    from apps.properties.models import REGIONS
    from apps.siteadmin.models import SiteSettings
    conf = SiteSettings.get()
    tpl = "core/landing_aqar.html" if conf.skin == "aqar" else "core/landing_showcase.html" if conf.layout == "showcase" else "core/landing.html"
    deal = max((p for p in listed if p.v["discount"]), key=lambda p: p.v["discount_pct"], default=None)
    try:
        from apps.guide.models import Developer
        devs = list(Developer.objects.order_by("order", "name").values_list("name", flat=True)[:14])
    except Exception:  # noqa: BLE001
        devs = []
    try:
        from apps.guide.models import Project
        stats = {"listings": public_qs().count(), "devs": Developer.objects.count(), "projects": Project.objects.count()}
    except Exception:  # noqa: BLE001
        stats = None
    pts = []
    if "map" not in (conf.home_hidden or []):
        from apps.listings.views import map_points
        pts = map_points()
    from django.conf import settings as _s

    from apps.siteadmin.models import Certificate
    certs = [c for c in Certificate.objects.all() if c.valid] if "trust" not in (conf.home_hidden or []) else []
    return render(request, tpl, {"certificates": certs, "https": str(getattr(_s, "SITE_URL", "")).startswith("https"),
                  "listed": listed, "map_points": pts, "featured": listed[0] if listed else None, "deal": deal, "devs": devs, "stats": stats,
                  "kinds": ["Apartment", "Villa", "Townhouse", "Chalet", "Penthouse", "Duplex"],
                  "gallery": ["villa", "apartments", "interior", "alexandria", "luxor"], "regions": [(k, l) for k, l in REGIONS if k],
                  "region_keys": ["north_coast", "red_sea", "new_capital", "east_cairo", "west_cairo", "sokhna", "alexandria", "upper_egypt"]})


def set_view(request, mode):
    """Switch between the phone layout (m) and the full layout (d)."""
    from django.utils.http import url_has_allowed_host_and_scheme

    from .middleware import COOKIE
    nxt = request.GET.get("next") or "/"
    if not url_has_allowed_host_and_scheme(nxt, {request.get_host()}):
        nxt = "/"
    resp = redirect(nxt)
    if mode in ("m", "d"):
        resp.set_cookie(COOKIE, mode, max_age=365 * 86400, samesite="Lax")
    return resp


def menu(request):
    from django.contrib.auth.views import redirect_to_login
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    return render(request, "core/menu_m.html")


def site_image(request, pk):
    from django.http import FileResponse
    from django.shortcuts import get_object_or_404

    from apps.siteadmin.models import SiteImage
    img = get_object_or_404(SiteImage, pk=pk)
    from .security import serve
    return serve(img.file, public=True)


def badge(request, pk):
    from django.shortcuts import get_object_or_404

    from apps.siteadmin.models import Certificate

    from .security import serve
    c = get_object_or_404(Certificate, pk=pk)
    if not c.badge:
        from django.http import Http404
        raise Http404
    return serve(c.badge, public=True)


def credits(request):
    from apps.siteadmin.models import SiteImage
    return render(request, "core/credits.html", {"images": SiteImage.objects.exclude(credit="", caption="")})


def health(request):
    return JsonResponse({"ok": True})


def assetlinks(request):
    """/.well-known/assetlinks.json — proves the Android app belongs to this site, so links open in the app."""
    from apps.siteadmin.models import SiteSettings
    conf = SiteSettings.get()
    prints = [ln.strip().upper() for ln in (conf.app_cert_sha256 or "").splitlines() if ln.strip()]
    data = []
    if conf.app_package and prints:
        data = [{"relation": ["delegate_permission/common.handle_all_urls", "delegate_permission/common.get_login_creds"],
                 "target": {"namespace": "android_app", "package_name": conf.app_package, "sha256_cert_fingerprints": prints}}]
    r = JsonResponse(data, safe=False)
    r["Cache-Control"] = "public, max-age=3600"
    return r


def privacy(request):
    from apps.siteadmin.models import SiteSettings
    conf = SiteSettings.get()
    return render(request, "core/privacy.html", {"policy": conf.privacy_policy.strip(), "conf": conf})


def delete_info(request):
    """Public page that explains how to delete an account and its data (Google Play asks for one)."""
    from apps.siteadmin.models import SiteSettings
    return render(request, "core/delete_info.html", {"conf": SiteSettings.get()})
