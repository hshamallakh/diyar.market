"""Works out which reminders are due for a user. Used by the daily job and the Reminders tab preview."""
from datetime import date, timedelta

from apps.properties.models import Payment, Property, Reminder
from apps.properties.services import property_tax

MAINT, TAX = "Maintenance & Services", "Property tax"


def _kind(payment_type):
    return "maintenance" if payment_type == MAINT else "tax" if payment_type == TAX else "payment"


def tax_deadlines(today):
    """The two yearly instalment deadlines (30 June, 31 December) from today onwards."""
    out = []
    for y in (today.year, today.year + 1):
        for d in (date(y, 6, 30), date(y, 12, 31)):
            if d >= today:
                out.append(d)
    return out[:2]


def collect(user, today=None, props=None, preview=False):
    """Return {"soon": [...], "over": [...]} items: dicts with kind, prop, title, date, amount, obj."""
    today = today or date.today()
    default = user.reminder_days
    props = list(props if props is not None else Property.objects.filter(owner=user).prefetch_related("units"))
    by_id = {p.pk: p for p in props}
    soon, over = [], []
    pays = (Payment.objects.filter(property__in=props, due_date__isnull=False, amount_due__gt=0)
            .select_related("property").order_by("due_date"))
    for p in pays:
        prop = by_id[p.property_id]
        kind = _kind(p.payment_type)
        if not {"payment": prop.remind_payments, "maintenance": prop.remind_maintenance, "tax": prop.remind_tax}[kind]:
            continue
        if p.status == "paid":
            continue
        days = prop.remind_days if prop.remind_days is not None else default
        item = {"kind": kind, "prop": prop, "title": p.label or p.payment_type, "date": p.due_date, "amount": p.remaining, "obj": p}
        if today <= p.due_date <= today + timedelta(days=days):
            if preview or p.last_reminded is None or p.last_reminded < p.due_date - timedelta(days=days):
                soon.append(item)
        elif p.due_date < today and user.overdue_reminders:
            if preview or p.last_reminded is None or p.last_reminded <= today - timedelta(days=7):
                over.append(item)
    # property tax instalments for handed-over properties
    for prop in props:
        if not prop.remind_tax or prop.construction != "Completed":
            continue
        annual = property_tax(prop)["annual"]
        if not annual:
            continue
        days = max(prop.remind_days if prop.remind_days is not None else default, 14)
        for d in tax_deadlines(today):
            if d > today + timedelta(days=days):
                continue
            half_start = date(d.year, 1, 1) if d.month == 6 else date(d.year, 7, 1)
            if Payment.objects.filter(property=prop, payment_type=TAX, due_date__range=(half_start, d)).exists():
                continue          # a tax payment is in the plan: the payment reminder covers it
            if preview or prop.tax_reminded is None or prop.tax_reminded < half_start:
                soon.append({"kind": "tax", "prop": prop, "title": "Property tax instalment", "date": d, "amount": annual / 2, "obj": prop})
    # the owner's own reminders
    for r in Reminder.objects.filter(property__in=props, active=True).order_by("due_date"):
        if not preview and r.roll_forward(today):
            r.save(update_fields=["due_date"])
        if r.due_date < today:
            continue
        if today <= r.due_date <= today + timedelta(days=r.days_before):
            if preview or r.last_sent is None or r.last_sent < r.due_date - timedelta(days=r.days_before):
                soon.append({"kind": "custom", "prop": by_id[r.property_id], "title": r.title, "date": r.due_date,
                             "amount": r.amount, "obj": r})
    soon.sort(key=lambda x: x["date"])
    over.sort(key=lambda x: x["date"])
    return {"soon": soon, "over": over}


def mark_sent(items, today):
    for it in items:
        o = it["obj"]
        if isinstance(o, Payment):
            Payment.objects.filter(pk=o.pk).update(last_reminded=today)
        elif isinstance(o, Reminder):
            Reminder.objects.filter(pk=o.pk).update(last_sent=today)
            if o.repeat == "once" and o.due_date <= today:
                Reminder.objects.filter(pk=o.pk).update(active=False)
        elif isinstance(o, Property):
            Property.objects.filter(pk=o.pk).update(tax_reminded=today)


def upcoming(prop, today=None, horizon=120):
    """Everything this property will remind about in the next `horizon` days (for the tab preview)."""
    today = today or date.today()
    user = prop.owner
    keep_days = user.reminder_days
    try:
        user.reminder_days = horizon
        prop_days, prop.remind_days = prop.remind_days, horizon
        res = collect(user, today, [prop], preview=True)
    finally:
        user.reminder_days, prop.remind_days = keep_days, prop_days
    return res
