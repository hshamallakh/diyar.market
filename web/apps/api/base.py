"""Small JSON API framework for the Android app: token sign-in, JSON in and out, friendly errors."""
import json
from decimal import Decimal
from functools import wraps

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import AppToken


class ApiError(Exception):
    def __init__(self, message, status=400, **extra):
        super().__init__(message)
        self.message, self.status, self.extra = str(message), status, extra


def _clean(v):
    if isinstance(v, Decimal):
        return float(round(v, 2))
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_clean(x) for x in v]
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if v.__class__.__name__ == "__proxy__":          # lazy translation
        return str(v)
    return v


def ok(data=None, status=200):
    return JsonResponse(_clean(data if data is not None else {"ok": True}), status=status, safe=False,
                        json_dumps_params={"ensure_ascii": False})


def body(request):
    """JSON body, or form fields for multipart uploads."""
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or b"{}")
        except ValueError:
            raise ApiError("Invalid JSON.")
    return request.POST


def absolute(path):
    return settings.SITE_URL.rstrip("/") + path if path and path.startswith("/") else path


def api(methods=("GET",), auth=True):
    """auth=True: a signed-in app token is required; auth=False: optional (request.user may be anonymous)."""
    def deco(view):
        @csrf_exempt
        @wraps(view)
        def inner(request, *a, **k):
            if request.method not in methods:
                return ok({"error": "Method not allowed."}, 405)
            request.user = AnonymousUser()
            request.app_token = None
            h = request.META.get("HTTP_AUTHORIZATION", "")
            if h.startswith("Bearer "):
                t = AppToken.lookup(h[7:].strip())
                if t:
                    request.user, request.app_token = t.user, t
                elif auth:
                    return ok({"error": "signed_out"}, 401)
            if auth and not request.user.is_authenticated:
                return ok({"error": "signed_out"}, 401)
            try:
                res = view(request, *a, **k)
            except ApiError as e:
                return ok({"error": e.message, **e.extra}, e.status)
            except Http404:
                return ok({"error": "Not found."}, 404)
            except PermissionDenied:
                return ok({"error": "Not allowed."}, 403)
            return res if hasattr(res, "status_code") else ok(res)
        return inner
    return deco


def choices(lst, skip_blank=True):
    return [{"k": k, "v": str(v)} for k, v in lst if k or not skip_blank]
