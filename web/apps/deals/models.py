"""Messages between a buyer and the owner of a listed property, kept as a permanent record.

Nothing here can be edited or deleted by either side. Every entry stores who sent it, when (server time),
and a fingerprint that also covers the entry before it, so any later change to the record would show.
Offers are structured (price, deposit, terms, valid-until) and are accepted or declined explicitly,
with the accepting person's password re-entered at that moment.
"""
import hashlib
from datetime import timezone as _tz
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.properties.models import Property

GENESIS = "0" * 64
_prop = property          # Thread has a field called "property", which hides the built-in inside that class


class Thread(models.Model):
    property = models.ForeignKey(Property, on_delete=models.PROTECT, related_name="threads")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="buying_threads")
    created = models.DateTimeField(auto_now_add=True)
    last_at = models.DateTimeField(default=timezone.now, db_index=True)
    seller_read_at = models.DateTimeField(null=True, blank=True)
    buyer_read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("property", "buyer")]
        ordering = ["-last_at"]

    @_prop
    def seller(self):
        return self.property.owner

    @_prop
    def ref(self):
        return f"M-{self.pk:06d}"

    def other(self, user):
        return self.buyer if user.pk == self.property.owner_id else self.property.owner

    def role(self, user):
        return "seller" if user.pk == self.property.owner_id else "buyer" if user.pk == self.buyer_id else ""

    def unread_for(self, user):
        seen = self.seller_read_at if self.role(user) == "seller" else self.buyer_read_at
        q = self.messages.exclude(sender=user)
        return q.filter(created__gt=seen).count() if seen else q.count()

    def verify(self):
        """True when every entry's fingerprint still matches its content and its place in the chain."""
        prev = GENESIS
        for m in self.messages.order_by("pk"):
            if m.prev_hash != prev or m.hash != m.compute_hash():
                return False
            prev = m.hash
        return True

    def agreed(self):
        return self.messages.filter(kind="accept").select_related("ref_offer", "sender").order_by("-pk").first()


class Message(models.Model):
    KINDS = [("text", _("Message")), ("offer", _("Offer")), ("accept", _("Offer accepted")), ("decline", _("Offer declined")),
             ("withdraw", _("Offer withdrawn"))]
    thread = models.ForeignKey(Thread, on_delete=models.PROTECT, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=8, choices=KINDS, default="text")
    body = models.TextField(max_length=4000, blank=True)
    price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, blank=True)
    deposit = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    ref_offer = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="responses")
    created = models.DateTimeField(default=timezone.now)
    ip = models.CharField(max_length=64, blank=True)
    agent = models.CharField(max_length=200, blank=True)
    sender_name = models.CharField(max_length=200, blank=True)      # name and email as they were at the time
    sender_email = models.CharField(max_length=254, blank=True)
    prev_hash = models.CharField(max_length=64)
    hash = models.CharField(max_length=64, db_index=True)

    class Meta:
        ordering = ["pk"]

    def canonical(self):
        def d(v):
            return "" if v is None else str(Decimal(v).quantize(Decimal("0.01")))
        return "|".join([self.prev_hash, str(self.thread_id), str(self.sender_id), self.created.astimezone(_tz.utc).isoformat(timespec="microseconds"),
                         self.kind, self.body.replace("\r\n", "\n"), d(self.price), self.currency, d(self.deposit),
                         self.valid_until.isoformat() if self.valid_until else "", str(self.ref_offer_id or ""),
                         self.sender_name, self.sender_email])

    def compute_hash(self):
        return hashlib.sha256(self.canonical().encode("utf-8")).hexdigest()

    def save(self, *a, **k):
        if self.pk:
            raise ValueError("Messages are a permanent record and cannot be changed.")
        last = Message.objects.filter(thread_id=self.thread_id).order_by("-pk").first()
        self.prev_hash = last.hash if last else GENESIS
        self.created = timezone.now()
        self.hash = self.compute_hash()
        super().save(*a, **k)

    def delete(self, *a, **k):
        raise ValueError("Messages are a permanent record and cannot be deleted.")

    @property
    def status(self):
        """For an offer: open / accepted / declined / withdrawn / expired."""
        if self.kind != "offer":
            return ""
        r = self.responses.order_by("pk").first()
        if r:
            return {"accept": "accepted", "decline": "declined", "withdraw": "withdrawn"}[r.kind]
        if self.valid_until and self.valid_until < timezone.localdate():
            return "expired"
        return "open"
