from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.core.security import client_ip, throttled
from apps.siteadmin import notify

from .forms import WantedForm
from .models import KINDS, SERVICE_KINDS, WantedRequest


def _open_buy():
    return WantedRequest.objects.filter(kind="buy", status="open")


def board(request):
    """What buyers are looking for. Everyone can read it (no phone or email shown); sellers answer with one of their homes."""
    qs = _open_buy()
    region = request.GET.get("region", "")
    if region:
        qs = qs.filter(region=region)
    mine = []
    if request.user.is_authenticated:
        from apps.listings.views import public_qs
        mine = list(public_qs().filter(owner=request.user))
    from apps.properties.models import REGIONS
    return render(request, "wanted/board.html", {"items": qs[:200], "region": region, "regions": REGIONS[1:], "my_listings": mine})


def new(request):
    kind = request.GET.get("kind", "buy")
    initial = {"kind": kind if kind in dict(KINDS) else "buy"}
    for k in ("region", "type", "area"):
        if request.GET.get(k):
            initial[k] = request.GET[k]
    if request.user.is_authenticated:
        initial.update(name=request.user.display_name, email=request.user.email, phone=getattr(request.user, "phone", "") or "")
    form = WantedForm(request.POST or None, initial=initial)
    if request.method == "POST":
        if throttled(request, "wanted", 5, 3600, per_user=False):
            messages.error(request, _("Too many requests from here — please try again in an hour."))
            return redirect("wanted:board")
        if form.is_valid():
            w = form.save(commit=False)
            w.user = request.user if request.user.is_authenticated else None
            w.ip = client_ip(request)
            w.save()
            def _msg():
                rows = []
                for n in ("kind", "type", "region", "area", "budget", "bedrooms", "name", "phone", "email", "notes"):
                    v = getattr(w, f"get_{n}_display")() if hasattr(w, f"get_{n}_display") else getattr(w, n)
                    if v not in ("", None):
                        rows.append(f"{str(WantedRequest._meta.get_field(n).verbose_name).capitalize()}: {v}")
                return _("New request %(ref)s — %(k)s") % {"ref": w.ref, "k": w.get_kind_display()}, "\n".join(rows)
            notify.to_admins(_msg, path="/requests/console/")
            if w.is_service:
                messages.success(request, _("Thank you — we have your request (%(ref)s) and will call you within one working day.") % {"ref": w.ref})
            else:
                messages.success(request, _("Your request %(ref)s is on the board. Sellers with a matching home will message you here.") % {"ref": w.ref})
            return redirect("wanted:mine" if request.user.is_authenticated else "wanted:board")
    return render(request, "wanted/new.html", {"form": form, "service": initial["kind"] in SERVICE_KINDS})


@login_required
def mine(request):
    return render(request, "wanted/mine.html", {"items": request.user.wanted.all()})


@login_required
@require_POST
def set_status(request, pk):
    w = get_object_or_404(WantedRequest, pk=pk)
    if w.user_id != request.user.pk and not request.user.is_staff:
        return redirect("wanted:board")
    st = request.POST.get("status")
    if st in ("open", "done", "closed"):
        w.status = st
        w.save(update_fields=["status"])
    return redirect("wanted:console" if request.user.is_staff and w.user_id != request.user.pk else "wanted:mine")


@login_required
@require_POST
def offer(request, pk):
    """A seller answers a buyer's request with one of their listed homes: this opens the recorded conversation."""
    from apps.deals.models import Thread
    from apps.deals.views import _post
    from apps.listings.views import public_qs
    w = get_object_or_404(_open_buy(), pk=pk)
    if not w.user_id:
        messages.error(request, _("This request was sent without an account, so we pass matches on by phone — contact us."))
        return redirect("wanted:board")
    if w.user_id == request.user.pk:
        return redirect("wanted:board")
    p = get_object_or_404(public_qs().filter(owner=request.user), public_id=request.POST.get("listing"))
    if throttled(request, "wanted-offer", 30, 3600):
        messages.error(request, _("Too many answers in a short time — please wait a little."))
        return redirect("wanted:board")
    t, _new = Thread.objects.get_or_create(property=p, buyer=w.user)
    note = (request.POST.get("note") or "").strip()[:1500]
    _post(request, t, "text", body=_("About your request %(ref)s: this home may suit you.") % {"ref": w.ref} + (f"\n\n{note}" if note else ""))
    messages.success(request, _("Sent. The buyer can reply under Messages."))
    return redirect("deals:thread", pk=t.pk)


@staff_member_required(login_url="account_login")
def console(request):
    kind = request.GET.get("kind", "")
    st = request.GET.get("status", "open")
    qs = WantedRequest.objects.all()
    if kind:
        qs = qs.filter(kind=kind)
    if st:
        qs = qs.filter(status=st)
    from apps.siteadmin.models import SiteSettings
    from apps.siteadmin.views import SECTIONS
    return render(request, "wanted/console.html", {"items": qs[:300], "kind": kind, "status": st, "kinds": KINDS, "section": "requests",
                                                   "conf": SiteSettings.get(), "sections": [(k, i, _(str(v))) for k, i, v in SECTIONS]})
