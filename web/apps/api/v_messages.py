"""Conversations between buyers and owners (a permanent record), and the poll the app uses for notifications."""
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.core.security import throttled
from apps.deals import views as dv
from apps.deals.models import Message, Thread

from .base import ApiError, absolute, api, body


def _msg(m, me):
    return {"id": m.pk, "kind": m.kind, "kind_label": str(m.get_kind_display()), "mine": m.sender_id == me.pk, "sender": m.sender_name,
            "body": m.body, "price": m.price, "currency": m.currency, "deposit": m.deposit, "valid_until": m.valid_until,
            "status": m.status, "ref_offer": m.ref_offer_id, "created": m.created}


def _row(t, user):
    last = t.messages.order_by("-pk").first()
    other = t.other(user)
    cover = t.property.cover_photo()
    from django.urls import reverse
    return {"id": t.pk, "ref": t.ref, "title": t.property.listing_title or t.property.display_name, "role": t.role(user),
            "other": other.company_name or other.display_name, "unread": t.unread_for(user), "last_at": t.last_at,
            "last": (last.body[:140] or str(last.get_kind_display())) if last else "", "agreed": bool(t.agreed()),
            "listing": str(t.property.public_id), "photo": absolute(reverse("listings:photo", args=[cover.pk])) if cover else ""}


@api()
def threads(request):
    return {"threads": [_row(t, request.user) for t in dv._mine(request.user).prefetch_related("property__documents")[:200]]}


@api(methods=("GET", "POST"))
def thread(request, pk):
    t = get_object_or_404(Thread.objects.select_related("property", "property__owner", "buyer"), pk=pk)
    me = t.role(request.user)
    if not me:
        raise ApiError("Not found.", 404)
    if request.method == "POST":
        d = body(request)
        act = d.get("action", "text")
        if throttled(request, "deal_msg", 40, 3600):
            raise ApiError(_("That's a lot of messages in a short time. Please wait a little and try again."), 429)
        if act == "text":
            text = str(d.get("body") or "").strip()[:4000]
            if not text:
                raise ApiError(_("Write a message first."))
            dv._post(request, t, "text", body=text)
        elif act == "offer":
            price, dep = dv._money(d.get("price")), dv._money(d.get("deposit"))
            cur = d.get("currency") if d.get("currency") in ("EGP", "USD", "GBP", "EUR") else "EGP"
            until = None
            if d.get("valid_until"):
                from datetime import date
                try:
                    until = date.fromisoformat(str(d["valid_until"]))
                except ValueError:
                    raise ApiError(_("Please enter a valid date."))
            if not price:
                raise ApiError(_("Please enter the price you are offering."))
            if until and until < timezone.localdate():
                raise ApiError(_("The valid-until date is in the past."))
            if not d.get("confirm"):
                raise ApiError(_("Please tick the box to confirm you mean this offer."))
            dv._post(request, t, "offer", body=str(d.get("body") or "").strip()[:4000], price=price, currency=cur, deposit=dep, valid_until=until)
        elif act in ("decline", "withdraw"):
            offer = get_object_or_404(Message, pk=d.get("offer"), thread=t, kind="offer")
            if offer.status != "open":
                raise ApiError(_("That offer is no longer open."))
            if act == "withdraw" and offer.sender_id != request.user.pk:
                raise ApiError(_("Only the person who made the offer can withdraw it."))
            if act == "decline" and offer.sender_id == request.user.pk:
                raise ApiError(_("You can't answer your own offer — the other person has to."))
            dv._post(request, t, act, ref_offer=offer, body=str(d.get("body") or "").strip()[:1000],
                     price=offer.price, currency=offer.currency, deposit=offer.deposit)
        else:
            raise ApiError("Unknown action.")
    now = timezone.now()
    Thread.objects.filter(pk=t.pk).update(**({"seller_read_at": now} if me == "seller" else {"buyer_read_at": now}))
    msgs = list(t.messages.select_related("sender", "ref_offer").prefetch_related("responses"))
    other = t.other(request.user)
    open_offer = next((m for m in reversed(msgs) if m.kind == "offer" and m.status == "open"), None)
    return {"id": t.pk, "ref": t.ref, "role": me, "title": t.property.listing_title or t.property.display_name,
            "other": other.company_name or other.display_name, "listing": str(t.property.public_id),
            "messages": [_msg(m, request.user) for m in msgs], "open_offer": _msg(open_offer, request.user) if open_offer else None,
            "can_accept": bool(open_offer and open_offer.sender_id != request.user.pk), "agreed": bool(t.agreed()),
            "web": {"thread": f"/messages/{t.pk}/", "record": f"/messages/{t.pk}/record/"}}


@api()
def poll(request):
    """What the app's background check needs: new messages since `since` (a message id) and payments due soon."""
    from apps.properties import services
    try:
        since = int(request.GET.get("since", 0))
    except ValueError:
        since = 0
    mine = dv._mine(request.user)
    new = (Message.objects.filter(thread__in=mine, pk__gt=since).exclude(sender=request.user)
           .select_related("thread", "thread__property").order_by("pk")[:20])
    al = services.alerts(request.user)
    latest = Message.objects.filter(thread__in=mine).order_by("-pk").values_list("pk", flat=True).first() or 0
    return {"latest": latest, "unread": dv.unread_count(request.user),
            "messages": [{"id": m.pk, "thread": m.thread_id, "sender": m.sender_name, "kind": str(m.get_kind_display()),
                          "body": m.body[:200], "title": m.thread.property.listing_title or m.thread.property.display_name} for m in new],
            "overdue": len(al["overdue"]), "soon": [{"id": x.pk, "property": x.property.display_name, "due_date": x.due_date,
                                                     "remaining": x.remaining, "days": x.days_to_due} for x in al["soon"][:10]]}
