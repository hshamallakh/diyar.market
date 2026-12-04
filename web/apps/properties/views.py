import json
from datetime import date

from apps.core.security import safe_redirect
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F, Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.core import rates, tax

from . import services
from .completion import score as completion_score
from .forms import (ContactFormSet, ReminderFormSet, ReminderSettingsForm, CopyForm, GenerateForm, ImportPlanForm, LocationForm, OverviewForm,
                    PaymentForm, PlanFormSet, PurchaseForm, UnitFormSet, UploadForm, doc_type_choices)
from .models import BankAccount, Document, Payment, Property, Unit
from .utils import add_months, grid_to_rows, parse_delimited, plan_label, read_upload

TABS = [("overview", _("Overview")), ("purchase", _("Purchase")), ("units", _("Units")), ("plan", _("Payment plan")),
        ("location", _("Location")), ("contacts", _("Contacts")), ("documents", _("Documents")), ("photos", _("Photos")),
        ("tax", _("Property tax")), ("reminders", _("Reminders")), ("sharing", _("Sharing")), ("listing", _("Sell / listing"))]


def own(request, pk):
    return get_object_or_404(Property, pk=pk, owner=request.user)


def _ctx(request, prop, tab, **extra):
    ctx = {"prop": prop, "tab": tab, "tabs": [(k, _(str(v))) for k, v in TABS], **extra}
    if tab == "overview":
        from .completion import score
        ctx["completion"] = score(prop)
    if getattr(request, "mobile", False) and tab == "overview":
        pays = list(prop.payments.all())
        ctx["mstats"] = services.stats(pays)
        ctx["mnext"] = next((p for p in sorted(pays, key=lambda p: p.due_date or date.max) if p.due_date and p.status != "paid"), None)
    return ctx


# ---------------------------------------------------------------- dashboard
@login_required
def dashboard(request):
    props = list(services.user_properties(request.user))
    ents = services.entities(request.user, props)
    mode = request.GET.get("chart", "out")
    upcoming = sorted([p for x in props for p in x.payments.all() if p.due_date and p.status != "paid"], key=lambda p: p.due_date)[:6]
    return render(request, "properties/dashboard_m.html" if request.mobile else "properties/dashboard.html", {
        "entities": ents, "kpi": services.kpis(request.user, props), "alerts": services.alerts(request.user),
        "chart": services.year_chart(request.user, ents, mode), "chart_mode": mode, "upcoming": upcoming,
        "has_props": bool(props), "cur_rate": float(rates.egp_per(request.user.currency, request.user)),
        "shared": services.shared_cards(request.user),
        "cur": request.user.currency,
    })


@login_required
@require_POST
def reorder(request):
    """Save the dashboard order. Body: ids=<entity id>&ids=… (a property pk, or dev:<development> for a combined card)."""
    props = list(services.user_properties(request.user))
    ents = {e["id"]: e for e in services.entities(request.user, props)}
    order = [i for i in request.POST.getlist("ids") if i in ents] + [i for i in ents if i not in request.POST.getlist("ids")]
    pos = 0
    with transaction.atomic():
        for eid in order:
            for m in ents[eid]["members"]:
                pos += 10
                if m.position != pos:
                    Property.objects.filter(pk=m.pk).update(position=pos)
    return HttpResponse(status=204)


@login_required
@require_POST
def toggle_combine(request):
    dev = request.POST.get("development", "").strip()
    lst = list(request.user.combined_developments or [])
    if dev in lst:
        lst.remove(dev)
    elif dev:
        lst.append(dev)
    request.user.combined_developments = lst
    request.user.save(update_fields=["combined_developments"])
    return redirect("properties:dashboard")


@login_required
def group(request, dev):
    props = Property.objects.filter(owner=request.user, development=dev)
    if not props:
        raise Http404
    ents = services.entities(request.user, services.user_properties(request.user).filter(development=dev))
    return render(request, "properties/group.html", {"dev": dev, "members": [m for e in ents for m in e["members"]],
                                                     "entities": ents})


# ---------------------------------------------------------------- schedule
@login_required
def schedule(request):
    q = Payment.objects.filter(property__owner=request.user).select_related("property", "account").prefetch_related("receipts")
    f = {k: request.GET.get(k, "") for k in ("prop", "status", "year", "q")}
    if f["prop"].startswith("dev:"):
        q = q.filter(property__development=f["prop"][4:])
    elif f["prop"]:
        q = q.filter(property_id=f["prop"])
    if f["year"]:
        q = q.filter(due_date__year=f["year"]) if f["year"].isdigit() else q.filter(due_date__isnull=True)
    if f["q"]:
        q = q.filter(Q(label__icontains=f["q"]) | Q(notes__icontains=f["q"]) | Q(reference__icontains=f["q"]) |
                     Q(property__name__icontains=f["q"]) | Q(payment_type__icontains=f["q"]))
    rows = list(q.order_by(F("due_date").asc(nulls_last=True), "property__name", "id"))
    st = f["status"]
    if request.mobile and not st:
        st = f["status"] = "open"
    if st == "all":
        pass
    elif st == "open":
        rows = [r for r in rows if r.status != "paid"]
    elif st:
        rows = [r for r in rows if r.status == st]
    for r in rows:
        _fx(r, request.user)
    groups = []
    for r in rows:
        if request.mobile and r.due_date:
            from django.utils.formats import date_format
            key = date_format(r.due_date, "F Y")
        else:
            key = str(r.due_date.year) if r.due_date else _("No due date")
        if not groups or groups[-1]["key"] != key:
            groups.append({"key": key, "rows": []})
        groups[-1]["rows"].append(r)
    for g in groups:
        g["stats"] = services.stats(g["rows"])
    years = sorted({p.due_date.year for p in Payment.objects.filter(property__owner=request.user, due_date__isnull=False)})
    props = Property.objects.filter(owner=request.user)
    devs = sorted({p.development for p in props if p.development})
    if request.mobile and st in ("open", "overdue", "soon"):
        pass
    elif request.mobile:
        groups.reverse()
        for g in groups:
            g["rows"].reverse()
    return render(request, "properties/schedule_m.html" if request.mobile else "properties/schedule.html", {"groups": groups, "f": f, "props": props, "devs": devs,
                                                        "years": years, "stats": services.stats(rows), "home": request.user.home_currency,
                                                        "upto": sum(1 for r in rows if r.status == "overdue")})


def _fx(r, user):
    """Market rate on the payment date and the rate the user actually got, in their main currency."""
    cur = (r.paid_currency if r.gbp_paid else "") or user.home_currency
    r.fx_cur = cur if cur != "EGP" else "GBP"
    r.mkt_rate, r.mkt_approx = rates.rate_on(r.paid_date or r.due_date, r.fx_cur) if r.amount_paid else (None, False)
    r.mkt_home = (r.amount_paid / r.mkt_rate) if r.mkt_rate and r.amount_paid else None
    r.eff_rate = (r.amount_paid / r.gbp_paid) if r.gbp_paid and r.amount_paid else None


@login_required
@require_POST
def payment_inline(request, pk):
    """HTMX: update one field of a payment from the schedule table."""
    p = get_object_or_404(Payment, pk=pk, property__owner=request.user)
    field, value = request.POST.get("field"), request.POST.get("value", "").strip()
    from .utils import parse_amount
    if field in ("amount_due", "amount_paid", "gbp_paid"):
        setattr(p, field, parse_amount(value) if value else (0 if field == "amount_due" else None))
        if field == "amount_paid" and not p.amount_paid:
            p.paid_date = None
    elif field in ("due_date", "paid_date"):
        setattr(p, field, date.fromisoformat(value) if value else None)
        if field == "paid_date" and p.paid_date and not p.amount_paid:
            p.amount_paid = p.amount_due
    elif field == "label":
        p.label = value[:200]
    elif field == "mark_paid":
        p.mark_paid()
    else:
        return HttpResponse(status=400)
    if field == "gbp_paid":
        p.paid_currency = request.user.home_currency if p.gbp_paid else ""
    p.save()
    _fx(p, request.user)
    tpl = "properties/_schedule_row_m.html" if request.mobile else "properties/_schedule_row.html"
    return render(request, tpl, {"r": p, "home": request.user.home_currency})


@login_required
@require_POST
def payments_bulk(request):
    ids = request.POST.getlist("ids")
    action = request.POST.get("action")
    qs = Payment.objects.filter(property__owner=request.user)
    if action == "upto":
        rows = [r for r in qs.filter(due_date__lte=date.today()) if r.status != "paid" and r.amount_due]
    else:
        rows = list(qs.filter(pk__in=ids))
    for r in rows:
        if action in ("paid", "upto"):
            r.mark_paid()
        elif action == "unpaid":
            r.amount_paid = r.paid_date = r.gbp_paid = None
            r.paid_currency = ""
        r.save()
    if action == "delete":
        for r in rows:
            r.delete()
    messages.success(request, _("%(n)s payments updated.") % {"n": len(rows)})
    return safe_redirect(request, request.POST.get("next"), "properties:schedule")


@login_required
def payment_edit(request, pk=None):
    inst = get_object_or_404(Payment, pk=pk, property__owner=request.user) if pk else None
    initial = {}
    if not inst and request.GET.get("prop"):
        initial["property"] = request.GET["prop"]
    form = PaymentForm(request.POST or None, instance=inst, initial=initial, user=request.user)
    if request.method == "POST" and request.POST.get("delete") and inst:
        inst.delete()
        messages.success(request, _("Payment deleted."))
        return safe_redirect(request, request.GET.get("next"), "properties:schedule")
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if obj.amount_paid and not obj.paid_date:
            obj.paid_date = date.today()
        obj.save()
        for f in request.FILES.getlist("receipts"):
            _store(obj.property, f, "Payment receipts", payment=obj)
        messages.success(request, _("Payment saved."))
        return safe_redirect(request, request.GET.get("next"), "properties:schedule")
    mkt = None
    if inst and inst.amount_paid and (inst.paid_date or inst.due_date) and request.user.show_fx:
        _fx(inst, request.user)
        if inst.mkt_rate:
            mkt = {"rate": inst.mkt_rate, "approx": inst.mkt_approx, "home": inst.mkt_home, "cur": inst.fx_cur, "eff": inst.eff_rate}
    return render(request, "properties/payment_form.html", {"form": form, "obj": inst, "mkt": mkt})


@login_required
@require_POST
def add_type(request):
    kind, name = request.POST.get("kind"), request.POST.get("name", "").strip()[:60]
    if name:
        u = request.user
        field = "custom_document_types" if kind == "document" else "custom_payment_types"
        lst = list(getattr(u, field) or [])
        if name not in lst:
            lst.append(name)
            setattr(u, field, lst)
            u.save(update_fields=[field])
        messages.success(request, _("Added “%(n)s”.") % {"n": name})
    return safe_redirect(request, request.POST.get("next"), "properties:dashboard")


# ---------------------------------------------------------------- property tabs
@login_required
def property_new(request):
    from .forms import NewPropertyForm, NewUnitForm
    form = NewPropertyForm(request.POST or None)
    uform = NewUnitForm(request.POST or None, prefix="u")
    if request.method == "POST" and form.is_valid() and uform.is_valid():
        p = form.save(commit=False)
        p.owner = request.user
        mine = Property.objects.filter(owner=request.user)
        p.color = (mine.count() % 8) + 1
        p.position = (max((x.position for x in mine), default=0)) + 10
        p.save()
        u = uform.save(commit=False)
        u.property, u.label = p, _("Unit 1")
        u.garden = bool(u.garden_area)
        u.save()
        Payment.objects.create(property=p, payment_type="Maintenance & Services", label="Maintenance & Services")
        messages.success(request, _("Property added. Now add its units and payment plan."))
        return redirect("properties:tab", pk=p.pk, tab="plan")
    from .models import APARTMENT_TYPES, COMMERCIAL_TYPES, HOUSE_TYPES
    show = {"apt": "|".join(APARTMENT_TYPES), "house": "|".join(sorted(HOUSE_TYPES)), "com": "|".join(COMMERCIAL_TYPES),
            "built": "|".join(APARTMENT_TYPES + sorted(HOUSE_TYPES) + COMMERCIAL_TYPES + ["Other"]),
            "rooms": "|".join(APARTMENT_TYPES + sorted(HOUSE_TYPES) + ["Other"]), "outdoor": "|".join(APARTMENT_TYPES + sorted(HOUSE_TYPES)),
            "roof": "Penthouse|Duplex|Chalet|" + "|".join(sorted(HOUSE_TYPES)), "aptcom": "|".join(APARTMENT_TYPES + COMMERCIAL_TYPES + ["Other"]),
            "land": "Land|" + "|".join(sorted(HOUSE_TYPES))}
    return render(request, "properties/property_new.html", {"form": form, "uform": uform, "show": show})


@login_required
def property_tab(request, pk, tab="overview"):
    prop = own(request, pk)
    handler = {"overview": _tab_form(OverviewForm), "purchase": _tab_form(PurchaseForm), "location": _tab_form(LocationForm),
               "listing": _tab_listing, "units": _tab_units, "contacts": _tab_contacts, "plan": _tab_plan,
               "documents": _tab_documents, "photos": _tab_photos, "tax": _tab_tax, "reminders": _tab_reminders,
               "sharing": _tab_sharing}.get(tab)
    if not handler:
        raise Http404
    if getattr(request, "mobile", False) and tab == "overview" and request.method == "GET" and not request.GET.get("edit"):
        return _mobile_summary(request, prop)
    return handler(request, prop, tab)


def _site_name():
    from apps.siteadmin.models import SiteSettings
    return SiteSettings.get().site_name


def _tab_sharing(request, prop, tab):
    """Owner: let other people see this property (read-only)."""
    from django.core.validators import validate_email

    from apps.core.security import throttled
    from apps.siteadmin import notify

    from .models import PropertyShare
    if request.method == "POST":
        if request.POST.get("remove"):
            prop.shares.filter(pk=request.POST["remove"]).delete()
            messages.success(request, _("Sharing stopped for that person."))
        elif request.POST.get("update"):
            sh = get_object_or_404(PropertyShare, pk=request.POST["update"], property=prop)
            sh.show_documents, sh.notify = bool(request.POST.get("show_documents")), bool(request.POST.get("notify"))
            sh.save(update_fields=["show_documents", "notify"])
            messages.success(request, _("Saved."))
        else:
            email = (request.POST.get("email") or "").strip().lower()[:254]
            try:
                validate_email(email)
            except Exception:  # noqa: BLE001
                email = ""
            if not email:
                messages.error(request, _("Please enter a valid email address."))
            elif email == request.user.email.lower():
                messages.error(request, _("That is your own address."))
            elif prop.shares.count() >= 10:
                messages.error(request, _("A property can be shared with up to 10 people."))
            elif throttled(request, "share_invite", 15, 3600):
                messages.error(request, _("Too many invitations in a short time. Please try again later."))
            else:
                sh, new = PropertyShare.objects.get_or_create(property=prop, email=email, defaults={
                    "name": (request.POST.get("name") or "").strip()[:80], "show_documents": bool(request.POST.get("show_documents")),
                    "notify": bool(request.POST.get("notify"))})
                if new:
                    who = request.user.display_name
                    notify.to_email(email, lambda: (_("%(who)s shared a property with you") % {"who": who},
                                    _("%(who)s has shared “%(p)s” with you on %(site)s. You can see its payments and charges, but not change them.\n\n"
                                      "Sign in — or create a free account — with this email address (%(e)s) and it will appear on your dashboard.")
                                    % {"who": who, "p": prop.display_name, "site": _site_name(), "e": email}), path="/app/",
                                    lang=notify.invite_lang(email, request.user))
                    messages.success(request, _("Shared with %(e)s — we emailed them.") % {"e": email})
                else:
                    messages.info(request, _("Already shared with %(e)s.") % {"e": email})
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    return render(request, "properties/tab_sharing.html", _ctx(request, prop, tab, shares=prop.shares.all()))


def _share_for(request, pk):
    """The viewer's share of property `pk`, or 404. Matches the invited address against the viewer's confirmed emails."""
    sh = services.shares_for(request.user).filter(property_id=pk).select_related("property", "property__owner").first()
    if not sh:
        raise Http404
    return sh


@login_required
def shared_view(request, pk):
    """Read-only page for someone a property was shared with: status, every charge, what is paid and what is due."""
    from decimal import Decimal
    sh = _share_for(request, pk)
    prop = sh.property
    if request.method == "POST":
        if request.POST.get("leave"):
            sh.delete()
            messages.success(request, _("You no longer see that property."))
        return redirect("properties:dashboard")
    pays = list(prop.payments.all())
    groups = {}
    for p in pays:
        g = groups.setdefault(p.payment_type, {"type": p.payment_type, "count": 0, "total": Decimal(0), "paid": Decimal(0)})
        g["count"] += 1
        g["total"] += p.amount_due or 0
        g["paid"] += p.amount_paid or 0
    for g in groups.values():
        g["out"] = max(g["total"] - g["paid"], Decimal(0))
    recent = sorted([p for p in pays if p.paid_date], key=lambda p: p.paid_date, reverse=True)[:5]
    nxt = next((p for p in sorted(pays, key=lambda p: p.due_date or date.max) if p.due_date and p.status != "paid"), None)
    docs = list(prop.documents.all().order_by("is_photo", "doc_type", "name")) if sh.show_documents else []
    return render(request, "properties/shared.html", {
        "prop": prop, "share": sh, "pays": pays, "s": services.stats(pays), "groups": list(groups.values()), "recent": recent, "next": nxt,
        "overdue": [p for p in pays if p.status == "overdue"], "units": prop.units.all(),
        "docs": [d for d in docs if not d.is_photo], "photos": [d for d in docs if d.is_photo]})


@login_required
def shared_file(request, pk, doc):
    sh = _share_for(request, pk)
    d = get_object_or_404(Document, pk=doc, property_id=sh.property_id)
    if not sh.show_documents and not (d.is_photo and d.is_cover):
        raise PermissionDenied
    from apps.core.security import serve
    return serve(d.file, d.name, download=request.GET.get("dl") == "1")


def _mobile_summary(request, prop):
    """Phone view of a property: the essentials, plus big buttons to each section."""
    pays = list(prop.payments.all())
    nxt = next((p for p in sorted(pays, key=lambda p: p.due_date or date.max) if p.due_date and p.status != "paid"), None)
    contacts = list(prop.contacts.all())
    photo = prop.documents.filter(is_photo=True).order_by("-public", "created").first()
    return render(request, "properties/property_m.html", {
        "prop": prop, "s": services.stats(pays), "next": nxt, "overdue": [p for p in pays if p.status == "overdue"],
        "c": next((c for c in contacts if c.is_main), contacts[0] if contacts else None), "photo": photo,
        "us": prop.unit_summary(), "tax": services.property_tax(prop), "completion": completion_score(prop),
        "counts": {"docs": prop.documents.filter(is_photo=False).count(), "photos": prop.documents.filter(is_photo=True).count(),
                   "contacts": len(contacts), "pays": len(pays)}})


def _tab_form(form_cls):
    def view(request, prop, tab):
        form = form_cls(request.POST or None, instance=prop)
        if request.method == "POST" and form.is_valid():
            form.save()
            messages.success(request, _("Saved."))
            return redirect("properties:tab", pk=prop.pk, tab=tab)
        extra = {}
        if tab == "location":
            from apps.core.nearby import CATEGORIES, RADII, radius_of
            from apps.siteadmin.models import SiteSettings
            extra["nearby"] = [(k, str(v[0]), v[1]) for k, v in CATEGORIES.items()]
            extra["radii"] = RADII
            extra["radius0"] = RADII.index(radius_of(None, SiteSettings.get()))
        return render(request, f"properties/tab_{tab}.html", _ctx(request, prop, tab, form=form, **extra))
    return view


def _tab_listing(request, prop, tab):
    """Sell module: readiness checklist, valuation, price (Over / discount), request → admin approval → show/hide."""
    from apps.listings.forms import PricingForm
    from apps.listings.readiness import checklist
    from apps.listings.valuation import valuate
    from apps.siteadmin import notify
    act = request.POST.get("action") if request.method == "POST" else None
    form = PricingForm(request.POST if act == "save" else None, instance=prop)
    chk = checklist(prop)
    back = redirect("properties:tab", pk=prop.pk, tab=tab)
    if act == "save" and form.is_valid():
        form.save()
        ids = set(request.POST.getlist("public_photos"))
        for d in prop.documents.filter(is_photo=True):
            d.public = str(d.pk) in ids
            d.save(update_fields=["public"])
        prop.refresh_from_db()
        prop.asking_price, prop.asking_currency = valuate(prop)["price"], "EGP"
        prop.save(update_fields=["asking_price", "asking_currency"])
        messages.success(request, _("Listing details saved."))
        return back
    if act == "request":
        if not chk["ready"]:
            messages.error(request, _("Finish the checklist first."))
            return back
        prop.listing_status, prop.listing_requested_at, prop.listing_note = "requested", timezone.now(), ""
        prop.save(update_fields=["listing_status", "listing_requested_at", "listing_note"])
        def _msg():
            wants_over = " (" + _("asks to add an Over amount") + ")" if prop.listing_over and not prop.over_allowed else ""
            return (_("Listing to approve: %(p)s") % {"p": prop.display_name},
                    _("%(u)s asked to list %(p)s for sale%(o)s.") % {"u": request.user.email, "p": prop.display_name, "o": wants_over})
        notify.to_admins(_msg, path="/console/listings/")
        messages.success(request, _("Sent for approval. We'll email you when it's approved."))
        return back
    if act == "withdraw":
        prop.listing_status, prop.is_listed = "draft", False
        prop.save(update_fields=["listing_status", "is_listed"])
        messages.success(request, _("Listing request withdrawn."))
        return back
    if act in ("show", "hide"):
        if prop.listing_status != "approved" or not chk["ready"]:
            messages.error(request, _("This listing isn't approved yet."))
            return back
        prop.is_listed = act == "show"
        if prop.is_listed and not prop.listed_at:
            prop.listed_at = timezone.now()
        prop.asking_price, prop.asking_currency = valuate(prop)["price"], "EGP"
        prop.save(update_fields=["is_listed", "listed_at", "asking_price", "asking_currency"])
        messages.success(request, _("Your property is now on the For sale page.") if prop.is_listed else _("Hidden from the For sale page."))
        return back
    return render(request, "properties/tab_listing.html", _ctx(request, prop, tab, form=form, chk=chk, v=valuate(prop),
                  photos=prop.documents.filter(is_photo=True)))


def _tab_units(request, prop, tab):
    fs = UnitFormSet(request.POST or None, instance=prop, prefix="u")
    if request.method == "POST" and fs.is_valid():
        fs.save()
        messages.success(request, _("Units saved."))
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    return render(request, "properties/tab_units.html", _ctx(request, prop, tab, fs=fs))


def _tab_contacts(request, prop, tab):
    fs = ContactFormSet(request.POST or None, instance=prop, prefix="c")
    if request.method == "POST" and fs.is_valid():
        fs.save()
        mains = [f.instance.pk for f in fs.forms if f.instance.pk and f.cleaned_data.get("is_main") and not f.cleaned_data.get("DELETE")]
        if len(mains) > 1:
            prop.contacts.exclude(pk=mains[-1]).update(is_main=False)
        messages.success(request, _("Contacts saved."))
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    return render(request, "properties/tab_contacts.html", _ctx(request, prop, tab, fs=fs))


def _plan_summary(prop, rows):
    groups = {}
    for r in rows:
        k = "Deposit" if r.payment_type == "Down payment" else r.payment_type
        groups.setdefault(k, []).append(r)
    order = ["Deposit", "Installment", "Yearly payment", "Maintenance & Services"]
    keys = [k for k in order if k in groups] + [k for k in groups if k not in order]
    lines = []
    for k in keys:
        s = services.stats(groups[k])
        open_ = sorted([r for r in groups[k] if r.status != "paid"], key=lambda r: r.due_date or date.max)
        st = "paid" if not open_ and s["total"] else "partial" if s["paid"] else ("overdue" if any(r.status == "overdue" for r in open_) else "upcoming" if open_ and open_[0].due_date else "tbc")
        lines.append({"type": k, "count": len(groups[k]), **s, "status": st, "next": open_[0] if open_ else None})
    tot = services.stats(rows)
    diff = (tot["total"] - prop.contract_value) if prop.contract_value else None
    return {"lines": lines, "total": tot, "diff": diff}


def _tab_plan(request, prop, tab):
    action = request.POST.get("action") if request.method == "POST" else None
    gen = GenerateForm(request.POST if action == "generate" else None, user=request.user, prefix="g")
    imp = ImportPlanForm(request.POST if action == "import" else None, request.FILES if action == "import" else None, prefix="i")
    fs = PlanFormSet(request.POST if action == "save" else None, instance=prop, prefix="pl", form_kwargs={"user": request.user},
                     queryset=prop.payments.order_by("due_date", "id"))
    if action == "save" and fs.is_valid():
        fs.save()
        messages.success(request, _("Payment plan saved."))
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    if action == "generate" and gen.is_valid():
        c = gen.cleaned_data
        freq, n = int(c["frequency"]), (c["count"] if int(c["frequency"]) else 1)
        with transaction.atomic():
            for i in range(n):
                d = add_months(c["first_due"], i * freq)
                p = Payment(property=prop, payment_type=c["payment_type"], due_date=d, amount_due=c["amount"],
                            label=plan_label(d, freq, c["payment_type"]) if c["payment_type"] in ("Installment", "Yearly payment")
                            else (f"{_(c['payment_type'])} {i + 1}" if n > 1 else _(c["payment_type"])))
                if c["mark_past_paid"] and d <= date.today():
                    p.mark_paid()
                p.save()
        messages.success(request, _("%(n)s payments added.") % {"n": n})
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    if action == "import" and imp.is_valid():
        grid = []
        if imp.cleaned_data["file"]:
            try:
                grid = read_upload(imp.cleaned_data["file"])
            except Exception:  # noqa: BLE001
                messages.error(request, _("Could not read that file — save it as .xlsx or .csv, or paste the rows instead."))
        if imp.cleaned_data["pasted"]:
            grid += parse_delimited(imp.cleaned_data["pasted"])
        rows = grid_to_rows(grid)
        if not rows:
            messages.error(request, _("No payments found — each row needs a date and an amount."))
        else:
            mode = imp.cleaned_data["mode"]
            with transaction.atomic():
                if mode == "all":
                    prop.payments.all().delete()
                elif mode == "unpaid":
                    for p in prop.payments.all():
                        if not p.amount_paid:
                            p.delete()
                Payment.objects.bulk_create([Payment(property=prop, **r) for r in rows])
            messages.success(request, _("%(n)s payments imported.") % {"n": len(rows)})
            return redirect("properties:tab", pk=prop.pk, tab=tab)
    if action in ("upto", "clear_unpaid"):
        n = 0
        for p in prop.payments.all():
            if action == "upto" and p.due_date and p.due_date <= date.today() and p.status != "paid" and p.amount_due:
                p.mark_paid()
                p.save()
                n += 1
            elif action == "clear_unpaid" and not p.amount_paid:
                p.delete()
                n += 1
        messages.success(request, _("%(n)s payments updated.") % {"n": n})
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    rows = list(prop.payments.all())
    return render(request, "properties/tab_plan.html", _ctx(request, prop, tab, fs=fs, gen=gen, imp=imp,
                  summary=_plan_summary(prop, rows), bc=prop.broker_commission))


def _store(prop, f, doc_type, unit=None, payment=None, is_photo=False):
    from apps.core.security import upload_problem
    if upload_problem(f, images_only=is_photo):
        return None
    return Document.objects.create(property=prop, unit=unit, payment=payment, doc_type=doc_type, is_photo=is_photo, file=f,
                                   name=f.name[:255], content_type=(f.content_type or "")[:120], size=f.size)


def _tab_documents(request, prop, tab):
    form = UploadForm(request.POST or None, request.FILES or None, user=request.user, prop=prop)
    if request.method == "POST":
        if request.POST.get("delete"):
            get_object_or_404(Document, pk=request.POST["delete"], property=prop).delete()
            messages.success(request, _("Document deleted."))
            return redirect("properties:tab", pk=prop.pk, tab=tab)
        if request.POST.get("retype"):
            d = get_object_or_404(Document, pk=request.POST["retype"], property=prop)
            d.doc_type = request.POST.get("doc_type", d.doc_type)[:80]
            d.save(update_fields=["doc_type"])
            return redirect("properties:tab", pk=prop.pk, tab=tab)
        if form.is_valid():
            dt = form.cleaned_data["new_type"].strip() or form.cleaned_data["doc_type"]
            if form.cleaned_data["new_type"].strip():
                lst = list(request.user.custom_document_types or [])
                if dt not in lst:
                    lst.append(dt)
                    request.user.custom_document_types = lst
                    request.user.save(update_fields=["custom_document_types"])
            files = request.FILES.getlist("files")
            n = sum(1 for f in files if _store(prop, f, dt, unit=form.cleaned_data["unit"]))
            messages.success(request, _("%(n)s file(s) uploaded.") % {"n": n}) if n else messages.error(request, _("Choose at least one file (max %(mb)s MB each).") % {"mb": settings.MAX_UPLOAD_MB})
            return redirect("properties:tab", pk=prop.pk, tab=tab)
    q = request.GET.get("q", "").strip()
    docs = prop.documents.filter(is_photo=False).select_related("unit", "payment")
    if q:
        docs = docs.filter(Q(name__icontains=q) | Q(doc_type__icontains=q))
    grouped = {}
    for d in docs:
        grouped.setdefault(d.doc_type, []).append(d)
    return render(request, "properties/tab_documents.html", _ctx(request, prop, tab, form=form, grouped=grouped, q=q,
                  type_choices=doc_type_choices(request.user)))


def _tab_photos(request, prop, tab):
    if request.method == "POST":
        if request.POST.get("action") == "captions":
            n = 0
            for d in prop.documents.filter(is_photo=True):
                new = (request.POST.get(f"cap{d.pk}") or "").strip()[:120]
                if f"cap{d.pk}" in request.POST and new != d.caption:
                    d.caption = new
                    d.save(update_fields=["caption"])
                    n += 1
            messages.success(request, _("Descriptions saved."))
        elif request.POST.get("cover"):
            d = get_object_or_404(Document, pk=request.POST["cover"], property=prop, is_photo=True)
            prop.documents.filter(is_cover=True).update(is_cover=False)
            d.is_cover = True
            d.save(update_fields=["is_cover"])
            messages.success(request, _("Main picture set."))
        elif request.POST.get("action") == "pexels":
            n, errors = _pexels_add(request, prop)
            if n:
                messages.success(request, _("%(n)s photo(s) added from Pexels. They are marked as illustrative wherever buyers can see them.") % {"n": n})
            for e in errors[:3]:
                messages.error(request, _("A photo could not be added: %(e)s") % {"e": e})
        elif request.POST.get("action") == "delete":
            ids = request.POST.getlist("ids")
            for d in prop.documents.filter(is_photo=True, pk__in=ids):
                d.delete()
            messages.success(request, _("%(n)s photo(s) deleted.") % {"n": len(ids)})
        else:
            n = 0
            for f in request.FILES.getlist("photos"):
                if (f.content_type or "").startswith("image/") and _store(prop, f, "Photos", is_photo=True):
                    n += 1
            messages.success(request, _("%(n)s photo(s) added.") % {"n": n})
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    return render(request, "properties/tab_photos.html", _ctx(request, prop, tab, photos=prop.documents.filter(is_photo=True).order_by("-is_cover", "created"),
                  pexels_on=_pexels_on(), pexels_ideas=[_(x) for x in ("modern living room", "modern kitchen", "bedroom interior", "bathroom interior",
                                                                      "villa swimming pool", "sea view balcony", "apartment building", "garden terrace")], pexels_q=("modern " + (prop.units.values_list("unit_type", flat=True).first() or "apartment").lower().replace("bedrooms", "bedroom apartment"))[:60],
                  cap_ideas=[
        _(x) for x in ("Building entrance", "Building front", "Reception / lobby", "Lift", "Hallway", "Living room", "Dining room", "Kitchen",
                       "Master bedroom", "Bedroom 2", "Bedroom 3", "Bathroom", "Master bathroom", "Balcony", "Terrace", "Roof", "Garden",
                       "Swimming pool", "View from the window", "Parking", "Clubhouse", "Compound gate", "Street view", "Floor plan",
                       "Under construction", "Site progress")]))


def _tab_reminders(request, prop, tab):
    from apps.notifications import engine
    form = ReminderSettingsForm(request.POST or None, instance=prop)
    fs = ReminderFormSet(request.POST or None, instance=prop, prefix="r")
    if request.method == "POST" and form.is_valid() and fs.is_valid():
        form.save()
        fs.save()
        messages.success(request, _("Reminders saved."))
        return redirect("properties:tab", pk=prop.pk, tab=tab)
    nxt = engine.upcoming(prop)
    return render(request, "properties/tab_reminders.html", _ctx(request, prop, tab, form=form, fs=fs, nxt=nxt,
                  default_days=request.user.reminder_days))


def _tab_tax(request, prop, tab):
    return render(request, "properties/tab_tax.html", _ctx(request, prop, tab, t=services.property_tax(prop)))


@login_required
def property_delete(request, pk):
    prop = own(request, pk)
    if prop.threads.exists():
        messages.error(request, _("This property has recorded conversations with buyers, so it can't be deleted — those records have to stay. "
                                  "You can withdraw the listing instead."))
        return redirect("properties:tab", pk=prop.pk, tab="listing")
    if request.method == "POST" and request.POST.get("confirm") == prop.name:
        for d in prop.documents.all():
            d.delete()
        prop.delete()
        messages.success(request, _("Property deleted."))
        return redirect("properties:dashboard")
    return render(request, "properties/property_delete.html", {"prop": prop})


def _clone_document(d, target, keep_cover):
    """Copy one stored file to another property (a real second copy — deleting one never affects the other)."""
    from django.core.files import File
    new = Document(property=target, doc_type=d.doc_type, is_photo=d.is_photo, public=d.public, caption=d.caption,
                   is_cover=keep_cover and d.is_cover, name=d.name, content_type=d.content_type, size=d.size)
    with d.file.open("rb") as fh:
        new.file.save(d.name, File(fh), save=True)
    return new


def _copy_media(src, t, photos, docs):
    """Photos and/or documents from src to t; files t already has (same name and size) are skipped. Returns how many were copied."""
    have = set(t.documents.values_list("name", "size", "is_photo"))
    keep_cover = not t.documents.filter(is_photo=True, is_cover=True).exists()
    n = 0
    for d in src.documents.filter(payment__isnull=True).order_by("-is_cover", "created"):
        if (d.is_photo and not photos) or (not d.is_photo and not docs) or (d.name, d.size, d.is_photo) in have:
            continue
        try:
            _clone_document(d, t, keep_cover)
            n += 1
        except (FileNotFoundError, OSError):
            continue                      # a file missing from storage is skipped rather than stopping the whole copy
    return n


SKIP_ON_DUPLICATE = {"id", "pk", "public_id", "created", "updated", "listed_at", "listing_requested_at", "listing_status", "listing_note",
                     "is_listed", "over_allowed", "brochure_token", "listing_views", "tax_reminded", "position", "featured_until"}


@login_required
def property_copy(request, pk):
    src = own(request, pk)
    form = CopyForm(request.POST or None, user=request.user, source=src,
                    initial={"targets": Property.objects.filter(owner=request.user, development=src.development).exclude(pk=src.pk) if src.development else []})
    if request.method == "POST" and form.is_valid():
        secs = set(form.cleaned_data["sections"])
        fields = {"devsite": ["developer", "developer_website", "development"], "finishing": ["finishing"],
                  "construction": ["construction", "delivery_date", "delivery_note"],
                  "options": ["club", "club_notes", "parking", "parking_notes", "amenities", "facilities", "lifts", "building_floors", "view"],
                  "location": ["address", "maps", "latitude", "longitude", "region", "city"], "notes": ["notes"],
                  "ownership": ["owner_name", "owner_status", "owner_notes"],
                  "purchase": ["purchase_type", "original_price", "over_amount", "buyer_name", "buyer_phones", "buyer_email",
                               "buyer_notes", "broker_used", "broker_name", "broker_company", "broker_phones", "broker_email",
                               "broker_pct", "broker_amount", "broker_notes"]}
        targets = list(form.cleaned_data["targets"])
        media = 0
        with transaction.atomic():
            new_name = (form.cleaned_data.get("new_name") or "").strip()
            if new_name:
                dup = Property(owner=request.user)
                for f in Property._meta.concrete_fields:
                    if f.name not in SKIP_ON_DUPLICATE and f.name != "owner":
                        setattr(dup, f.attname, getattr(src, f.attname))
                dup.name = new_name[:150]
                dup.position = (Property.objects.filter(owner=request.user).order_by("-position").values_list("position", flat=True).first() or 0) + 1
                dup.save()
                for u in src.units.all():
                    u.pk, u.property = None, dup
                    u.save()
                targets.append(dup)
            for t in targets:
                for s, fl in fields.items():
                    if s in secs:
                        for f in fl:
                            setattr(t, f, getattr(src, f))
                t.save()
                if "contacts" in secs:
                    t.contacts.all().delete()
                    for c in src.contacts.all():
                        c.pk, c.property = None, t
                        c.save()
                if "unitspec" in secs and src.units.exists():
                    su = src.units.first()
                    for u in t.units.all():
                        for f in ("unit_type", "bedrooms", "bathrooms", "size", "garden", "garden_area", "roof_area", "levels", "land_area", "residential"):
                            setattr(u, f, getattr(su, f))
                        u.save()
                if "plan" in secs:
                    t.payments.all().delete()
                    Payment.objects.bulk_create([Payment(property=t, payment_type=p.payment_type, label=p.label, due_date=p.due_date,
                                                         amount_due=p.amount_due, notes=p.notes) for p in src.payments.all()])
                if "photos" in secs or "docs" in secs:
                    media += _copy_media(src, t, "photos" in secs, "docs" in secs)
        msg = _("Copied to %(n)s propert(ies).") % {"n": len(targets)}
        if media:
            msg += " " + _("%(m)s photo(s) and file(s) copied too.") % {"m": media}
        messages.success(request, msg)
        if new_name:
            return redirect("properties:tab", pk=targets[-1].pk, tab="overview")
        return redirect("properties:tab", pk=src.pk, tab="overview")
    return render(request, "properties/property_copy.html", {"prop": src, "form": form,
                                                             "n_photos": src.documents.filter(is_photo=True).count(),
                                                             "n_docs": src.documents.filter(is_photo=False, payment__isnull=True).count()})


@login_required
def nearby(request, pk, cat):
    """GET ?r=<metres>: places of one category around the property (OpenStreetMap, cached).
    If this server can't reach OpenStreetMap, the browser runs the search itself and POSTs the result back to be cached."""
    import json as _json

    from django.http import JsonResponse

    from apps.core import nearby as nb
    from apps.siteadmin.models import SiteSettings
    prop = own(request, pk)
    if cat not in nb.CATEGORIES or prop.latitude is None:
        raise Http404
    conf = SiteSettings.get()
    radius = nb.radius_of(request.GET.get("r"), conf)
    if request.method == "POST":
        try:
            items = _json.loads(request.body or b"[]")
        except ValueError:
            return JsonResponse({"ok": False}, status=400)
        return JsonResponse({"ok": True, "r": radius,
                             "items": nb.store(prop.latitude, prop.longitude, cat, radius, items if isinstance(items, list) else [])})
    # Google (when chosen in Site admin): its own saved results, never mixed with OpenStreetMap's.
    note = ""
    if conf.use_google:
        gcat = "g~" + cat
        hit = None if request.GET.get("refresh") == "1" else nb.cached(prop.latitude, prop.longitude, gcat, radius)
        if hit is not None:
            return JsonResponse({"ok": True, "r": radius, "src": "google", "items": hit})
        try:
            found = nb.google(prop.latitude, prop.longitude, cat, radius, conf.google_key, request.LANGUAGE_CODE[:2])
            return JsonResponse({"ok": True, "r": radius, "src": "google",
                                 "items": nb.store(prop.latitude, prop.longitude, gcat, radius, found)})
        except Exception as e:  # noqa: BLE001
            return JsonResponse({"ok": False, "r": radius, "src": "google", "note": str(e)[:300]})
    # Never wait for OpenStreetMap inside a web request (that would tie up the site):
    # answer from the saved results, or hand the search to the browser, which posts the result back.
    hit = None if request.GET.get("refresh") == "1" else nb.cached(prop.latitude, prop.longitude, cat, radius)
    if hit is not None:
        return JsonResponse({"ok": True, "r": radius, "src": "osm", "note": note, "items": hit})
    lat, lon, _k = nb.key_for(prop.latitude, prop.longitude, cat, radius)
    return JsonResponse({"ok": False, "note": note, "r": radius, "query": nb.build_query(lat, lon, cat, radius), "mirrors": nb.mirrors(conf)})


# ---------------------------------------------------------------- files
@login_required
def document_file(request, pk):
    d = get_object_or_404(Document, pk=pk)
    if d.property.owner_id != request.user.id and not request.user.is_staff:
        raise PermissionDenied
    as_attachment = request.GET.get("dl") == "1"
    from apps.core.security import serve
    return serve(d.file, d.name, download=as_attachment)


@login_required
@require_POST
def receipt_upload(request, pk):
    p = get_object_or_404(Payment, pk=pk, property__owner=request.user)
    n = sum(1 for f in request.FILES.getlist("receipts") if _store(p.property, f, "Payment receipts", payment=p))
    messages.success(request, _("%(n)s receipt(s) attached.") % {"n": n})
    return safe_redirect(request, request.POST.get("next"), reverse("properties:payment_edit", args=[p.pk]))


@login_required
@require_POST
def document_delete(request, pk):
    d = get_object_or_404(Document, pk=pk, property__owner=request.user)
    d.delete()
    messages.success(request, _("Deleted."))
    return safe_redirect(request, request.POST.get("next"), "properties:dashboard")


# ---------------------------------------------------------------- tax calculator & report
@login_required
def tax_calculator(request):
    mv = request.GET.get("mv") or ""
    from .utils import parse_amount
    res = tax.calc(parse_amount(mv) or 0, residential=request.GET.get("use", "res") == "res",
                   primary=bool(request.GET.get("primary")), on_time=request.GET.get("ontime", "1") == "1")
    props = services.user_properties(request.user)
    rows = [(p, services.property_tax(p)) for p in props]
    return render(request, "properties/tax.html", {"res": res, "mv": mv, "rows": rows, "get": request.GET})


@login_required
def report(request):
    ids = [int(x) for x in request.GET.get("ids", "").split(",") if x.isdigit()]
    props = services.user_properties(request.user).filter(pk__in=ids) if ids else services.user_properties(request.user)
    data = []
    for p in props:
        pays = list(p.payments.all())
        data.append({"p": p, "stats": services.stats(pays), "pays": pays, "tax": services.property_tax(p),
                     "maint": services.maintenance_info(pays)})
    return render(request, "properties/report.html", {"data": data, "today": date.today()})


# ---------------------------------------------------------------- brochure (print / share)
class _Url:
    """A function templates may receive without calling it themselves ({{ photo_url|call:doc }})."""
    do_not_call_in_templates = True

    def __init__(self, f):
        self.f = f

    def __call__(self, d):
        return self.f(d)


def _brochure_html(request, prop, langs, photo_url):
    """The brochure rendered once per language (English, Arabic or both), ready to print."""
    from django.template.loader import render_to_string
    from django.utils import translation
    from django.utils.safestring import mark_safe

    from apps.listings.valuation import valuate
    pays = [p for p in prop.payments.all() if p.payment_type != "Property tax"]
    photos = sorted([d for d in prop.documents.all() if d.is_photo], key=lambda d: (not d.is_cover, d.created))[:13]
    listed = prop.is_listed and prop.listing_status == "approved"
    ctx = {"prop": prop, "units": list(prop.units.all()), "facts": prop.listing_facts(), "s": services.stats(pays),
           "pays": sorted(pays, key=lambda p: (p.due_date or date.max, p.pk)), "cover": photos[0] if photos else None, "photos": photos[1:],
           "photo_url": _Url(photo_url), "v": valuate(prop) if listed else None, "owner": prop.owner, "site": settings.SITE_URL}
    parts = []
    for lang in langs:
        with translation.override(lang):
            parts.append(mark_safe(render_to_string("properties/_brochure_part.html", {**ctx, "lang": lang, "rtl": lang == "ar"}, request=request)))
    return parts


def _langs(request):
    v = request.GET.get("lang") or "both"
    return (["en", "ar"] if v == "both" else [v] if v in ("en", "ar") else ["en", "ar"]), (v if v in ("en", "ar", "both") else "both")


@login_required
def brochure(request, pk):
    """Owner's page: choose the language, print or save as PDF, and create or stop a share link."""
    import secrets as _secrets
    prop = own(request, pk)
    if request.method == "POST":
        act = request.POST.get("action")
        if act == "link_on" and not prop.brochure_token:
            prop.brochure_token = _secrets.token_urlsafe(24)
            messages.success(request, _("Share link created — anyone with the link can see this brochure until you stop it."))
        elif act == "link_off":
            prop.brochure_token = ""
            messages.success(request, _("The share link has been switched off. The old link no longer works."))
        elif act == "options":
            prop.brochure_plan, prop.brochure_contact = bool(request.POST.get("plan")), bool(request.POST.get("contact"))
            messages.success(request, _("Saved."))
        prop.save(update_fields=["brochure_token", "brochure_plan", "brochure_contact"])
        return redirect(reverse("properties:brochure", args=[prop.pk]) + "?lang=" + (request.POST.get("lang") or "both"))
    langs, cur = _langs(request)
    parts = _brochure_html(request, prop, langs, lambda d: reverse("properties:file", args=[d.pk]))
    link = request.build_absolute_uri(reverse("core:brochure", args=[prop.brochure_token])) if prop.brochure_token else ""
    return render(request, "properties/brochure.html", {"prop": prop, "parts": parts, "cur": cur, "link": link, "owner_view": True})


def brochure_public(request, token):
    """Anyone with the owner's share link: the same brochure, read-only."""
    prop = get_object_or_404(Property.objects.select_related("owner"), brochure_token=token) if len(token) >= 20 else None
    if prop is None or not prop.owner.is_active:
        raise Http404
    langs, cur = _langs(request)
    parts = _brochure_html(request, prop, langs, lambda d: reverse("core:brochure_photo", args=[token, d.pk]))
    resp = render(request, "properties/brochure.html", {"prop": prop, "parts": parts, "cur": cur, "link": request.build_absolute_uri(request.path),
                                                        "owner_view": False})
    resp["X-Robots-Tag"] = "noindex, nofollow"
    return resp


def brochure_photo(request, token, doc):
    from apps.core.security import serve
    prop = get_object_or_404(Property, brochure_token=token) if len(token) >= 20 else None
    if prop is None:
        raise Http404
    d = get_object_or_404(Document, pk=doc, property=prop, is_photo=True)
    return serve(d.file, d.name, public=True)


# ---------------------------------------------------------------- Pexels stock photos for a property's gallery
def _pexels_on():
    from apps.siteadmin.models import SiteSettings
    conf = SiteSettings.get()
    return bool(conf.pexels_members and conf.pexels_key_enc)


@login_required
def pexels_search(request, pk):
    """Search Pexels from the Photos tab (through our server, so the API key never reaches the browser)."""
    from django.http import JsonResponse

    from apps.core.security import throttled
    from apps.siteadmin import photos
    own(request, pk)
    if not _pexels_on():
        return JsonResponse({"error": _("Pexels photos are switched off.")}, status=404)
    if throttled(request, "pexels", 60, 3600):
        return JsonResponse({"error": _("Too many searches in a short time. Please try again later.")}, status=429)
    try:
        items, more = photos.pexels_find(request.GET.get("q", ""), page=request.GET.get("page") or 1)
    except photos.PhotoError as e:
        return JsonResponse({"error": str(e)[:200]}, status=502)
    except Exception:  # noqa: BLE001
        return JsonResponse({"error": _("Pexels could not be reached right now.")}, status=502)
    return JsonResponse({"items": [{k: c[k] for k in ("id", "thumb", "w", "h", "alt", "credit", "page")} for c in items], "more": more})


def _pexels_add(request, prop):
    """Download the chosen Pexels photos into this property (at most 12 at a time)."""
    from django.core.files.base import ContentFile

    from apps.core.security import throttled
    from apps.siteadmin import photos
    ids = [i for i in request.POST.getlist("pexels") if i.isdigit()][:12]
    if not ids or not _pexels_on():
        return 0, []
    if throttled(request, "pexels_add", 60, 3600):
        return 0, [_("Too many photos in a short time. Please try again later.")]
    have = set(prop.documents.filter(stock="pexels").values_list("source_url", flat=True))
    n, errors = 0, []
    for pid in ids:
        try:
            data, c = photos.pexels_download(pid)
        except Exception as e:  # noqa: BLE001
            errors.append(str(e)[:120])
            continue
        if c["page"] and c["page"] in have:
            continue
        d = Document(property=prop, doc_type="Photos", is_photo=True, stock="pexels", credit=c["credit"], source_url=c["page"],
                     caption=c["alt"][:120], name=f"pexels-{c['id']}.jpg", content_type="image/jpeg", size=len(data))
        d.file.save(f"pexels-{c['id']}.jpg", ContentFile(data), save=True)
        have.add(c["page"])
        n += 1
    return n, errors


# ---------------------------------------------------------------- sales booklet (designed A4 PDF)
def _booklet_response(request, prop, link=""):
    from django.utils.text import slugify

    from . import booklet
    lang = request.GET.get("lang") if request.GET.get("lang") in ("en", "ar") else (getattr(request.user, "language", "") or request.LANGUAGE_CODE or "en")[:2]
    lang = lang if lang in ("en", "ar") else "en"
    if request.GET.get("format") != "html":
        data = booklet.pdf(prop, lang, link)
        if data:
            name = f"{slugify(prop.listing_title or prop.display_name) or 'property'}-{prop.ref}-{lang}.pdf"
            resp = HttpResponse(data, content_type="application/pdf")
            resp["Content-Disposition"] = f'{"attachment" if request.GET.get("download") else "inline"}; filename="{name}"'
            resp["X-Content-Type-Options"] = "nosniff"
            return resp
    return HttpResponse(booklet.html(prop, lang, link, screen=_("Preview — use your browser's Print → Save as PDF to keep a copy.")))


@login_required
def booklet(request, pk):
    prop = own(request, pk)
    link = request.build_absolute_uri(reverse("core:brochure", args=[prop.brochure_token])) if prop.brochure_token else ""
    return _booklet_response(request, prop, link)


def booklet_public(request, token):
    prop = get_object_or_404(Property.objects.select_related("owner"), brochure_token=token) if len(token) >= 20 else None
    if prop is None or not prop.owner.is_active:
        raise Http404
    resp = _booklet_response(request, prop, request.build_absolute_uri(reverse("core:brochure", args=[token])))
    resp["X-Robots-Tag"] = "noindex, nofollow"
    return resp
