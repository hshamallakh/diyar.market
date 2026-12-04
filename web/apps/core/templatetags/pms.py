from decimal import Decimal

from django import template
from django.utils.translation import gettext as _

from apps.core import rates

register = template.Library()


def _user_cur(context):
    req = context.get("request")
    u = getattr(req, "user", None)
    if u is not None and u.is_authenticated:
        return u.currency or "EGP", u
    return "EGP", None


@register.simple_tag(takes_context=True)
def money(context, amount, compact=False):
    """Format an E£ amount in the viewer's chosen display currency."""
    if amount is None or amount == "":
        return "—"
    cur, user = _user_cur(context)
    cache = context.render_context.setdefault("_pms_rate", {})
    if cur not in cache:
        cache[cur] = rates.egp_per(cur, user)
    v = Decimal(amount) / cache[cur]
    if compact:
        a = abs(v)
        s = f"{v / 1000000:.2f}".rstrip("0").rstrip(".") + "M" if a >= 1000000 else f"{round(v / 1000)}k" if a >= 1000 else f"{round(v)}"
        return f"{rates.SYMBOLS[cur]}{s}"
    return rates.fmt(v, cur)


@register.simple_tag(takes_context=True)
def money_alt(context, amount):
    """Secondary figure (only when the user asked to see other currencies):
    their main currency when viewing in E£, otherwise E£."""
    cur, user = _user_cur(context)
    if amount is None or user is None or not user.show_fx:
        return ""
    if cur == "EGP":
        alt = user.home_currency if user.home_currency != "EGP" else "GBP"
        return "≈ " + rates.fmt(Decimal(amount) / rates.egp_per(alt, user), alt)
    return "≈ " + rates.fmt(Decimal(amount), "EGP")


@register.filter
def cur_sym(code):
    return (rates.SYMBOLS.get(code or "GBP", "") or "").strip()


@register.simple_tag
def paid_home(payment):
    """The 'actual cost' of a payment in the currency it was paid with."""
    if payment.gbp_paid in (None, ""):
        return "—"
    return rates.fmt(payment.gbp_paid, payment.paid_currency or "GBP")


@register.filter
def egp(amount):
    return rates.fmt(amount, "EGP") if amount not in (None, "") else "—"


@register.filter
def gbp(amount):
    return rates.fmt(amount, "GBP") if amount not in (None, "") else "—"


@register.filter
def num(v):
    if v in (None, ""):
        return ""
    v = Decimal(v)
    return f"{v:,.2f}".rstrip("0").rstrip(".")


@register.filter
def pct(a, b):
    try:
        return round(Decimal(a) / Decimal(b) * 100) if b else 0
    except Exception:  # noqa: BLE001
        return 0


@register.filter
def tr(value):
    """Translate a stored English choice label (payment / document / unit types)."""
    return _(value) if value else value


STATUS = {"paid": ("✓", "Paid"), "partial": ("◐", "Part-paid"), "overdue": ("!", "Overdue"),
          "soon": ("◷", "Due soon"), "upcoming": ("○", "Upcoming"), "tbc": ("?", "Date TBC")}


@register.inclusion_tag("components/pill.html")
def pill(status):
    icon, label = STATUS.get(status, ("", status))
    return {"status": status, "icon": icon, "label": _(label)}


@register.filter
def region_short(code):
    from apps.properties.models import REGION_SHORT
    return REGION_SHORT.get(code, "")


ART = {"hero": "pyramids", "east_cairo": "villas", "new_capital": "capital", "capital": "capital", "west_cairo": "pyramids",
       "central_cairo": "nile", "cairo": "nile", "north_coast": "coast", "coast": "coast", "alexandria": "alexandria", "red_sea": "redsea",
       "sinai": "redsea", "sokhna": "sokhna", "delta": "nile", "upper_egypt": "luxor", "luxor": "luxor",
       "auth": "towers", "footer": "dusk", "villa": "poolvilla", "apartments": "towers", "interior": "interior", "dusk": "dusk"}


@register.simple_tag
def region_art(key):
    """URL of the admin's uploaded photo for this region (or the home page), else the built-in illustration."""
    from django.core.cache import cache
    from django.templatetags.static import static
    from django.urls import reverse
    imgs = cache.get("pms-site-images")
    if imgs is None:
        from apps.siteadmin.models import SiteImage
        imgs = {}
        try:
            for i in SiteImage.objects.order_by("-created"):
                imgs.setdefault(i.slot, reverse("core:site_image", args=[i.pk]))
        except Exception:  # noqa: BLE001
            pass
        cache.set("pms-site-images", imgs, 60)
    return imgs.get(key) or static(f"img/egypt/{ART.get(key, 'nile')}.svg")


@register.simple_tag(takes_context=True)
def sms_code_target(context):
    """Masked mobile number the emailed sign-in code can also be texted to ("" when not available)."""
    request = context.get("request")
    if request is None:
        return ""
    try:
        from apps.accounts.views import sms_code_target as f
        return f(request)
    except Exception:  # noqa: BLE001
        return ""


@register.simple_tag(takes_context=True)
def sms_code_wait(context):
    request = context.get("request")
    try:
        from apps.accounts.views import sms_code_wait as f
        return f(request) if request is not None else 0
    except Exception:  # noqa: BLE001
        return 0


@register.simple_tag(takes_context=True)
def sms_code_sent(context):
    request = context.get("request")
    return bool(request is not None and request.session.get("code_sms_sent"))


@register.simple_tag(takes_context=True)
def sms_code_state(context):
    """"send" / "add" / "" — see apps.accounts.views.sms_code_state."""
    request = context.get("request")
    try:
        from apps.accounts.views import sms_code_state as f
        return f(request)[0] if request is not None else ""
    except Exception:  # noqa: BLE001
        return ""


@register.filter
def call(func, arg):
    """{{ photo_url|call:doc }} — call a function passed in the context with one argument."""
    return func(arg)


# ---------------------------------------------------------------- line icons (crisp at any size, follow the text colour)
ICONS = {
    "camera": '<path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3z"/><circle cx="12" cy="13" r="3.5"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "file": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7z"/><path d="M14 2v5h5"/><path d="M16 13H8"/><path d="M16 17H8"/><path d="M10 9H8"/>',
    "card": '<rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20"/><path d="M6 15h4"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M20 21a8 8 0 0 0-16 0"/>',
    "pin": '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
    "bed": '<path d="M2 4v16"/><path d="M2 8h18a2 2 0 0 1 2 2v10"/><path d="M2 17h20"/><path d="M6 8v9"/>',
    "area": '<path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M21 8V5a2 2 0 0 0-2-2h-3"/><path d="M3 16v3a2 2 0 0 0 2 2h3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/>',
    "calendar": '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "logout": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
    "units": '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
}


@register.simple_tag
def icon(name, cls=""):
    from django.utils.safestring import mark_safe
    return mark_safe(f'<svg class="ic {cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
                     f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS.get(name, "")}</svg>')


@register.inclusion_tag("components/pie.html")
def pie(pct, label="", size="", tone="good"):
    """A small pie chart for a percentage (0–100)."""
    try:
        p = max(0, min(100, int(round(float(pct or 0)))))
    except (TypeError, ValueError):
        p = 0
    return {"p": p, "label": label, "size": size, "tone": tone}


@register.filter
def json_script_attr(value):
    """JSON for a data-… attribute (the template's escaping keeps it safe inside the attribute)."""
    import json
    return json.dumps(value, ensure_ascii=False, default=str)
