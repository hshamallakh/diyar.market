from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _

KINDS = [("idea", _("Feature request")), ("bug", _("Something isn't working")), ("feedback", _("General feedback"))]
STATUSES = [("new", _("New")), ("planned", _("Planned")), ("progress", _("In progress")), ("done", _("Done")),
            ("declined", _("Not planned"))]


class Feedback(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="feedback")
    kind = models.CharField(_("type"), max_length=10, choices=KINDS, default="idea")
    title = models.CharField(_("title"), max_length=150)
    message = models.TextField(_("details"))
    page = models.CharField(_("page"), max_length=300, blank=True)
    device = models.CharField(max_length=20, blank=True)
    status = models.CharField(_("status"), max_length=10, choices=STATUSES, default="new")
    reply = models.TextField(_("reply from us"), blank=True)
    replied_at = models.DateTimeField(null=True, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    voters = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True, related_name="feedback_votes")

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return self.title
