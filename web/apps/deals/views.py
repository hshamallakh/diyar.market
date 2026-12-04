from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.security import client_ip, throttled
from apps.siteadmin import notify

from .models import Message, Thread


def _mine(user):
    return Thread.objects.filter(Q(buyer=user) | Q(property__owner=user)).select_related("property", "property__owner", "buyer")


def unread_count(user):
    return sum(t.unread_for(user) for t in _mine(user)[:200])


def _legal_name(user):
    sv = getattr(user, "seller", None)
    return (getattr(sv, "legal_name", "") or user.display_name or "").strip()[:200]


def _post(request, thread, kind, **fields):
    with transaction.atomic():
        Thread.objects.select_for_update().get(pk=thread.pk)          # one writer at a time keeps the chain in order
        m = Message(thread=thread, sender=request.user, kind=kind, ip=client_ip(request), agent=request.META.get("HTTP_USER_AGENT", "")[:200],
                    sender_name=_legal_name(request.user), sender_email=request.user.email, **fields)
        m.save()
        now = timezone.now()
        Thread.objects.filter(pk=thread.pk).update(last_at=now, **({"seller_read_at": now} if thread.role(request.user) == "seller" else {"buyer_read_at": now}))
    other = thread.other(request.user)
    title = thread.property.listing_title or thread.property.display_name

    def _msg():          # built separately in each recipient's own language
        lines = [f"{m.get_kind_display()} — {m.sender_name}", ""]
        if m.price is not None:
            lines.append(f"{_('Price')}: {m.currency} {m.price:,.2f}")
        if m.deposit is not None:
            lines.append(f"{_('Deposit')}: {m.currency} {m.deposit:,.2f}")
        if m.valid_until:
            lines.append(f"{_('Valid until')}: {m.valid_until:%d/%m/%Y}")
        if m.body:
            lines += ["", m.body]
        lines += ["", f"{_('Reference')}: {thread.ref} · {m.created:%d/%m/%Y %H:%M:%S %Z}", f"{_('Fingerprint')}: {m.hash}"]
        return _("%(ref)s · %(kind)s about “%(t)s”") % {"ref": thread.ref, "kind": m.get_kind_display(), "t": title}, "\n".join(lines)
    # both people get a copy by email, so each holds the record independently of the website
    for u in (other, request.user):
        notify.to_user(u, _msg, path=f"/messages/{thread.pk}/")
    return m


@login_required
def inbox(request):
    rows = []
    for t in _mine(request.user)[:200]:
        rows.append({"t": t, "other": t.other(request.user), "role": t.role(request.user), "unread": t.unread_for(request.user),
                     "last": t.messages.order_by("-pk").first(), "agreed": t.agreed()})
    return render(request, "deals/inbox.html", {"rows": rows})


@login_required
def start(request, public_id):
    """A signed-in buyer opens (or returns to) their conversation with the owner of a listing."""
    from allauth.account.models import EmailAddress

    from apps.listings.views import public_qs
    p = get_object_or_404(public_qs(), public_id=public_id)
    if p.owner_id == request.user.pk:
        messages.info(request, _("This is your own listing — buyers' messages appear under Messages."))
        return redirect("deals:inbox")
    if not EmailAddress.objects.filter(user=request.user, verified=True).exists():
        messages.error(request, _("Please confirm your email address first, so the owner knows who they are talking to."))
        return redirect("listings:detail", public_id=public_id)
    t, _new = Thread.objects.get_or_create(property=p, buyer=request.user)
    return redirect("deals:thread", pk=t.pk)


def _thread(request, pk, staff_ok=False):
    t = get_object_or_404(Thread.objects.select_related("property", "property__owner", "buyer"), pk=pk)
    if not t.role(request.user) and not (staff_ok and request.user.is_staff):
        raise Http404
    return t


def _money(v):
    try:
        d = Decimal(str(v).replace(",", "").strip())
        return d if d > 0 else None
    except (InvalidOperation, ValueError):
        return None


@login_required
def thread(request, pk):
    t = _thread(request, pk)
    me = t.role(request.user)
    if request.method == "POST":
        act = request.POST.get("action", "text")
        if throttled(request, "deal_msg", 40, 3600):
            messages.error(request, _("That's a lot of messages in a short time. Please wait a little and try again."))
            return redirect("deals:thread", pk=t.pk)
        if act == "text":
            body = (request.POST.get("body") or "").strip()[:4000]
            if body:
                _post(request, t, "text", body=body)
        elif act == "offer":
            price, dep = _money(request.POST.get("price")), _money(request.POST.get("deposit"))
            cur = request.POST.get("currency") if request.POST.get("currency") in ("EGP", "USD", "GBP", "EUR") else "EGP"
            until = None
            try:
                from datetime import date
                until = date.fromisoformat(request.POST.get("valid_until") or "")
            except ValueError:
                pass
            if not price:
                messages.error(request, _("Please enter the price you are offering."))
            elif until and until < timezone.localdate():
                messages.error(request, _("The valid-until date is in the past."))
            elif not request.POST.get("confirm"):
                messages.error(request, _("Please tick the box to confirm you mean this offer."))
            else:
                _post(request, t, "offer", body=(request.POST.get("body") or "").strip()[:4000], price=price, currency=cur, deposit=dep, valid_until=until)
                messages.success(request, _("Your offer has been sent and recorded."))
        elif act in ("accept", "decline", "withdraw"):
            offer = get_object_or_404(Message, pk=request.POST.get("offer"), thread=t, kind="offer")
            if offer.status != "open":
                messages.error(request, _("That offer is no longer open."))
            elif act == "withdraw" and offer.sender_id != request.user.pk:
                messages.error(request, _("Only the person who made the offer can withdraw it."))
            elif act in ("accept", "decline") and offer.sender_id == request.user.pk:
                messages.error(request, _("You can't answer your own offer — the other person has to."))
            elif act == "accept" and not (request.POST.get("agree") and request.user.check_password(request.POST.get("password") or "")):
                messages.error(request, _("To accept, tick the box and enter your password — that confirms it is really you."))
            else:
                _post(request, t, act, ref_offer=offer, body=(request.POST.get("body") or "").strip()[:1000],
                      price=offer.price, currency=offer.currency, deposit=offer.deposit)
                if act == "accept":
                    messages.success(request, _("Accepted and recorded. You can print the agreement record below."))
        return redirect("deals:thread", pk=t.pk)
    now = timezone.now()
    Thread.objects.filter(pk=t.pk).update(**({"seller_read_at": now} if me == "seller" else {"buyer_read_at": now}))
    msgs = list(t.messages.select_related("sender", "ref_offer").prefetch_related("responses"))
    return render(request, "deals/thread.html", {"t": t, "msgs": msgs, "me": me, "other": t.other(request.user), "agreed": t.agreed(),
                                                 "open_offer": next((m for m in reversed(msgs) if m.kind == "offer" and m.status == "open"), None)})


@login_required
def record(request, pk):
    """Printable record of the whole conversation with its fingerprints; also open to site admins for disputes."""
    t = _thread(request, pk, staff_ok=True)
    msgs = list(t.messages.select_related("sender", "ref_offer"))
    return render(request, "deals/record.html", {"t": t, "msgs": msgs, "ok": t.verify(), "agreed": t.agreed(), "site": settings.SITE_URL,
                                                 "last": msgs[-1] if msgs else None, "now": timezone.now()})
