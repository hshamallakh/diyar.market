"""The owner's own properties: dashboard, one property in full, marking payments paid, photos and documents."""
from datetime import date

from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.properties import services
from apps.properties.models import METHODS, Document, Payment, Property

from .base import ApiError, absolute, api, body, choices


def _pay(x):
    return {"id": x.pk, "type": _(x.payment_type), "label": x.label, "due_date": x.due_date, "due": x.amount_due,
            "paid": x.amount_paid, "paid_date": x.paid_date, "remaining": x.remaining, "status": x.status, "days": x.days_to_due,
            "method": x.method, "reference": x.reference, "notes": x.notes, "receipts": x.receipts.count() if hasattr(x, "receipts") else 0}


def _file(d, shared=None):
    url = reverse("api:file", args=[d.pk])
    return {"id": d.pk, "name": d.name, "type": _(d.doc_type), "photo": d.is_photo, "cover": d.is_cover, "public": d.public,
            "caption": d.caption, "size": d.size_label, "ext": d.ext, "created": d.created, "url": absolute(url),
            "illustrative": bool(d.stock)}


def _card(p, pays=None):
    pays = list(p.payments.all()) if pays is None else pays
    s = services.stats(pays)
    nxt = next((x for x in sorted(pays, key=lambda x: x.due_date or date.max) if x.due_date and x.status != "paid"), None)
    cover = p.any_photo()
    us = p.unit_summary()
    return {"id": p.pk, "name": p.display_name, "development": p.development, "city": p.city, "types": us["types"],
            "beds": us["beds"], "size": us["size"], "total": s["total"], "paid": s["paid"], "out": s["out"], "pct": s["pct"],
            "next": _pay(nxt) if nxt else None, "overdue": sum(1 for x in pays if x.status == "overdue"),
            "photo": absolute(reverse("api:file", args=[cover.pk])) if cover else "", "ready": p.construction == "Completed",
            "listed": p.is_listed and p.listing_status == "approved", "listing_status": p.listing_status}


@api()
def dashboard(request):
    u = request.user
    props = list(services.user_properties(u))
    k = services.kpis(u, props) if props else None
    al = services.alerts(u)
    shared = []
    for c in services.shared_cards(u):
        shared.append({**_card(c["prop"]), "share": c["share"].pk, "owner": c["prop"].owner.display_name})
    return {
        "kpis": {"total": k["total"], "paid": k["paid"], "out": k["out"], "pct": k["pct"], "next12": k["next12"],
                 "next12_month": k["next12_month"], "tax_annual": k["tax_annual"], "next": _pay(k["next"]) if k["next"] else None} if k else None,
        "overdue": [{**_pay(x), "property": x.property.display_name, "property_id": x.property_id} for x in al["overdue"]],
        "soon": [{**_pay(x), "property": x.property.display_name, "property_id": x.property_id} for x in al["soon"]],
        "overdue_total": al["overdue_total"], "soon_total": al["soon_total"],
        "properties": [_card(p) for p in props], "shared": shared,
    }


@api()
def property_detail(request, pk):
    p = get_object_or_404(services.user_properties(request.user), pk=pk)
    pays = list(p.payments.all())
    docs = list(p.documents.all().order_by("-is_cover", "-created"))
    tax = services.property_tax(p)
    return {
        **_card(p, pays), "address": p.address, "developer": p.developer, "contract_value": p.contract_value,
        "construction": p.get_construction_display() if p.construction else "", "delivery": p.delivery_note or p.delivery_date,
        "finishing": p.get_finishing_display() if p.finishing else "", "notes": p.notes,
        "units": [{"id": u.pk, "label": u.label or str(u), "type": str(u.get_unit_type_display()) if u.unit_type else "",
                   "beds": u.bedrooms, "baths": u.bathrooms, "size": u.size, "floor": u.floor, "flat": u.flat,
                   "building": u.building, "plot": u.plot} for u in p.units.all()],
        "payments": [_pay(x) for x in pays],
        "photos": [_file(d) for d in docs if d.is_photo], "documents": [_file(d) for d in docs if not d.is_photo],
        "contacts": [{"name": c.name, "job": c.job, "company": c.company, "phones": c.phone_list(), "whatsapp": c.wa, "email": c.email,
                      "main": c.is_main} for c in p.contacts.all()],
        "reminders": [{"title": r.title, "date": r.due_date, "repeat": r.get_repeat_display(), "amount": r.amount, "on": r.active}
                      for r in p.reminders.all()],
        "tax": {"annual": tax["annual"], "due": tax["due"]},
        "listing": {"listed": p.is_listed, "status": p.listing_status, "views": p.listing_views,
                    "public_id": str(p.public_id) if p.is_listed and p.listing_status == "approved" else ""},
        "methods": choices(METHODS), "doc_types": [{"k": k, "v": str(v)} for k, v in _doc_types(request.user)],
        "web": {"edit": f"/app/p/{p.pk}/", "plan": f"/app/p/{p.pk}/plan/", "listing": f"/app/p/{p.pk}/listing/",
                "booklet": f"/app/p/{p.pk}/booklet/"},
    }


def _doc_types(user):
    from apps.properties.forms import doc_type_choices
    return doc_type_choices(user)


@api(methods=("POST",))
def payment_paid(request, pk):
    from apps.properties.utils import parse_amount
    x = get_object_or_404(Payment, pk=pk, property__owner=request.user)
    d = body(request)
    if d.get("undo"):
        x.amount_paid, x.paid_date = None, None
    else:
        amount = parse_amount(d.get("amount")) if d.get("amount") not in (None, "") else None
        if amount is not None and amount < 0:
            raise ApiError(_("Please enter an amount."))
        if amount is None:
            x.mark_paid()
        else:
            x.amount_paid = amount
        if d.get("date"):
            try:
                x.paid_date = date.fromisoformat(str(d["date"]))
            except ValueError:
                raise ApiError(_("Please enter a valid date."))
            if x.paid_date > date.today():
                raise ApiError(_("The date paid can't be in the future."))
        elif not x.paid_date:
            x.paid_date = date.today()
        if d.get("method") in dict(METHODS):
            x.method = d["method"]
        if "reference" in d:
            x.reference = str(d["reference"])[:150]
    x.save()
    return _pay(x)


def _upload(request, prop, is_photo):
    from apps.properties.views import _store
    files = request.FILES.getlist("files")
    if not files:
        raise ApiError(_("Choose at least one file."))
    dt = "Photos" if is_photo else (str(request.POST.get("doc_type") or "Other")[:80])
    payment = None
    if request.POST.get("payment"):
        payment = get_object_or_404(Payment, pk=request.POST["payment"], property=prop)
    done = [d for d in (_store(prop, f, dt, payment=payment, is_photo=is_photo) for f in files[:20]) if d]
    if not done:
        raise ApiError(_("The file could not be added — only pictures and common documents are accepted."))
    return {"added": [_file(d) for d in done]}


@api(methods=("POST",))
def photos(request, pk):
    return _upload(request, get_object_or_404(Property, pk=pk, owner=request.user), True)


@api(methods=("POST",))
def documents(request, pk):
    return _upload(request, get_object_or_404(Property, pk=pk, owner=request.user), False)


def _visible(user, d):
    if d.property.owner_id == user.pk:
        return True
    sh = services.shares_for(user).filter(property_id=d.property_id).first()
    return bool(sh and sh.show_documents)


@api(auth=True)
def file(request, pk):
    from apps.core.security import serve
    d = get_object_or_404(Document.objects.select_related("property"), pk=pk)
    if not _visible(request.user, d):
        raise Http404
    return serve(d.file, d.name, download=request.GET.get("dl") == "1")


@api(methods=("POST",))
def file_action(request, pk):
    d = get_object_or_404(Document, pk=pk, property__owner=request.user)
    act = body(request).get("action")
    if act == "cover" and d.is_photo:
        Document.objects.filter(property=d.property, is_cover=True).update(is_cover=False)
        d.is_cover = True
        d.save(update_fields=["is_cover"])
    elif act == "public" and d.is_photo:
        d.public = not d.public
        d.save(update_fields=["public"])
    elif act == "caption":
        d.caption = str(body(request).get("caption", ""))[:120]
        d.save(update_fields=["caption"])
    elif act == "delete":
        d.delete()
        return {"deleted": True}
    else:
        raise ApiError("Unknown action.")
    return _file(d)


@api()
def shared(request, pk):
    sh = services.shares_for(request.user).filter(pk=pk).select_related("property", "property__owner").first()
    if not sh:
        raise Http404
    p = sh.property
    pays = list(p.payments.all())
    docs = list(p.documents.all().order_by("-is_cover", "-created")) if sh.show_documents else []
    return {**_card(p, pays), "owner": p.owner.display_name, "payments": [_pay(x) for x in pays],
            "photos": [_file(d) for d in docs if d.is_photo], "documents": [_file(d) for d in docs if not d.is_photo],
            "units": [{"label": u.label or str(u), "type": str(u.get_unit_type_display()) if u.unit_type else "", "beds": u.bedrooms,
                       "size": u.size} for u in p.units.all()]}


@api()
def schedule(request):
    """Every payment across the member's properties (for the Payments screen), soonest first."""
    pays = (Payment.objects.filter(property__owner=request.user).select_related("property")
            .filter(Q(amount_paid__isnull=True) | Q(paid_date__isnull=True) | Q(due_date__gte=date.today().replace(day=1))))
    rows = sorted(pays, key=lambda x: (x.status == "paid", x.due_date or date.max))
    return {"payments": [{**_pay(x), "property": x.property.display_name, "property_id": x.property_id} for x in rows[:400]]}
