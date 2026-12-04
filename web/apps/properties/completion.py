"""How complete a property's record is (0–100 %), item by item."""
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

LAYOUT_TYPES = {"Layout plan", "Floor plan"}


def score(prop):
    units = list(prop.units.all())
    docs = list(prop.documents.all())
    types = {d.doc_type for d in docs if not d.is_photo}
    photos = sum(1 for d in docs if d.is_photo)
    contacts = list(prop.contacts.all())
    pays = list(prop.payments.all())
    tab = lambda t: reverse("properties:tab", args=[prop.pk, t])  # noqa: E731

    def frac(*checks):
        return sum(bool(c) for c in checks) / len(checks)

    def unit_ok(u):
        where = (u.plot or u.levels) if u.is_house else (u.floor and u.flat)
        return frac(u.unit_type, u.size, u.bedrooms is not None, u.bathrooms is not None, where)

    items = [
        ("basics", _("Name, development, developer, price, finishing and status"), 10,
         frac(prop.name, prop.development, prop.developer, prop.contract_value, prop.finishing, prop.construction), tab("overview")),
        ("units", _("Unit details (type, size, rooms, floor / flat or plot)"), 10,
         (sum(unit_ok(u) for u in units) / len(units)) if units else 0, tab("units")),
        ("location", _("Address and exact map location"), 8, frac(prop.address, prop.latitude is not None), tab("location")),
        ("region", _("Region and city"), 4, frac(prop.region, prop.city), tab("location")),
        ("purchase", _("Purchase type and ownership status"), 6, frac(prop.purchase_type, prop.owner_status), tab("purchase")),
        ("plan", _("Payment plan"), 10, frac(pays, any(p.amount_paid for p in pays)), tab("plan")),
        ("contract", _("Contract"), 10, "Contract" in types, tab("documents")),
        ("master", _("Master plan"), 6, "Master plan" in types, tab("documents")),
        ("layout", _("Layout or floor plan"), 6, bool(types & LAYOUT_TYPES), tab("documents")),
        ("receipts", _("At least one payment receipt"), 5, any(d.payment_id for d in docs), tab("plan")),
        ("photos", _("At least 3 photos"), 8, min(photos, 3) / 3, tab("photos")),
        ("contacts", _("A contact with a phone number"), 7, frac(contacts, any(c.phones for c in contacts)), tab("contacts")),
    ]
    total = sum(w for _k, _l, w, _f, _u in items)
    got = sum(w * f for _k, _l, w, f, _u in items)
    rows = [{"key": k, "label": label, "weight": w, "ok": f >= 0.999, "part": f, "url": u} for k, label, w, f, u in items]
    return {"pct": round(got / total * 100), "rows": rows, "missing": [r for r in rows if not r["ok"]]}
