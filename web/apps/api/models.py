"""Sign-in for the Android app: one-time codes, long-lived device tokens and one-time links into the website.

Only hashes are stored — a database copy can't be used to sign in."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


def digest(raw):
    return hmac.new(settings.SECRET_KEY.encode(), raw.encode(), hashlib.sha256).hexdigest()


class AppToken(models.Model):
    """A signed-in phone. Lasts until the member signs out, removes the device, changes password or is suspended."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="app_tokens")
    key = models.CharField(max_length=64, unique=True)
    device = models.CharField(max_length=120, blank=True)
    created = models.DateTimeField(auto_now_add=True)
    last_used = models.DateTimeField(default=timezone.now)
    pw_stamp = models.CharField(max_length=16, blank=True)      # part of the password hash when issued

    class Meta:
        ordering = ["-last_used"]

    @staticmethod
    def stamp(user):
        return digest(user.password or "-")[:16]

    @classmethod
    def issue(cls, user, device=""):
        raw = "dm1_" + secrets.token_urlsafe(32)
        cls.objects.create(user=user, key=digest(raw), device=device[:120], pw_stamp=cls.stamp(user))
        return raw

    @classmethod
    def lookup(cls, raw):
        if not raw or not raw.startswith("dm1_"):
            return None
        t = cls.objects.select_related("user").filter(key=digest(raw)).first()
        if not t or not t.user.is_active or t.pw_stamp != cls.stamp(t.user):
            return None
        if timezone.now() - t.last_used > timedelta(minutes=10):
            cls.objects.filter(pk=t.pk).update(last_used=timezone.now())
        return t


class AppCode(models.Model):
    """Sign-in code sent by email and/or SMS to someone signing in to the app."""
    email = models.EmailField(db_index=True)
    code = models.CharField(max_length=64)
    created = models.DateTimeField(auto_now_add=True)
    tries = models.PositiveSmallIntegerField(default=0)
    via_sms = models.BooleanField(default=False)
    used = models.BooleanField(default=False)

    TTL = timedelta(minutes=10)
    MAX_TRIES = 5

    @property
    def expired(self):
        return self.used or timezone.now() - self.created > self.TTL or self.tries >= self.MAX_TRIES


class WebLink(models.Model):
    """One-time link (valid 2 minutes) that opens a website page in the app already signed in."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=64, unique=True)
    path = models.CharField(max_length=500)
    created = models.DateTimeField(auto_now_add=True)
