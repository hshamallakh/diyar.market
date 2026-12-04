"""What a listed property is worth to its seller.

Each payment the owner made is converted to the chosen foreign currency (US$ or £) at the exchange rate
on the day it was paid — or the owner's own recorded amount when they entered what actually left their
account — and then back to Egyptian pounds at today's rate. That protects the real value of the money
they put in, however much the Egyptian pound has fallen since.

    price to seller  = inflation-adjusted payments + "Over" (if the admin allows it) − discount
    buyer also takes over the remaining installments with the developer.
"""
from datetime import date
from decimal import Decimal

from apps.core import rates

ZERO = Decimal(0)
EXCLUDED = {"Property tax"}          # yearly running costs are not part of the purchase price


def valuate(prop, base=None, today=None):
    base = base or prop.listing_base or "USD"
    today = today or date.today()
    now_rate = rates.egp_per(base)                       # market rate, never a user's own rate
    rows, paid = [], ZERO
    foreign = adjusted = ZERO
    approx_any = actual_any = False
    for p in prop.payments.all().order_by("paid_date", "due_date", "id"):
        if p.payment_type in EXCLUDED or not p.amount_paid:
            continue
        d = p.paid_date or p.due_date or today
        if p.gbp_paid and (p.paid_currency or "GBP") == base:
            f, rate, approx, actual = Decimal(p.gbp_paid), (p.amount_paid / p.gbp_paid), False, True
        else:
            rate, approx = rates.rate_on(d, base)
            if not rate:
                rate, approx = now_rate, True
            f, actual = p.amount_paid / rate, False
        today_egp = f * now_rate
        rows.append({"p": p, "date": d, "egp": p.amount_paid, "rate": rate, "foreign": f, "today": today_egp,
                     "approx": approx, "actual": actual})
        paid += p.amount_paid
        foreign += f
        adjusted += today_egp
        approx_any |= approx
        actual_any |= actual
    remaining = sum((p.remaining for p in prop.payments.all() if p.payment_type not in EXCLUDED), ZERO)
    over = (prop.listing_over or ZERO) if prop.over_allowed else ZERO
    before = adjusted + over
    if prop.discount_type == "percent" and prop.discount_value:
        discount = before * min(prop.discount_value, Decimal(100)) / 100
    elif prop.discount_type == "amount" and prop.discount_value:
        discount = min(prop.discount_value, before)
    else:
        discount = ZERO
    price = max(ZERO, before - discount)
    return {
        "base": base, "sym": rates.SYMBOLS[base].strip(), "now_rate": now_rate, "rows": rows,
        "paid": paid, "foreign": foreign, "adjusted": adjusted, "gain": adjusted - paid,
        "gain_pct": round((adjusted / paid - 1) * 100) if paid else 0,
        "over": over, "before_discount": before, "discount": discount,
        "discount_pct": round(discount / before * 100, 1) if before and discount else 0,
        "price": price, "price_foreign": price / now_rate if now_rate else ZERO,
        "before_foreign": before / now_rate if now_rate else ZERO,
        "remaining": remaining, "total": price + remaining, "approx": approx_any, "actual": actual_any,
    }
