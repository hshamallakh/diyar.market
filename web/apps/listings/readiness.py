"""What a property needs before its owner can ask for it to be listed for sale.

The property's completion score must reach the threshold the admin sets (Site admin → Site),
the contract must be uploaded, the owner's profile complete and their identity verified.
"""
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.properties.completion import score


def checklist(prop):
    from apps.siteadmin.models import SiteSettings
    user = prop.owner
    sc = score(prop)
    need = SiteSettings.get().listing_min_completion
    seller = getattr(user, "seller", None)
    must = [
        ("completion", _("Property details at least %(n)s%% complete (now %(p)s%%)") % {"n": need, "p": sc["pct"]},
         sc["pct"] >= need, reverse("properties:tab", args=[prop.pk, "overview"])),
        ("contract", _("Contract uploaded"), any(r["key"] == "contract" and r["ok"] for r in sc["rows"]),
         reverse("properties:tab", args=[prop.pk, "documents"])),
        ("profile", _("Your profile: name, phone and country"), user.profile_complete, reverse("accounts:profile")),
        ("verified", _("Your identity verified by us"), bool(seller and seller.is_verified), reverse("accounts:verify")),
    ]
    rows = [{"key": k, "label": label, "ok": ok, "url": url} for k, label, ok, url in must]
    return {"rows": rows, "done": sum(r["ok"] for r in rows), "total": len(rows), "ready": all(r["ok"] for r in rows),
            "score": sc, "need": need}
