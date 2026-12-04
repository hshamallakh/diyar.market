"""Read-side helpers for the Manage module (dashboard figures, grouping, charts)."""
from collections import OrderedDict, defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Prefetch

from apps.core import rates, tax

from .models import ZERO, Payment, Property


def user_properties(user):
    return (Property.objects.filter(owner=user)
            .prefetch_related("units", "contacts", "documents", Prefetch("payments", queryset=Payment.objects.order_by("due_date", "id")))
            .order_by("position", "development", "name", "id"))


def stats(payments):
    total = paid = out = ZERO
    for p in payments:
        d = p.amount_due or ZERO
        total += d
        paid += min(p.amount_paid or ZERO, d) if d else (p.amount_paid or ZERO)
        out += p.remaining
    return {"total": total, "paid": paid, "out": out, "pct": round(paid / total * 100) if total else 0}


def property_tax(prop):
    units = list(prop.units.all()) or []
    n = max(1, len(units))
    annual = ZERO
    rows = []
    for u in units:
        mv = u.market_value or ((prop.contract_value or ZERO) / n)
        c = tax.calc(mv, residential=u.residential, primary=u.primary_residence)
        c["unit"], c["estimated"] = u, u.market_value is None
        rows.append(c)
        annual += c["annual"]
    return {"annual": annual, "due": prop.construction == "Completed", "rows": rows}


def maintenance_info(payments):
    m = [p for p in payments if p.payment_type == "Maintenance & Services"]
    if not m:
        return None
    s = stats(m)
    open_ = sorted([p for p in m if p.status != "paid"], key=lambda p: p.due_date or date.max)
    if not open_ and s["total"] > 0:
        st = "paid"
    elif s["paid"] > 0:
        st = "partial"
    elif any(p.status == "overdue" for p in open_):
        st = "overdue"
    elif any(p.due_date and p.amount_due for p in open_):
        st = "upcoming"
    else:
        st = "tbc"
    return {"total": s["total"], "paid": s["paid"], "status": st, "next": open_[0] if open_ else None, "rows": m}


def entities(user, props=None):
    """Properties, with those in a 'combined' development merged into one card."""
    props = list(props if props is not None else user_properties(user))
    combined = set(user.combined_developments or [])
    out, groups = [], OrderedDict()
    for p in props:
        dev = (p.development or "").strip()
        if dev and dev in combined:
            if dev not in groups:
                groups[dev] = {"id": "dev:" + dev, "name": dev, "group": True, "members": [], "color": p.color}
                out.append(groups[dev])
            groups[dev]["members"].append(p)
        else:
            out.append({"id": str(p.pk), "name": p.display_name, "group": False, "members": [p], "color": p.color})
    today = date.today()
    for e in out:
        pays = [x for m in e["members"] for x in m.payments.all()]
        e["stats"] = stats(pays)
        e["next"] = next((x for x in sorted(pays, key=lambda x: x.due_date or date.max) if x.due_date and x.status != "paid"), None)
        e["overdue"] = [x for x in pays if x.status == "overdue"]
        e["soon"] = [x for x in pays if x.status == "soon"]
        e["maint"] = maintenance_info(pays)
        taxes = [property_tax(m) for m in e["members"]]
        e["tax_annual"] = sum((t["annual"] for t in taxes), ZERO)
        e["tax_due"] = any(t["due"] for t in taxes)
        e["units"] = [u for m in e["members"] for u in m.units.all()]
        e["first"] = e["members"][0]
        from .completion import score
        e["completion"] = round(sum(score(m)["pct"] for m in e["members"]) / len(e["members"]))
        cs = [c for m in e["members"] for c in m.contacts.all()]
        e["contact"] = next((c for c in cs if c.is_main), cs[0] if cs else None)
        same = [x for x in props if x.development and x.development == e["first"].development]
        e["can_combine"] = (not e["group"]) and len(same) > 1
    return out


def alerts(user):
    pays = Payment.objects.filter(property__owner=user, due_date__isnull=False).select_related("property")
    over = sorted([p for p in pays if p.status == "overdue"], key=lambda p: p.due_date)
    soon = sorted([p for p in pays if p.status == "soon"], key=lambda p: p.due_date)
    return {"overdue": over, "soon": soon, "overdue_total": sum((p.remaining for p in over), ZERO),
            "soon_total": sum((p.remaining for p in soon), ZERO)}


def kpis(user, props):
    pays = [x for p in props for x in p.payments.all()]
    s = stats(pays)
    home = user.home_currency if user.home_currency != "EGP" else "GBP"
    gbp = rates.egp_per(home, user)
    today = date.today()
    upcoming = sorted([p for p in pays if p.due_date and p.status != "paid"], key=lambda p: p.due_date)
    nxt = upcoming[0] if upcoming else None
    next12 = sum((p.remaining for p in upcoming if p.due_date <= today + timedelta(days=365)), ZERO)
    actual_gbp = sum((p.gbp_paid for p in pays if p.gbp_paid), ZERO)
    tax_annual = sum((property_tax(p)["annual"] for p in props if p.construction == "Completed"), ZERO)
    return {**s, "next": nxt, "next12": next12, "next12_month": next12 / 12, "gbp_rate": gbp, "home": home, "home_rate": gbp,
            "actual_gbp": actual_gbp, "tax_annual": tax_annual}


def year_chart(user, ents, mode="out"):
    """Data for the stacked 'by year' chart. Values in E£."""
    years = defaultdict(lambda: defaultdict(lambda: {"paid": 0.0, "due": 0.0}))
    for e in ents:
        pays = [x for m in e["members"] for x in m.payments.all()]
        first = min((x.due_date or x.paid_date for x in pays if (x.due_date or x.paid_date)), default=None)
        for x in pays:
            paid = float(min(x.amount_paid or 0, x.amount_due or 0) if x.amount_due else (x.amount_paid or 0))
            if mode == "all" and paid > 0:
                d = x.paid_date or x.due_date or first
                if d:
                    years[d.year][e["id"]]["paid"] += paid
            if x.remaining > 0 and x.due_date:
                years[x.due_date.year][e["id"]]["due"] += float(x.remaining)
    return {"years": sorted(years), "data": {str(y): v for y, v in years.items()},
            "series": [{"id": e["id"], "name": e["name"], "color": e["color"]} for e in ents]}


def shares_for(user):
    """Properties other people shared with this user. Only confirmed email addresses count, so nobody can
    see a property by registering someone else's address without proving they own it."""
    from allauth.account.models import EmailAddress

    from .models import PropertyShare
    emails = [e.lower() for e in EmailAddress.objects.filter(user=user, verified=True).values_list("email", flat=True)]
    if not emails:
        return PropertyShare.objects.none()
    return PropertyShare.objects.filter(email__in=emails).exclude(property__owner=user)


def shared_cards(user):
    out = []
    for sh in shares_for(user).select_related("property", "property__owner").prefetch_related("property__payments", "property__units", "property__documents"):
        p = sh.property
        pays = list(p.payments.all())
        nxt = next((x for x in sorted(pays, key=lambda x: x.due_date or date.max) if x.due_date and x.status != "paid"), None)
        out.append({"share": sh, "prop": p, "s": stats(pays), "next": nxt, "overdue": sum(1 for x in pays if x.status == "overdue")})
    return out
