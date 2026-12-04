from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.properties.models import Property


class Enquiry(models.Model):
    """A message from a prospective buyer about a listed property."""
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="enquiries")
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    country = models.CharField(max_length=80, blank=True)
    message = models.TextField()
    readiness = models.CharField(max_length=10, blank=True, choices=[
        ("now", _("I'm ready — call me today")), ("month", _("Ready within a month")),
        ("quarter", _("Within three months")), ("looking", _("Just looking for now"))])
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]


def verify_path(instance, filename):
    import os
    import uuid
    return f"verify/u{instance.user_id}/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()[:10]}"


class SellerVerification(models.Model):
    """Identity check an admin completes before a member can list property for sale."""
    STATUS = [("none", _("Not started")), ("pending", _("Waiting for review")), ("verified", _("Verified")),
              ("rejected", _("More information needed"))]
    ID_TYPES = [("passport", _("Passport")), ("national_id", _("Egyptian national ID")), ("residence", _("Residence permit")),
                ("driving", _("Driving licence"))]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="seller")
    status = models.CharField(max_length=10, choices=STATUS, default="none")
    legal_name = models.CharField(_("full name as on your ID"), max_length=150)
    nationality = models.CharField(_("nationality"), max_length=80)
    id_type = models.CharField(_("ID document"), max_length=12, choices=ID_TYPES, default="passport")
    id_file = models.FileField(_("photo or scan of your ID"), upload_to=verify_path, max_length=300)
    ownership_file = models.FileField(_("proof of ownership (optional — e.g. contract first page)"), upload_to=verify_path,
                                      max_length=300, blank=True)
    note = models.TextField(_("message from the admin"), blank=True)
    submitted = models.DateTimeField(null=True, blank=True)
    reviewed = models.DateTimeField(null=True, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    def __str__(self):
        return f"{self.user} · {self.status}"

    @property
    def is_verified(self):
        return self.status == "verified"


class Favourite(models.Model):
    """A listing a signed-in visitor saved to come back to."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites")
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="favourites")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("user", "property")]


class MapZone(models.Model):
    """A governorate or a city zone (district) on the interactive map of Egypt. Admins can rename, reshape, hide or add zones.
    The official shape is kept in `original` so a zone can always be put back."""
    LEVELS = [("gov", _("Governorate")), ("zone", _("City zone"))]
    level = models.CharField(max_length=4, choices=LEVELS, default="zone", db_index=True)
    en = models.CharField(_("name in English"), max_length=120)
    ar = models.CharField(_("name in Arabic"), max_length=120, blank=True)
    gov_en = models.CharField(_("governorate"), max_length=80, blank=True)
    gov_ar = models.CharField(max_length=80, blank=True)
    geometry = models.JSONField()                                  # GeoJSON MultiPolygon, [lon, lat]
    original = models.JSONField(null=True, blank=True)             # official shape (empty for zones an admin added)
    source_id = models.CharField(max_length=40, blank=True)
    hidden = models.BooleanField(_("hide from the map"), default=False)
    updated = models.DateTimeField(auto_now=True)
    updated_by = models.CharField(max_length=254, blank=True)

    class Meta:
        ordering = ["level", "gov_en", "en"]

    def __str__(self):
        return self.en

    @property
    def custom(self):
        return self.original is None

    @property
    def changed(self):
        return self.original is not None and self.original != self.geometry

    def feature(self):
        return {"type": "Feature", "geometry": self.geometry,
                "properties": {"id": self.pk, "en": self.en, "ar": self.ar, "gov": self.gov_en, "gov_ar": self.gov_ar}}
