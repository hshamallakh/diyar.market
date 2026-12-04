"""Shared security helpers: safe redirects, request throttling, upload checks, safe file downloads, response headers."""
import hashlib
import os
import secrets

from django.conf import settings
from django.core.cache import cache
from django.http import FileResponse
from django.shortcuts import redirect
from django.utils.http import url_has_allowed_host_and_scheme

# ---- redirects -------------------------------------------------------------------------------------------------

def safe_redirect(request, target, fallback="properties:dashboard"):
    """Redirect to `target` only if it stays on this site (stops links that bounce people to a fake site)."""
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}, require_https=request.is_secure()) \
            and not target.startswith("//"):
        return redirect(target)
    return redirect(fallback)


# ---- throttling ------------------------------------------------------------------------------------------------

def client_ip(request):
    """The visitor's address. Behind our own proxy the last X-Forwarded-For entry is the one the proxy added."""
    n = int(getattr(settings, "ALLAUTH_TRUSTED_PROXY_COUNT", 0) or 0)
    xff = [p.strip() for p in request.META.get("HTTP_X_FORWARDED_FOR", "").split(",") if p.strip()]
    if n > 0 and len(xff) >= n:
        return xff[-n][:64]
    return (request.META.get("REMOTE_ADDR") or "?")[:64]


def too_many(scope, ident, limit, seconds):
    """Count one attempt; True when `ident` has made more than `limit` attempts in the last `seconds`."""
    key = "rl:" + hashlib.sha256(f"{scope}|{ident}".encode()).hexdigest()[:40]
    try:
        if cache.add(key, 1, seconds):
            return False
        return cache.incr(key) > limit
    except ValueError:          # expired between add and incr
        cache.set(key, 1, seconds)
        return False


def throttled(request, scope, limit, seconds, per_user=True):
    """True when this visitor (by address, and by account when signed in) is over the limit for `scope`."""
    hit = too_many(scope + ":ip", client_ip(request), limit, seconds)
    if per_user and request.user.is_authenticated:
        hit = too_many(scope + ":u", request.user.pk, limit, seconds) or hit
    return hit


# ---- uploads ---------------------------------------------------------------------------------------------------
IMAGE_EXT = {"jpg", "jpeg", "png", "webp", "gif"}
DOC_EXT = IMAGE_EXT | {"pdf", "doc", "docx", "xls", "xlsx", "csv", "txt", "heic", "heif", "tif", "tiff", "dwg", "ppt", "pptx", "odt", "ods", "rtf", "zip", "msg", "eml"}
INLINE = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif", "pdf": "application/pdf"}
BAD_START = (b"<!doctype", b"<html", b"<script", b"<svg", b"<?xml", b"<?php", b"mz", b"\x7felf", b"#!")


def ext_of(name):
    return os.path.splitext(name or "")[1].lstrip(".").lower()


def upload_problem(f, images_only=False, max_mb=None):
    """None if the uploaded file is acceptable, otherwise a short reason.

    Only known document and picture types are accepted; web pages, scripts, SVG and programs are refused
    (they could run in a visitor's browser or on a computer), and pictures must really be pictures."""
    max_mb = max_mb or settings.MAX_UPLOAD_MB
    ext = ext_of(getattr(f, "name", ""))
    if f.size > max_mb * 1024 * 1024:
        return f"larger than {max_mb} MB"
    if ext not in (IMAGE_EXT if images_only else DOC_EXT):
        return "this type of file is not accepted"
    pos = f.tell() if hasattr(f, "tell") else 0
    try:
        f.seek(0)
        head = f.read(512).lstrip().lower()
        if any(head.startswith(b) for b in BAD_START) and ext not in ("csv", "txt", "eml", "rtf"):
            return "the file content does not match its type"
        if ext == "pdf" and not head.startswith(b"%pdf"):
            return "this is not a real PDF"
        if ext in IMAGE_EXT:
            from PIL import Image
            f.seek(0)
            try:
                with Image.open(f) as im:
                    im.verify()
            except Exception:  # noqa: BLE001
                return "this is not a real picture"
    finally:
        try:
            f.seek(pos)
        except Exception:  # noqa: BLE001
            pass
    return None


# ---- downloads -------------------------------------------------------------------------------------------------

def serve(fieldfile, name=None, download=False, public=False):
    """Send a stored file safely: pictures and PDFs open in the browser, everything else downloads,
    the type comes from the file name (never from what the uploader claimed) and nothing in it may run."""
    name = (name or fieldfile.name.rsplit("/", 1)[-1])[:200]
    ctype = INLINE.get(ext_of(name))
    resp = FileResponse(fieldfile.open("rb"), as_attachment=download or not ctype, filename=name,
                        content_type=ctype or "application/octet-stream")
    resp["X-Content-Type-Options"] = "nosniff"
    resp["Content-Security-Policy"] = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
    resp["Cross-Origin-Resource-Policy"] = "same-origin"
    resp["Cache-Control"] = "public, max-age=86400" if public else "private, no-store"
    return resp


# ---- response headers ------------------------------------------------------------------------------------------

class SecurityHeadersMiddleware:
    """Content-Security-Policy (with a per-request nonce for our few inline scripts) and related headers."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.csp_nonce = secrets.token_urlsafe(16)
        resp = self.get_response(request)
        if "Content-Security-Policy" not in resp:
            g = "https://maps.googleapis.com https://maps.gstatic.com"
            resp["Content-Security-Policy"] = "; ".join([
                "default-src 'self'",
                f"script-src 'self' 'nonce-{request.csp_nonce}' {g}",
                "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
                "img-src 'self' data: blob: https:",
                "font-src 'self' data: https://fonts.gstatic.com",
                "connect-src 'self' https:",
                "worker-src 'self' blob:",
                "frame-src 'self' https://www.google.com https://maps.google.com https://www.openstreetmap.org",
                "object-src 'none'", "base-uri 'self'", "form-action 'self'", "frame-ancestors 'none'",
            ])
        resp.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=(), usb=(), otp-credentials=(self)")
        resp.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        resp.setdefault("X-Permitted-Cross-Domain-Policies", "none")
        if request.user.is_authenticated if hasattr(request, "user") else False:
            resp.setdefault("Cache-Control", "no-store")       # private pages are not kept by browsers or proxies
        return resp


class StaffSecondFactorMiddleware:
    """Admin pages need an account with a second sign-in step switched on."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        if u is not None and u.is_authenticated and u.is_staff and request.path.startswith(("/console/", "/admin/")):
            from allauth.mfa.utils import is_mfa_enabled
            strong = is_mfa_enabled(u) or getattr(u, "email_2fa", True) or (getattr(u, "sms_2fa", False) and getattr(u, "phone_is_verified", False))
            if not strong:
                from django.contrib import messages
                from django.utils.translation import gettext as _
                messages.error(request, _("Switch on a second sign-in step (authenticator app, passkey, text or email code) before using the admin pages."))
                return redirect("accounts:security")
        return self.get_response(request)
