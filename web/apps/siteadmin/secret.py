"""Encrypt secrets (SMTP password, API tokens) stored in the database, keyed from DJANGO_SECRET_KEY."""
import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings


def _f():
    key = hashlib.sha256(("pms-settings:" + settings.SECRET_KEY).encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(value):
    return _f().encrypt(value.encode()).decode() if value else ""


def decrypt(value):
    if not value:
        return ""
    try:
        return _f().decrypt(value.encode()).decode()
    except (InvalidToken, ValueError):
        return ""
