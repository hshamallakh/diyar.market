"""The signed-in member: profile, counts for the badges, simple profile changes."""
from django.utils.translation import gettext as _

from apps.siteadmin.models import SiteSettings

from .base import ApiError, api, body


def me_data(user):
    from allauth.account.models import EmailAddress

    from apps.deals.views import unread_count
    from apps.properties import services
    al = services.alerts(user)
    conf = SiteSettings.get()
    return {
        "id": user.pk, "email": user.email, "name": user.full_name, "display_name": user.display_name, "phone": user.phone,
        "phone_verified": user.phone_is_verified, "language": user.language, "currency": user.currency, "is_staff": user.is_staff,
        "email_verified": EmailAddress.objects.filter(user=user, verified=True).exists(),
        "properties": user.properties.count(), "shared": services.shares_for(user).count(),
        "unread": unread_count(user), "overdue": len(al["overdue"]), "soon": len(al["soon"]),
        "seller_verified": getattr(getattr(user, "seller", None), "status", "") == "verified",
        "site": {"name": conf.site_name, "support_email": conf.support_email, "compare_max": conf.compare_max or 4},
    }


@api(methods=("GET", "POST"))
def me(request):
    u = request.user
    if request.method == "POST":
        d = body(request)
        fields = []
        if "name" in d:
            u.full_name = str(d["name"]).strip()[:150]
            fields.append("full_name")
        if d.get("language") in ("en", "ar"):
            u.language = d["language"]
            fields.append("language")
        if "phone" in d:
            phone = str(d["phone"]).strip()[:40]
            if phone and len([c for c in phone if c.isdigit()]) < 7:
                raise ApiError(_("Invalid phone number."))
            u.phone = phone
            fields.append("phone")
        if fields:
            u.save(update_fields=fields)
    return me_data(u)


@api(methods=("GET",))
def devices(request):
    return {"devices": [{"id": t.pk, "device": t.device, "created": t.created, "last_used": t.last_used,
                         "this": request.app_token and t.pk == request.app_token.pk} for t in request.user.app_tokens.all()]}
