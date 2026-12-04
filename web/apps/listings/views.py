from datetime import date
from decimal import Decimal, InvalidOperation
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.template.loader import render_to_string
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy as _l

from apps.properties.models import FINISHING, Document, Property

from .models import Enquiry, SellerVerification
from .valuation import valuate


def public_qs():
    """Listings the public can see: approved by the admin, switched on by the owner, owner verified."""
    return Property.objects.filter(is_listed=True, listing_status="approved", owner__seller__status="verified",
                                   owner__is_active=True)


class EnquiryForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.HiddenInput)  # honeypot
    consent = forms.BooleanField(required=True, label=_l("I agree that my details are sent to the owner so they can answer me, and used only for "
                                                         "this request (Personal Data Protection Law 151 of 2020)."))

    class Meta:
        model = Enquiry
        fields = ["name", "email", "phone", "country", "readiness", "message"]
        labels = {"name": _l("Your name"), "email": _l("Email"), "phone": _l("Phone or WhatsApp (optional)"),
                  "country": _l("Where do you live?"), "readiness": _l("How soon are you looking to buy?"), "message": _l("Message")}
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "inp")


def search(g, user):
    """Public listings filtered and sorted as asked in `g` (a QueryDict or dict). Used by the For sale page and the app."""
    from django.db.models import Q
    base = public_qs()
    q = base.prefetch_related("units", "documents", "payments").select_related("owner")
    area, region, city = str(g.get("q", "")).strip(), g.get("region", ""), g.get("city", "")
    if area:
        q = q.filter(Q(address__icontains=area) | Q(development__icontains=area) | Q(listing_title__icontains=area) | Q(city__icontains=area))
    if region:
        q = q.filter(region=region)
    if city:
        q = q.filter(city=city)
    kind = g.get("type", "")
    if kind:
        q = q.filter(units__unit_type__icontains=kind).distinct()
    seller = str(g.get("seller", ""))
    if seller.isdigit():
        q = q.filter(owner_id=int(seller), owner__show_in_directory=True)
    if g.get("handover") == "ready":
        q = q.filter(construction="Completed")
    elif g.get("handover") == "building":
        q = q.exclude(construction="Completed")
    if g.get("furnishing") in ("unfurnished", "semi", "furnished"):
        q = q.filter(furnishing=g["furnishing"])
    if g.get("finishing"):
        q = q.filter(finishing=g["finishing"])
    if g.get("clean"):
        q = q.filter(mortgaged=False, disputes=False)
    saved_ids = set(user.favourites.values_list("property_id", flat=True)) if user is not None and user.is_authenticated else set()
    if g.get("saved") and user is not None and user.is_authenticated:
        q = q.filter(pk__in=saved_ids)
    items = list(q.order_by("-listed_at"))
    for p in items:
        p.v = valuate(p)
        p.saved = p.pk in saved_ids
    if g.get("deals"):
        items = [p for p in items if p.v["discount"]]

    def num(name):
        try:
            return Decimal(str(g.get(name, "")).replace(",", "").strip())
        except (InvalidOperation, ValueError):
            return None
    pmin, pmax, beds, smin = num("pmin"), num("pmax"), num("beds"), num("smin")
    if pmin is not None:
        items = [p for p in items if p.v["price"] >= pmin]
    if pmax is not None:
        items = [p for p in items if p.v["price"] <= pmax]
    if beds is not None:
        items = [p for p in items if (p.unit_summary()["beds"] or 0) >= beds]
    if smin is not None:
        items = [p for p in items if (p.unit_summary()["size"] or 0) >= smin]
    sort = g.get("sort", "new")
    far = date.max
    keys = {"cheap": lambda p: p.v["price"], "dear": lambda p: -p.v["price"], "deal": lambda p: -p.v["discount_pct"],
            "soon": lambda p: (p.construction != "Completed", p.delivery_date or far), "viewed": lambda p: -p.listing_views,
            "inst": lambda p: p.v["remaining"]}
    if sort in keys:
        items.sort(key=keys[sort])
    items.sort(key=lambda p: not p.is_featured)          # featured homes first, keeping the chosen order within each group
    return items


def sort_choices():
    return [("new", _("Newest first")), ("cheap", _("Lowest price")), ("dear", _("Highest price")), ("deal", _("Biggest discount")),
            ("inst", _("Least left to pay the developer")), ("soon", _("Ready soonest")), ("viewed", _("Most viewed"))]


KINDS = ["Apartment", "Studio", "Chalet", "Villa", "Townhouse", "Twin house", "Duplex", "Penthouse", "Office", "Shop", "Clinic",
         "Warehouse", "Land", "Whole building"]


def browse(request):
    from apps.properties.models import REGIONS
    base = public_qs()
    g = request.GET
    area, region, city, kind = g.get("q", "").strip(), g.get("region", ""), g.get("city", ""), g.get("type", "")
    seller = g.get("seller", "")
    sort = g.get("sort", "new")
    items = search(g, request.user)
    compare = request.session.get("compare", [])
    used = set(base.values_list("region", flat=True))
    cities = sorted({c for c in (base.filter(region=region) if region else base).values_list("city", flat=True) if c})
    return render(request, "listings/browse.html", {
        "items": items, "area": area, "deals": request.GET.get("deals"), "region": region, "city": city, "kind": kind,
        "sort": sort, "saved": request.GET.get("saved"), "compare": compare, "f": g,
        "finishings": [(k, v) for k, v in FINISHING if k], "seller_user": _directory().filter(pk=int(seller)).first() if seller.isdigit() else None, "sorts": sort_choices(),
        "regions": [(k, l) for k, l in REGIONS if k and k in used], "cities": cities,
        "kinds": KINDS})


def detail(request, public_id):
    p = get_object_or_404(public_qs().prefetch_related("units", "documents"), public_id=public_id)
    form = EnquiryForm(request.POST or None)
    if request.method == "POST" and form.is_valid() and not form.cleaned_data.get("website"):
        from apps.core.security import throttled
        if throttled(request, "enquiry", 5, 3600) or throttled(request, f"enquiry:{p.pk}", 2, 3600):
            messages.error(request, _("Too many messages from this connection. Please try again in an hour."))
            return redirect("listings:detail", public_id=p.public_id)
        e = form.save(commit=False)
        e.property = p
        e.save()
        to = p.owner.contact_email or p.owner.email
        from apps.siteadmin import notify
        notify.to_email(to, lambda: (_("New enquiry about %(t)s") % {"t": p.listing_title or p.display_name},
                                     render_to_string("emails/enquiry.txt", {"e": e, "p": p, "site": settings.SITE_URL})),
                        lang=notify.lang_of(p.owner))
        messages.success(request, _("Thank you — your message is on its way to the owner."))
        return redirect("listings:detail", public_id=p.public_id)
    if request.method == "GET" and p.owner_id != getattr(request.user, "pk", None):
        from django.db.models import F
        Property.objects.filter(pk=p.pk).update(listing_views=F("listing_views") + 1)
    similar = [x for x in public_qs().filter(region=p.region).exclude(pk=p.pk).prefetch_related("units", "documents", "payments")
               .order_by("-listed_at")[:3]] if p.region else []
    for x in similar:
        x.v = valuate(x)
    return render(request, "listings/detail.html", {"p": p, "form": form, "v": valuate(p), "facts": p.listing_facts(), "similar": similar,
                                                    "saved": request.user.is_authenticated and p.favourites.filter(user=request.user).exists(),
                                                    "in_compare": str(p.public_id) in request.session.get("compare", []),
                                                    "share_url": request.build_absolute_uri(),
                                                    "photos": p.documents.filter(is_photo=True, public=True).order_by("-is_cover", "-created")})


def photo(request, pk):
    d = get_object_or_404(Document, pk=pk, is_photo=True, public=True, property__in=public_qs())
    from apps.core.security import serve
    return serve(d.file, d.name, public=True)


@login_required
def verify_file(request, pk, which):
    v = get_object_or_404(SellerVerification, pk=pk)
    if not (request.user.is_staff or v.user_id == request.user.id) or which not in ("id", "ownership"):
        raise PermissionDenied
    f = v.id_file if which == "id" else v.ownership_file
    from apps.core.security import serve
    return serve(f)


@login_required
def favourite(request, public_id):
    """Save a listing to come back to, or remove it again."""
    from apps.core.security import safe_redirect

    from .models import Favourite
    p = get_object_or_404(public_qs(), public_id=public_id)
    if request.method == "POST":
        fav = Favourite.objects.filter(user=request.user, property=p)
        if fav.exists():
            fav.delete()
            messages.info(request, _("Removed from your saved homes."))
        else:
            Favourite.objects.create(user=request.user, property=p)
            messages.success(request, _("Saved — find it under “Saved homes” on the For sale page."))
    return safe_redirect(request, request.POST.get("next"), "listings:browse")


# ---------------------------------------------------------------- compare, map, directory


def _compare_max():
    from apps.siteadmin.models import SiteSettings
    return SiteSettings.get().compare_max or 4


def compare_toggle(request, public_id):
    """Add a listing to the comparison list (kept in the visitor's session), or take it off again."""
    from apps.core.security import safe_redirect
    p = get_object_or_404(public_qs(), public_id=public_id)
    if request.method == "POST":
        lst = [x for x in request.session.get("compare", []) if x]
        key = str(p.public_id)
        if key in lst:
            lst.remove(key)
        elif len(lst) >= _compare_max():
            messages.info(request, _("You can compare up to %(n)s homes. Remove one first.") % {"n": _compare_max()})
        else:
            lst.append(key)
        request.session["compare"] = lst
    return safe_redirect(request, request.POST.get("next"), "listings:compare")


def compare(request):
    keys = request.session.get("compare", [])
    if request.method == "POST" and request.POST.get("clear"):
        request.session["compare"] = []
        return redirect("listings:browse")
    by = {str(p.public_id): p for p in public_qs().filter(public_id__in=keys).prefetch_related("units", "documents", "payments")}
    items = [by[k] for k in keys if k in by]
    for p in items:
        p.v, p.facts, p.us = valuate(p), p.listing_facts(), p.unit_summary()
    facilities = sorted({f for p in items for f in (p.facilities or [])})
    return render(request, "listings/compare.html", {"items": items, "facilities": facilities})


def map_points(region=""):
    """Every public listing that has a map position, as small dicts for the interactive map."""
    q = public_qs().exclude(latitude__isnull=True).prefetch_related("units", "documents", "payments")
    if region:
        q = q.filter(region=region)
    pts = []
    for p in q:
        v = valuate(p)
        cover = p.cover_photo()
        pts.append({"lat": float(p.latitude), "lon": float(p.longitude), "t": p.listing_title or p.display_name,
                    "p": f"{v['sym']}{v['price_foreign']:,.0f}", "u": reverse("listings:detail", args=[p.public_id]),
                    "img": reverse("listings:photo", args=[cover.pk]) if cover else "", "where": p.city or "",
                    "f": p.is_featured})
    return pts


def listing_map(request):
    """All homes for sale on one interactive map of Egypt, with governorates and city zones."""
    region = request.GET.get("region", "")
    pts = map_points(region)
    from apps.properties.models import REGIONS
    return render(request, "listings/map.html", {"points": pts, "n": len(pts), "region": region,
                                                 "regions": [(k, l) for k, l in REGIONS if k]})


def _directory():
    from apps.accounts.models import User
    return User.objects.filter(is_active=True, show_in_directory=True)


def directory(request):
    """Brokers, companies and developers who chose to be listed, with their live listings."""
    from django.db.models import Count, Q
    kind = request.GET.get("kind", "")
    city = request.GET.get("city", "").strip()
    pub = Q(properties__is_listed=True, properties__listing_status="approved")
    qs = _directory().annotate(n=Count("properties", filter=pub)).select_related("seller")
    if kind in ("broker", "company", "individual"):
        qs = qs.filter(account_type=kind)
    if city:
        qs = qs.filter(Q(city__icontains=city) | Q(coverage_areas__icontains=city))
    people = sorted(qs, key=lambda u: (-u.n, u.company_name or u.display_name))
    return render(request, "listings/directory.html", {"people": people, "kind": kind, "city": city})


def zones_json(request, level):
    """Governorates or city zones for the interactive map (as edited by the admins)."""
    from django.http import Http404, JsonResponse

    from .zones import geojson
    if level not in ("gov", "zone"):
        raise Http404
    resp = JsonResponse(geojson(level), json_dumps_params={"ensure_ascii": False, "separators": (",", ":")})
    resp["Cache-Control"] = "public, max-age=300"
    return resp
