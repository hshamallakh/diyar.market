from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.properties.models import REGIONS


class Developer(models.Model):
    name = models.CharField(_("name"), max_length=120)
    slug = models.SlugField(unique=True)
    about = models.TextField(_("about"), blank=True)
    website = models.URLField(_("website"), blank=True)
    hotline = models.CharField(_("hotline / phone"), max_length=60, blank=True)
    email = models.EmailField(_("email"), blank=True)
    contact_note = models.CharField(_("contact note"), max_length=200, blank=True)
    order = models.PositiveSmallIntegerField(default=100)
    active = models.BooleanField(default=True)
    checked = models.DateField(_("details last checked"), null=True, blank=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Project(models.Model):
    developer = models.ForeignKey(Developer, on_delete=models.CASCADE, related_name="projects")
    name = models.CharField(_("name"), max_length=120)
    region = models.CharField(_("region"), max_length=20, choices=REGIONS, blank=True, db_index=True)
    area = models.CharField(_("city / area"), max_length=80, blank=True)
    kind = models.CharField(_("type"), max_length=60, blank=True, help_text=_("e.g. Apartments & villas, Resort, Mixed use"))
    url = models.URLField(_("project page"), blank=True)
    order = models.PositiveSmallIntegerField(default=100)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return f"{self.name} ({self.developer})"
