from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _

from apps.listings.views import public_qs
from apps.properties.models import REGIONS, Document, Property
from apps.siteadmin import notify

from .forms import RequestForm, ReviewForm, SolicitorUpdateForm
from .models import SERVICES, LegalRequest, Review, Solicitor

SHARED_TYPES = {"Contract", "Master plan", "Layout plan", "Floor plan", "Payment receipts", "Reservation form",
                "Title deed / registration", "Handover documents"}


def _approved():
    return Solicitor.objects.filter(approved=True).annotate(avg=Avg("reviews__rating", filter=Q(reviews__approved=True)),
                                                            n=Count("reviews", filter=Q(reviews__approved=True)))


def index(request):
    qs, region, service = _approved(), request.GET.get("region", ""), request.GET.get("service", "")
    if region:
        qs = qs.filter(region=region)
    rows = [s for s in qs.order_by("-avg", "name") if not service or service in (s.services or [])]
    ctx = {"rows": rows, "region": region, "service": service, "services": SERVICES,
           "regions": [(k, l) for k, l in REGIONS if k and Solicitor.objects.filter(approved=True, region=k).exists()],
           "for_property": request.GET.get("property", ""), "for_listing": request.GET.get("listing", "")}
    return render(request, "legal/index.html", ctx)


def detail(request, pk):
    s = get_object_or_404(_approved(), pk=pk)
    reviews = s.reviews.filter(approved=True).select_related("user")
    can_review = None
    if request.user.is_authenticated and not s.reviews.filter(user=request.user).exists():
        can_review = s.requests.filter(user=request.user, status="done").first()
    form = ReviewForm(request.POST or None) if can_review else None
    if form and request.method == "POST" and form.is_valid():
        r = form.save(commit=False)
        r.solicitor, r.user, r.request, r.verified = s, request.user, can_review, True
        r.save()
        messages.success(request, _("Thank you for your review."))
        return redirect("legal:detail", pk=s.pk)
    return render(request, "legal/detail.html", {"s": s, "reviews": reviews, "form": form,
                                                 "q": request.GET.urlencode()})


@login_required
def new_request(request, pk):
    s = get_object_or_404(Solicitor, pk=pk, approved=True)
    listing = None
    if request.GET.get("listing"):
        listing = public_qs().filter(public_id=request.GET["listing"]).first()
    initial = {}
    if request.GET.get("property"):
        initial["property"] = request.GET["property"]
    form = RequestForm(request.POST or None, user=request.user, solicitor=s, listing=listing, initial=initial)
    from apps.core.security import throttled as _thr
    if request.method == "POST" and _thr(request, "legalreq", 6, 3600):
        messages.error(request, _("Too many requests in a short time. Please try again later."))
        return redirect("legal:index")
    if request.method == "POST" and form.is_valid():
        r = form.save(commit=False)
        r.user, r.solicitor, r.listing = request.user, s, listing
        if listing:
            r.share_documents = False
        r.save()
        link = settings.SITE_URL + reverse("legal:portal", args=[r.token])
        notify.to_email(s.email, lambda: (_("New request from %(site)s: %(svc)s") % {
            "site": settings.SITE_URL, "svc": r.get_service_display()},
            _("%(name)s (%(email)s, %(phone)s) asks for: %(svc)s.\n\n%(msg)s\n\nOpen the request, see the shared documents and reply here:\n%(link)s") % {
                "name": request.user.full_name or request.user.email, "email": request.user.email, "phone": r.phone or "—",
                "svc": r.get_service_display(), "msg": r.message, "link": link}))
        notify.to_admins(lambda: (_("Solicitor request: %(svc)s") % {"svc": r.get_service_display()}, f"{request.user.email} → {s}"),
                         path="/console/solicitors/")
        messages.success(request, _("Sent to %(s)s. They will contact you; you can follow it under My solicitor requests.") % {"s": s.name})
        return redirect("legal:mine")
    return render(request, "legal/request.html", {"s": s, "form": form, "listing": listing})


@login_required
def mine(request):
    if request.method == "POST":
        r = get_object_or_404(LegalRequest, pk=request.POST.get("id"), user=request.user)
        if r.status in ("new", "accepted"):
            r.status = "cancelled"
            r.save(update_fields=["status"])
            notify.to_email(r.solicitor.email, lambda: (_("Request cancelled"),
                            _("%(u)s cancelled their request (%(svc)s).") % {"u": request.user.email, "svc": r.get_service_display()}))
        return redirect("legal:mine")
    rows = LegalRequest.objects.filter(user=request.user).select_related("solicitor", "property", "listing")
    reviewed = set(Review.objects.filter(user=request.user).values_list("solicitor_id", flat=True))
    return render(request, "legal/mine.html", {"rows": rows, "reviewed": reviewed})


def portal(request, token):
    """The solicitor's page for one request — opened from the emailed link, no account needed."""
    r = get_object_or_404(LegalRequest.objects.select_related("user", "solicitor", "property", "listing"), token=token)
    form = SolicitorUpdateForm(request.POST or None, request.FILES or None, instance=r)
    from apps.core.security import throttled
    if request.method == "POST" and throttled(request, f"portal:{r.pk}", 30, 3600, per_user=False):
        messages.error(request, _("Too many changes in a short time. Please try again later."))
        return redirect("legal:portal", token=token)
    if request.method == "POST" and form.is_valid() and r.status != "cancelled":
        old = LegalRequest.objects.get(pk=r.pk).status
        r = form.save()
        notify.to_user(r.user, lambda: (_("Update from %(s)s: %(st)s") % {"s": r.solicitor.name, "st": r.get_status_display()},
                       (r.solicitor_note or "") + (f"\n\n{_('Fee quoted')}: {r.quote}" if r.quote else "")), path="/solicitors/mine/")
        messages.success(request, _("Saved — the member has been emailed.") if old != r.status or r.solicitor_note else _("Saved."))
        return redirect("legal:portal", token=token)
    docs = []
    if r.property and r.share_documents:
        docs = r.property.documents.filter(is_photo=False, doc_type__in=SHARED_TYPES).order_by("doc_type")
    return render(request, "legal/portal.html", {"r": r, "form": form, "docs": docs})


def portal_doc(request, token, doc):
    r = get_object_or_404(LegalRequest, token=token)
    if not (r.property_id and r.share_documents) or r.status == "cancelled":
        raise Http404
    d = get_object_or_404(Document, pk=doc, property_id=r.property_id, doc_type__in=SHARED_TYPES)
    from apps.core.security import serve
    return serve(d.file, d.name)


def report(request, pk):
    r = get_object_or_404(LegalRequest, pk=pk)
    if not r.report or not (request.user.is_authenticated and (request.user.id == r.user_id or request.user.is_staff)):
        raise PermissionDenied
    from apps.core.security import serve
    return serve(r.report)
