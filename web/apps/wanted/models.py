"""Buyers' requests ("I'm looking for…") and service requests (valuation, finance, help selling)."""
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.properties.models import REGIONS

KINDS = [("buy", _("I want to buy")), ("valuation", _("Value my home")), ("finance", _("Help me with a mortgage / finance")),
         ("sell_help", _("Help me sell my home (resale / tanazul)")), ("legal", _("Check the papers with a solicitor"))]
SERVICE_KINDS = {"valuation", "finance", "sell_help", "legal"}
TYPES = [("", _("Any")), ("apartment", _("Apartment")), ("villa", _("Villa / twin / townhouse")), ("chalet", _("Chalet (coast)")),
         ("commercial", _("Office / shop / clinic")), ("land", _("Land"))]
STATUS = [("open", _("Open")), ("done", _("Found / done")), ("closed", _("Closed"))]


class WantedRequest(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="wanted")
    kind = models.CharField(_("what do you need?"), max_length=12, choices=KINDS, default="buy")
    type = models.CharField(_("type of home"), max_length=12, choices=TYPES, blank=True)
    region = models.CharField(_("region"), max_length=20, choices=REGIONS, blank=True)
    area = models.CharField(_("area or compound"), max_length=120, blank=True)
    budget = models.DecimalField(_("budget (E£)"), max_digits=14, decimal_places=0, null=True, blank=True)
    bedrooms = models.PositiveSmallIntegerField(_("bedrooms (at least)"), null=True, blank=True)
    ready_only = models.BooleanField(_("ready to move in only"), default=False)
    notes = models.TextField(_("anything else?"), max_length=1500, blank=True)
    name = models.CharField(_("your name"), max_length=120)
    phone = models.CharField(_("phone / WhatsApp"), max_length=40, blank=True)
    email = models.EmailField(_("email"))
    consent = models.BooleanField(default=False)
    status = models.CharField(max_length=8, choices=STATUS, default="open", db_index=True)
    created = models.DateTimeField(default=timezone.now, db_index=True)
    ip = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return f"R-{self.pk:05d} {self.get_kind_display()}"

    @property
    def ref(self):
        return f"R-{self.pk:05d}"

    @property
    def is_service(self):
        return self.kind in SERVICE_KINDS
