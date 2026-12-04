from django.conf import settings

from apps.accounts.models import CURRENCIES

from . import rates


def platform(request):
    user = getattr(request, "user", None)
    theme = user.theme if user is not None and user.is_authenticated else "auto"
    lt = None
    try:
        lt = rates.latest()
    except Exception:  # noqa: BLE001  (e.g. before migrations)
        pass
    from apps.siteadmin.models import SiteSettings
    conf = SiteSettings.get()
    fx = bool(user is not None and user.is_authenticated and user.show_fx)
    home_rate = None
    if fx and lt:
        home = user.home_currency if user.home_currency != "EGP" else "GBP"
        home_rate = {"sym": rates.SYMBOLS[home].strip(), "rate": rates.egp_per(home, user), "date": lt.date}
    unread = 0
    if getattr(request, "user", None) is not None and request.user.is_authenticated:
        try:
            from apps.deals.views import unread_count
            unread = unread_count(request.user)
        except Exception:  # noqa: BLE001
            unread = 0
    return {"UNREAD_MSGS": unread, "csp_nonce": getattr(request, "csp_nonce", ""), "APP_NAME": conf.site_name or settings.APP_NAME, "SITE_CONF": conf, "FX": fx, "MOBILE": getattr(request, "mobile", False), "HOME_RATE": home_rate, "APP_VERSION": settings.APP_VERSION, "PMS_MODULES": settings.PMS_MODULES,
            "THEME": theme, "LATEST_RATE": lt, "CURRENCIES": CURRENCIES}
