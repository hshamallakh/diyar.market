"""Homes for sale: search, details, saving, comparing, the map, enquiries and starting a conversation."""
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.listings import views as lv
from apps.listings.valuation import valuate
from apps.properties.models import FINISHING, FURNISHING, REGIONS, Property

from .base import ApiError, absolute, api, body, choices

PAGE = 20


def _photo(d):
    return {"id": d.pk, "url": absolute(reverse("listings:photo", args=[d.pk])), "caption": d.caption,
            "illustrative": bool(d.stock), "credit": d.credit_line if d.stock else ""}


def card(p, user=None):
    v = getattr(p, "v", None) or valuate(p)
    us = p.unit_summary()
    cover = p.cover_photo()
    return {
        "id": str(p.public_id), "ref": p.ref, "title": p.listing_title or p.display_name, "development": p.development,
        "city": p.city, "region": p.region, "region_label": p.get_region_display() if p.region else "",
        "price": v["price"], "price_foreign": v["price_foreign"], "sym": v["sym"], "base": v["base"],
        "before_foreign": v["before_foreign"], "discount_pct": v["discount_pct"], "remaining": v["remaining"],
        "beds": us["beds"], "baths": sum((u.bathrooms or 0) for u in p.units.all()), "size": us["size"], "types": us["types"],
        "featured": p.is_featured, "saved": bool(getattr(p, "saved", False)), "ready": p.construction == "Completed",
        "delivery": p.delivery_note or (p.delivery_date.strftime("%m/%Y") if p.delivery_date else ""),
        "photo": _photo(cover)["url"] if cover else "", "illustrative": bool(cover and cover.stock),
        "negotiable": p.negotiable, "lat": float(p.latitude) if p.latitude is not None else None,
        "lon": float(p.longitude) if p.longitude is not None else None,
    }


@api(auth=False)
def meta(request):
    base = lv.public_qs()
    used = set(base.values_list("region", flat=True))
    cities = {}
    for r, c in base.exclude(city="").values_list("region", "city").distinct():
        cities.setdefault(r or "", set()).add(c)
    from apps.wanted.models import KINDS as WKINDS
    from apps.wanted.models import TYPES as WTYPES
    return {"regions": [{"k": k, "v": str(lbl), "cities": sorted(cities.get(k, []))} for k, lbl in REGIONS if k and k in used],
            "all_regions": choices(REGIONS), "kinds": [{"k": k, "v": _(k)} for k in lv.KINDS], "sorts": choices(lv.sort_choices()),
            "finishings": choices(FINISHING), "furnishings": choices(FURNISHING),
            "wanted_kinds": choices(WKINDS), "wanted_types": choices(WTYPES, skip_blank=False)}


@api(auth=False)
def listings(request):
    items = lv.search(request.GET, request.user)
    try:
        page = max(1, int(request.GET.get("page", 1)))
    except ValueError:
        page = 1
    chunk = items[(page - 1) * PAGE: page * PAGE]
    return {"items": [card(p) for p in chunk], "page": page, "total": len(items), "more": page * PAGE < len(items)}


def _get(public_id):
    return get_object_or_404(lv.public_qs().prefetch_related("units", "documents", "payments").select_related("owner"),
                             public_id=public_id)


def _facts(p):
    f = p.listing_facts()
    rows = []

    def add(label, value):
        if value not in (None, "", [], 0):
            rows.append({"k": str(label), "v": str(value)})
    add(_("Finishing"), p.get_finishing_display() if p.finishing else "")
    add(_("Furniture"), p.get_furnishing_display() if p.furnishing else "")
    add(_("Construction"), p.get_construction_display() if p.construction else "")
    add(_("Delivery"), p.delivery_note or (p.delivery_date.strftime("%m/%Y") if p.delivery_date else ""))
    add(_("Floor"), f["floor"])
    add(_("View"), p.get_view_display() if p.view else "")
    add(_("The home faces"), p.get_facing_display() if p.facing else "")
    add(_("Year built"), p.year_built)
    add(_("Floors in the building"), p.building_floors)
    add(_("Lifts"), p.lifts)
    add(_("Parking spaces"), p.parking)
    add(_("Club membership"), p.get_club_display() if p.club else "")
    add(_("Garden"), f"{f['garden_area']:,.0f} m²" if f["garden_area"] else "")
    add(_("Roof / terrace"), f"{f['roof_area']:,.0f} m²" if f["roof_area"] else "")
    add(_("Price per m²"), f"E£ {f['per_m2']:,.0f}" if f["per_m2"] else "")
    add(_("Ownership papers"), p.get_title_type_display() if p.title_type else "")
    return rows, f


@api(auth=False)
def detail(request, public_id):
    p = _get(public_id)
    user = request.user
    if user.pk != p.owner_id:
        Property.objects.filter(pk=p.pk).update(listing_views=F("listing_views") + 1)
    v = valuate(p)
    p.saved = user.is_authenticated and p.favourites.filter(user=user).exists()
    rows, f = _facts(p)
    photos = [_photo(d) for d in p.documents.filter(is_photo=True, public=True).order_by("-is_cover", "-created")]
    o = p.owner
    seller = {"name": (o.company_name or o.display_name), "type": o.account_type, "verified": True,
              "phone": o.phone if (o.show_phone_on_listings and o.phone) else "", "whatsapp": o.whatsapp if o.show_phone_on_listings else ""}
    thread = None
    if user.is_authenticated:
        from apps.deals.models import Thread
        thread = Thread.objects.filter(property=p, buyer=user).values_list("pk", flat=True).first()
    similar = [x for x in lv.public_qs().filter(region=p.region).exclude(pk=p.pk).prefetch_related("units", "documents", "payments")
               .order_by("-listed_at")[:4]] if p.region else []
    units = [{"label": u.label, "type": str(u.get_unit_type_display()) if u.unit_type else "", "beds": u.bedrooms, "baths": u.bathrooms,
              "size": u.size, "floor": u.floor, "garden": u.garden, "garden_area": u.garden_area, "pool": u.private_pool,
              "villa_kind": u.get_villa_kind_display() if u.villa_kind else "", "land_area": u.land_area} for u in p.units.all()]
    return {
        **card(p), "photos": photos, "description": p.listing_description, "notes": p.listing_notes, "address": p.address,
        "facts": rows, "facilities": [_(x) for x in (p.facilities or [])], "utilities": [_(x) for x in (p.utilities or [])],
        "amenities": p.amenity_list(), "units": units, "mortgaged": p.mortgaged, "disputes": p.disputes, "legal_notes": p.legal_notes,
        "value": {"paid": v["paid"], "adjusted": v["adjusted"], "gain_pct": v["gain_pct"], "over": v["over"], "discount": v["discount"],
                  "price": v["price"], "remaining": v["remaining"], "total": v["total"], "now_rate": v["now_rate"], "approx": v["approx"]},
        "plan": {"installment": f["installment"], "frequency": f["frequency"], "years_left": f["years_left"], "last_due": f["last_due"]},
        "seller": seller, "views": p.listing_views, "listed_at": p.listed_at, "own": user.pk == p.owner_id, "thread": thread,
        "share_url": absolute(reverse("listings:detail", args=[p.public_id])),
        "booklet_url": absolute(reverse("core:booklet", args=[p.brochure_token])) if p.brochure_token else "",
        "similar": [card(x) for x in similar],
    }


@api(methods=("POST",))
def save(request, public_id):
    from apps.listings.models import Favourite
    p = _get(public_id)
    fav = Favourite.objects.filter(user=request.user, property=p)
    if fav.exists():
        fav.delete()
        return {"saved": False}
    Favourite.objects.create(user=request.user, property=p)
    return {"saved": True}


@api(methods=("POST",), auth=False)
def enquiry(request, public_id):
    from django.conf import settings
    from django.template.loader import render_to_string

    from apps.core.security import throttled
    from apps.siteadmin import notify
    p = _get(public_id)
    form = lv.EnquiryForm(body(request))
    if not form.is_valid():
        raise ApiError(_("Please check the form."), 400, fields={k: [str(e) for e in v] for k, v in form.errors.items()})
    if throttled(request, "enquiry", 5, 3600) or throttled(request, f"enquiry:{p.pk}", 2, 3600):
        raise ApiError(_("Too many messages from this connection. Please try again in an hour."), 429)
    e = form.save(commit=False)
    e.property = p
    e.save()
    to = p.owner.contact_email or p.owner.email
    notify.to_email(to, lambda: (_("New enquiry about %(t)s") % {"t": p.listing_title or p.display_name},
                                 render_to_string("emails/enquiry.txt", {"e": e, "p": p, "site": settings.SITE_URL})),
                    lang=notify.lang_of(p.owner))
    return {"ok": True, "message": _("Thank you — your message is on its way to the owner.")}


@api(methods=("POST",))
def message_owner(request, public_id):
    from allauth.account.models import EmailAddress

    from apps.deals.models import Thread
    p = _get(public_id)
    if p.owner_id == request.user.pk:
        raise ApiError(_("This is your own listing — buyers' messages appear under Messages."))
    if not EmailAddress.objects.filter(user=request.user, verified=True).exists():
        raise ApiError(_("Please confirm your email address first, so the owner knows who they are talking to."), 403)
    t, _new = Thread.objects.get_or_create(property=p, buyer=request.user)
    return {"thread": t.pk}


@api(auth=False)
def compare(request):
    keys = [k for k in request.GET.get("ids", "").split(",") if k][:10]
    by = {str(p.public_id): p for p in lv.public_qs().filter(public_id__in=keys).prefetch_related("units", "documents", "payments")}
    items = [by[k] for k in keys if k in by]
    out = []
    for p in items:
        v, f = valuate(p), p.listing_facts()
        out.append({**card(p), "rows": {
            "price": f"{v['sym']}{v['price_foreign']:,.0f}", "price_egp": f"E£ {v['price']:,.0f}", "remaining": f"E£ {v['remaining']:,.0f}",
            "total": f"E£ {v['total']:,.0f}", "size": f"{f['size']:,.0f} m²" if f["size"] else "—",
            "per_m2": f"E£ {f['per_m2']:,.0f}" if f["per_m2"] else "—", "finishing": p.get_finishing_display() if p.finishing else "—",
            "delivery": p.delivery_note or (p.delivery_date.strftime("%m/%Y") if p.delivery_date else ("✓" if p.construction == "Completed" else "—")),
            "installment": f"E£ {f['installment']:,.0f}" if f["installment"] else "—", "years_left": f["years_left"] if f["years_left"] is not None else "—",
            "view": p.get_view_display() if p.view else "—", "facilities": ", ".join(_(x) for x in (p.facilities or [])) or "—"}})
    labels = {"price": _("Price"), "price_egp": _("Price (E£)"), "remaining": _("Left to pay the developer"), "total": _("Total cost"),
              "size": _("Size"), "per_m2": _("Price per m²"), "finishing": _("Finishing"), "delivery": _("Delivery"),
              "installment": _("Next installment"), "years_left": _("Years of installments left"), "view": _("View"), "facilities": _("Facilities")}
    return {"items": out, "labels": labels}


@api(auth=False)
def map_points(request):
    q = lv.public_qs().exclude(latitude__isnull=True).prefetch_related("units", "documents", "payments")
    if request.GET.get("region"):
        q = q.filter(region=request.GET["region"])
    return {"points": [card(p) for p in q]}


@api(auth=False)
def agents(request):
    from django.db.models import Count, Q
    pub = Q(properties__is_listed=True, properties__listing_status="approved")
    qs = lv._directory().annotate(n=Count("properties", filter=pub))
    kind = request.GET.get("kind", "")
    if kind in ("broker", "company", "individual"):
        qs = qs.filter(account_type=kind)
    return {"people": [{"id": u.pk, "name": u.company_name or u.display_name, "type": u.account_type, "city": u.city,
                        "areas": u.coverage_areas, "listings": u.n, "phone": u.phone if u.show_phone_on_listings else ""}
                       for u in sorted(qs, key=lambda u: (-u.n, u.company_name or u.display_name))]}
