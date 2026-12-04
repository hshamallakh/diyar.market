"""Exchange-rate helpers. Rates are stored as 'units of X per £1'; E£ is the base of all amounts."""
from decimal import Decimal

from .models import ExchangeRate

SYMBOLS = {"EGP": "E£ ", "GBP": "£", "USD": "$", "EUR": "€", "AED": "AED ", "SAR": "SAR "}
FALLBACK = {"GBP": Decimal("72.6"), "EUR": Decimal("1.15"), "USD": Decimal("1.33")}   # E£/£, €/£, $/£


def latest():
    return ExchangeRate.objects.filter(approx=False).order_by("-date").first()


def _cross(row, currency, lt, d=None):
    """Units of `currency` per £1 on that row (falls back to the monthly table, then the latest known cross rate)."""
    v = getattr(row, currency.lower(), None)
    if v:
        return Decimal(v), False
    if currency == "USD" and d is not None:
        from .fxhistory import GBP_USD
        m = GBP_USD.get(d.strftime("%Y-%m"))
        if m:
            return Decimal(str(m)), True
    v = getattr(lt, currency.lower(), None) if lt else None
    return (Decimal(v) if v else FALLBACK[currency]), True


def rate_on(d, currency="GBP"):
    """E£ per 1 unit of `currency` on (or just before) date d. Returns (rate, is_approx) or (None, False)."""
    if not d or currency == "EGP":
        return None, False
    r = ExchangeRate.objects.filter(date__lte=d).order_by("-date").first() or ExchangeRate.objects.order_by("date").first()
    if r is None:
        return None, False
    if currency == "GBP":
        return r.egp, r.approx
    per_gbp, approx = _cross(r, currency, latest(), d)
    return r.egp / per_gbp, r.approx or approx


def egp_per(currency, user=None):
    """How many E£ one unit of `currency` is worth today; the user's own rate wins for their main currency."""
    if currency == "EGP":
        return Decimal(1)
    if user is not None and getattr(user, "gbp_rate", None) and currency == getattr(user, "home_currency", "GBP"):
        return Decimal(user.gbp_rate)
    lt = latest()
    gbp = lt.egp if lt else FALLBACK["GBP"]
    if currency == "GBP":
        return gbp
    per_gbp, _approx = _cross(lt, currency, lt) if lt else (FALLBACK.get(currency, Decimal(1)), True)
    return gbp / per_gbp


def fmt(amount, currency="EGP"):
    if amount is None:
        return "—"
    return f"{SYMBOLS.get(currency, '')}{round(amount):,}"
