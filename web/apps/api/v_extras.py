"""Property tax calculator, developers' guide, solicitors and the buyers-looking board."""
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _

from apps.core import tax
from apps.core.security import client_ip, throttled
from apps.properties.models import REGIONS

from .base import ApiError, api, body


@api(auth=False)
def tax_calc(request):
    from apps.properties import services
    from apps.properties.utils import parse_amount
    g = request.GET
    res = tax.calc(parse_amount(g.get("mv") or 0) or 0, residential=g.get("use", "res") == "res",
                   primary=g.get("primary") in ("1", "true"), on_time=g.get("ontime", "1") in ("1", "true"))
    mine = []
    if request.user.is_authenticated:
        for p in services.user_properties(request.user):
            t = services.property_tax(p)
            mine.append({"id": p.pk, "name": p.display_name, "annual": t["annual"], "due": t["due"]})
    return {"result": res, "mine": mine,
            "note": _("Estimates only — the Real Estate Tax Authority sets the official market value.")}


@api(auth=False)
def guides(request):
    from django.db.models import Count, Q

    from apps.guide.models import Developer, Project
    region, q = request.GET.get("region", ""), request.GET.get("q", "").strip()
    projects = Project.objects.all()
    if region:
        projects = projects.filter(region=region)
    if q:
        projects = projects.filter(Q(name__icontains=q) | Q(area__icontains=q) | Q(developer__name__icontains=q))
    devs = Developer.objects.filter(active=True, projects__in=projects).distinct().annotate(n=Count("projects", distinct=True))
    counts = dict(Project.objects.values_list("region").annotate(n=Count("id")))
    return {"developers": [{"slug": d.slug, "name": d.name, "projects": d.n, "website": d.website} for d in devs],
            "regions": [{"k": k, "v": str(lbl), "n": counts.get(k, 0)} for k, lbl in REGIONS if k and counts.get(k)]}


@api(auth=False)
def guide(request, slug):
    from apps.guide.models import Developer
    d = get_object_or_404(Developer, slug=slug, active=True)
    return {"slug": d.slug, "name": d.name, "about": d.about, "website": d.website, "hotline": d.hotline, "email": d.email,
            "contact_note": d.contact_note, "checked": d.checked,
            "projects": [{"name": p.name, "region": str(p.get_region_display()) if p.region else "", "area": p.area, "kind": p.kind,
                          "url": p.url} for p in d.projects.all()]}


def _sol(s):
    r = s.rating()
    return {"id": s.pk, "name": s.name, "firm": s.firm, "region": str(s.get_region_display()) if s.region else "", "city": s.city,
            "languages": s.languages, "services": [str(x) for x in s.service_labels()], "rating": r["avg"], "reviews": r["n"],
            "demo": s.is_demo}


@api(auth=False)
def solicitors(request):
    from apps.legal.models import Solicitor
    qs = Solicitor.objects.filter(approved=True)
    if request.GET.get("region"):
        qs = qs.filter(region=request.GET["region"])
    return {"solicitors": [_sol(s) for s in qs]}


@api(auth=False)
def solicitor(request, pk):
    from apps.legal.models import Solicitor
    s = get_object_or_404(Solicitor, pk=pk, approved=True)
    return {**_sol(s), "address": s.address, "phone": s.phone, "whatsapp": s.whatsapp, "website": s.website, "about": s.about,
            "fees": s.fees, "bar_number": s.bar_number,
            "review_list": [{"rating": r.rating, "title": r.title, "text": r.text, "verified": r.verified, "created": r.created,
                             "name": r.user.display_name} for r in s.reviews.filter(approved=True).select_related("user")[:50]],
            "web": {"request": f"/solicitors/{s.pk}/request/"}}


def _want(w, mine=False):
    d = {"id": w.pk, "ref": w.ref, "kind": w.kind, "kind_label": str(w.get_kind_display()), "type": str(w.get_type_display()) if w.type else "",
         "region": str(w.get_region_display()) if w.region else "", "area": w.area, "budget": w.budget, "bedrooms": w.bedrooms,
         "ready_only": w.ready_only, "notes": w.notes, "created": w.created, "status": w.status, "status_label": str(w.get_status_display())}
    if mine:
        d.update(name=w.name, phone=w.phone, email=w.email)
    return d


@api(methods=("GET", "POST"), auth=False)
def wanted(request):
    from apps.siteadmin import notify
    from apps.wanted.forms import WantedForm
    from apps.wanted.models import WantedRequest
    if request.method == "POST":
        if throttled(request, "wanted", 5, 3600, per_user=False):
            raise ApiError(_("Too many requests from here — please try again in an hour."), 429)
        form = WantedForm(body(request))
        if not form.is_valid():
            raise ApiError(_("Please check the form."), 400, fields={k: [str(e) for e in v] for k, v in form.errors.items()})
        w = form.save(commit=False)
        w.user = request.user if request.user.is_authenticated else None
        w.ip = client_ip(request)
        w.save()
        notify.to_admins(lambda: (_("New request %(ref)s — %(k)s") % {"ref": w.ref, "k": w.get_kind_display()},
                                  f"{w.get_kind_display()} · {w.name} · {w.email} · {w.phone}\n{w.notes}"), path="/requests/console/")
        msg = (_("Thank you — we have your request (%(ref)s) and will call you within one working day.") if w.is_service
               else _("Your request %(ref)s is on the board. Sellers with a matching home will message you here.")) % {"ref": w.ref}
        return {"ok": True, "message": msg, "request": _want(w, True)}
    qs = WantedRequest.objects.filter(kind="buy", status="open")
    if request.GET.get("region"):
        qs = qs.filter(region=request.GET["region"])
    return {"items": [_want(w) for w in qs[:200]]}


@api(methods=("GET", "POST"))
def wanted_mine(request):
    from apps.wanted.models import WantedRequest
    if request.method == "POST":
        d = body(request)
        w = get_object_or_404(WantedRequest, pk=d.get("id"), user=request.user)
        if d.get("status") in ("open", "done", "closed"):
            w.status = d["status"]
            w.save(update_fields=["status"])
    return {"items": [_want(w, True) for w in request.user.wanted.all()]}
