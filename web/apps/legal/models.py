import os
import secrets
import uuid

from django.conf import settings
from django.db import models
from django.db.models import Avg, Count
from django.utils.translation import gettext_lazy as _

from apps.properties.models import REGIONS, Property

SERVICES = [("review", _("Contract review")), ("authenticate", _("Contract authentication & registration (Shahr Aqari)")),
            ("buyer", _("Buyer's checks before purchase")), ("poa", _("Power of attorney (Tawkeel)")),
            ("seller", _("Help selling my property"))]


class Solicitor(models.Model):
    """A property lawyer or firm approved by the site admin."""
    name = models.CharField(_("name"), max_length=150)
    firm = models.CharField(_("firm"), max_length=150, blank=True)
    region = models.CharField(_("region"), max_length=20, choices=REGIONS, blank=True)
    city = models.CharField(_("city"), max_length=80, blank=True)
    address = models.CharField(_("office address"), max_length=250, blank=True)
    phone = models.CharField(_("phone"), max_length=60, blank=True)
    whatsapp = models.CharField(_("WhatsApp"), max_length=40, blank=True)
    email = models.EmailField(_("email (requests are sent here)"))
    website = models.URLField(_("website"), blank=True)
    languages = models.CharField(_("languages"), max_length=120, default="Arabic, English")
    services = models.JSONField(_("services"), default=list, blank=True, help_text=_("Codes: review, authenticate, buyer, poa, seller"))
    bar_number = models.CharField(_("Bar Association registration no."), max_length=60, blank=True)
    about = models.TextField(_("about"), blank=True)
    fees = models.CharField(_("fees (guide)"), max_length=200, blank=True)
    approved = models.BooleanField(_("approved — shown on the website"), default=False)
    is_demo = models.BooleanField(_("demo entry"), default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-approved", "name"]

    def __str__(self):
        return self.firm and f"{self.name} — {self.firm}" or self.name

    def service_labels(self):
        d = dict(SERVICES)
        return [d[s] for s in self.services if s in d]

    def rating(self):
        r = self.reviews.filter(approved=True).aggregate(avg=Avg("rating"), n=Count("id"))
        return {"avg": round(r["avg"] or 0, 1), "n": r["n"]}


def report_path(instance, filename):
    return f"legal/r{instance.pk or 'new'}/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()[:10]}"


class LegalRequest(models.Model):
    """A member asks an approved solicitor to review / authenticate a contract, or to check a property before buying."""
    STATUS = [("new", _("Sent to the solicitor")), ("accepted", _("Accepted")), ("progress", _("In progress")),
              ("done", _("Completed")), ("declined", _("Declined")), ("cancelled", _("Cancelled"))]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="legal_requests")
    solicitor = models.ForeignKey(Solicitor, on_delete=models.PROTECT, related_name="requests")
    service = models.CharField(_("service"), max_length=14, choices=SERVICES, default="review")
    property = models.ForeignKey(Property, null=True, blank=True, on_delete=models.SET_NULL, related_name="legal_requests",
                                 help_text=_("Your own property (its contract and plans are shared with the solicitor)."))
    listing = models.ForeignKey(Property, null=True, blank=True, on_delete=models.SET_NULL, related_name="buyer_requests",
                                help_text=_("A property for sale you are thinking of buying."))
    share_documents = models.BooleanField(_("share my contract, plans and receipts with the solicitor"), default=True)
    message = models.TextField(_("message"), blank=True)
    phone = models.CharField(_("phone for the solicitor"), max_length=40, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="new")
    solicitor_note = models.TextField(_("solicitor's note"), blank=True)
    quote = models.CharField(_("fee quoted"), max_length=120, blank=True)
    report = models.FileField(_("report / authenticated document"), upload_to=report_path, blank=True, max_length=300)
    token = models.CharField(max_length=48, unique=True, default=secrets.token_urlsafe)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"{self.get_service_display()} · {self.user} → {self.solicitor}"


class Review(models.Model):
    solicitor = models.ForeignKey(Solicitor, on_delete=models.CASCADE, related_name="reviews")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="solicitor_reviews")
    request = models.OneToOneField(LegalRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name="review")
    rating = models.PositiveSmallIntegerField(_("rating"), choices=[(i, "★" * i) for i in range(5, 0, -1)])
    title = models.CharField(_("title"), max_length=120)
    text = models.TextField(_("your review"))
    verified = models.BooleanField(default=False, help_text="Written after a completed request through this site.")
    approved = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]
        constraints = [models.UniqueConstraint(fields=["solicitor", "user"], name="one_review_per_solicitor")]
