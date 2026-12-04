"""The sales booklet: a designed, photo-led A4 PDF that presents one property to buyers."""
import base64
import io
from datetime import date
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import translation
from django.utils.translation import gettext as _

from . import charts, services

GREEN, GOLD = "#0b6b5c", "#d9a23b"


def _ltr(text):
    """Keep numbers and units in reading order inside Arabic text."""
    return "\u202a" + str(text) + "\u202c"


def _data_uri(doc, width=1600, quality=80):
    """A photo, resized for print and embedded in the PDF."""
    from PIL import Image, ImageOps
    try:
        with doc.file.open("rb") as fh:
            im = ImageOps.exif_transpose(Image.open(fh)).convert("RGB")
    except Exception:  # noqa: BLE001 (missing or broken file: just leave it out)
        return ""
    im.thumbnail((width, width))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


def _qr(text):
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=10, border=1)
    buf = io.BytesIO()
    img.save(buf)
    return "data:image/svg+xml;base64," + base64.b64encode(buf.getvalue()).decode()


def _art(prop):
    from apps.core.templatetags.pms import region_art
    p = Path(settings.BASE_DIR) / "static" / region_art(prop.art_slot()).replace(settings.STATIC_URL, "", 1).lstrip("/")
    if p.exists() and p.suffix in (".svg", ".jpg", ".jpeg", ".png"):
        kind = "svg+xml" if p.suffix == ".svg" else "jpeg" if p.suffix in (".jpg", ".jpeg") else "png"
        return f"data:image/{kind};base64," + base64.b64encode(p.read_bytes()).decode()
    return ""


def context(prop, lang, link=""):
    from apps.listings.valuation import valuate
    with translation.override(lang):
        docs = sorted([d for d in prop.documents.all() if d.is_photo], key=lambda d: (not d.is_cover, d.created))
        photos = []
        for d in docs[:13]:
            uri = _data_uri(d, 2000 if not photos else 1400)
            if uri:
                photos.append({"src": uri, "caption": d.caption, "credit": d.credit_line})
        cover = photos[0] if photos else {"src": _art(prop), "caption": "", "credit": _("Illustrative picture")}
        gallery = photos[1:]
        # layout: one large photo, then pairs; another large one every 5 photos
        side = 0
        for i, ph in enumerate(gallery):
            ph["wide"] = i % 5 == 0 or (i == len(gallery) - 1 and side == 0)
            if ph["wide"]:
                side = 0
            else:
                ph["left"], side = side == 0, 1 - side
        units = list(prop.units.all())
        us, facts = prop.unit_summary(), prop.listing_facts()
        pays = sorted([p for p in prop.payments.all() if p.payment_type != "Property tax"], key=lambda p: (p.due_date or date.max, p.pk))
        s = services.stats(pays)
        listed = prop.is_listed and prop.listing_status == "approved"
        v = valuate(prop) if listed else None

        def handover():
            if prop.construction == "Completed":
                return _("Ready to move in")
            return prop.delivery_note or (prop.delivery_date.strftime("%b %Y") if prop.delivery_date else _("Under construction"))

        key = [(_("Bedrooms"), us["beds"] or ""), (_("Size"), _ltr(f"{us['size']:.0f} m²") if us["size"] else ""),
               (_("Bathrooms"), facts["baths"] or ""), (_("Handover"), handover())]
        kinds = sorted({u.get_villa_kind_display() for u in units if u.villa_kind})
        plot = sum((u.land_area or 0) for u in units)
        more = [(_("Type"), ", ".join(sorted({_(u.unit_type) for u in units if u.unit_type}))),
                (_("Kind of villa"), ", ".join(str(k) for k in kinds)),
                (_("Plot / land area"), _ltr(f"{plot:.0f} m²") if plot else ""),
                (_("Private pool"), _("Yes") if any(u.private_pool for u in units) else ""),
                (_("Floor"), _ltr(f"{facts['floor']}" + (f" / {prop.building_floors}" if prop.building_floors else "")) if facts["floor"] else ""),
                (_("Finishing"), _(prop.finishing) if prop.finishing else ""), (_("View"), prop.get_view_display() if prop.view else ""),
                (_("Garden"), _ltr(f"{facts['garden_area']:.0f} m²") if facts["garden_area"] else ""),
                (_("Roof / terrace"), _ltr(f"{facts['roof_area']:.0f} m²") if facts["roof_area"] else ""),
                (_("Parking spaces"), prop.parking or ""), (_("Lifts"), prop.lifts if prop.lifts is not None else ""),
                (_("Furniture"), prop.get_furnishing_display() if prop.furnishing else ""), (_("Faces"), prop.get_facing_display() if prop.facing else ""),
                (_("Year built"), prop.year_built or ""), (_("Club membership"), _(prop.club) if prop.club else ""),
                (_("Development"), prop.development), (_("Developer"), prop.developer)]
        plan = None
        if prop.brochure_plan and pays:
            open_ = [p for p in pays if p.status != "paid" and (p.remaining or 0) > 0]
            years = charts.yearly(pays)
            plan = {"s": s, "donut": charts.donut([(s["paid"], GREEN), (s["out"], GOLD)], size=170, center=f"{s['pct']}%"),
                    "chart": charts.columns(years, width=520, height=165, colours=(GREEN, GOLD))
                    if len(years) > 1 else "",
                    "next": open_[:8], "more": max(0, len(open_) - 8), "facts": facts}
        maps = f"https://www.google.com/maps/search/?api=1&query={prop.latitude},{prop.longitude}" if prop.latitude is not None else ""
        public = ""
        if listed:
            from django.urls import reverse
            public = settings.SITE_URL.rstrip("/") + reverse("listings:detail", args=[prop.public_id])
        owner = prop.owner
        import re
        title = prop.listing_title or prop.display_name or ""
        note, highlights, deal, value_rows = story(prop, v, facts, us, s, units)
        price_fmt = (v["sym"] + f"{float(v['price_foreign']):,.0f}") if v else ""
        return {"price_fmt": _ltr(price_fmt) if price_fmt else "", "note": note, "highlights": highlights, "deal": deal, "value_rows": value_rows, "watermark": watermark(),
                "prop": prop, "lang": lang, "rtl": lang == "ar", "title_dir": "rtl" if re.search(r"[\u0600-\u06FF]", title) else "ltr", "cover": cover, "gallery": gallery, "units": units,
                "key": [k for k in key if k[1] not in ("", None)], "more": [k for k in more if k[1] not in ("", None)],
                "amenities": list(dict.fromkeys(list(prop.facilities or []) + prop.amenity_list())), "v": v, "plan": plan,
                "legal": prop.title_type or prop.mortgaged or prop.disputes,
                "maps_qr": _qr(maps) if maps else "", "maps": maps, "link": public or link, "link_qr": _qr(public or link) if (public or link) else "",
                "contact": {"name": owner.company_name or owner.display_name, "phone": owner.phone, "email": owner.contact_email or owner.email}
                if prop.brochure_contact else None,
                "today": date.today(), "site": getattr(settings, "APP_NAME", "Diyar.market"), "fonts": _fonts()}


def _fonts():
    base = Path(settings.BASE_DIR) / "static" / "vendor" / "fonts"
    return {k: (base / f).as_uri() for k, f in (("latin", "jakarta.woff2"), ("ar", "plex-arabic-400.woff2"),
                                                 ("ar6", "plex-arabic-600.woff2")) if (base / f).exists()}


def html(prop, lang, link="", screen=""):
    ctx = {**context(prop, lang, link), "screen": screen}
    with translation.override(lang):
        return render_to_string("properties/booklet.html", ctx)


def pdf(prop, lang, link=""):
    """PDF bytes, or None when the PDF engine isn't installed (the HTML version is shown instead)."""
    import logging
    for name in ("fontTools", "weasyprint"):
        logging.getLogger(name).setLevel(logging.ERROR)
    try:
        from weasyprint import HTML
    except Exception:  # noqa: BLE001 (library or its system packages missing)
        return None
    import warnings
    doc = html(prop, lang, link)
    logging.disable(logging.WARNING)          # the font tools are very chatty while embedding fonts
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return HTML(string=doc, base_url=str(settings.BASE_DIR)).write_pdf()
    finally:
        logging.disable(logging.NOTSET)


# ---------------------------------------------------------------- the written note and the selling points
def _money(v):
    from apps.core.templatetags.pms import egp
    return _ltr(egp(v))


def story(prop, v, facts, us, s, units):
    """A short note about the home and its selling points, written from the details the owner entered.
    Call inside translation.override(lang). Returns (note_paragraphs, highlights, deal, value_rows)."""
    from decimal import Decimal
    today = date.today()
    types = sorted({_(u.unit_type) for u in units if u.unit_type})
    kind = types[0] if len(types) == 1 else _("home")
    where = ", ".join(x for x in [prop.development, prop.city] if x) or str(prop.get_region_display() or "")
    note = []

    # paragraph 1 — what it is
    bits = []
    if us["beds"]:
        bits.append(_("%(n)s-bedroom") % {"n": us["beds"]})
    first = _("This %(desc)s %(kind)s") % {"desc": " ".join(bits), "kind": kind} if bits else _("This %(kind)s") % {"kind": kind}
    s1 = first
    if us["size"]:
        s1 += " " + _("offers %(size)s of living space") % {"size": _ltr(f"{us['size']:.0f} m²")}
    if where:
        s1 += " " + _("in %(where)s") % {"where": where}
    if prop.developer:
        s1 += ", " + _("built by %(dev)s") % {"dev": prop.developer}
    note.append(s1.strip() + ".")
    extra = []
    if prop.finishing:
        extra.append(_("It comes %(fin)s") % {"fin": _(prop.finishing).lower()})
    if prop.view:
        extra.append(_("with a %(view)s view") % {"view": prop.get_view_display().lower()})
    if facts["garden_area"]:
        extra.append(_("a private garden of %(a)s") % {"a": _ltr(f"{facts['garden_area']:.0f} m²")})
    if facts["roof_area"]:
        extra.append(_("a roof terrace of %(a)s") % {"a": _ltr(f"{facts['roof_area']:.0f} m²")})
    if extra:
        note[-1] += " " + ", ".join(extra) + "."
    if prop.construction == "Completed":
        note[-1] += " " + _("It is finished and ready to move in.")
    elif prop.delivery_note or prop.delivery_date:
        note[-1] += " " + _("Handover is expected %(when)s.") % {"when": prop.delivery_note or prop.delivery_date.strftime("%b %Y")}

    # paragraph 2 — the money
    if v:
        p2 = _("The asking price is %(price)s, paid to the owner.") % {"price": _money(v["price"])}
        if v["remaining"]:
            p2 += " " + _("The buyer then continues the remaining %(rest)s with the developer") % {"rest": _money(v["remaining"])}
            if facts["years_left"]:
                p2 += " " + _("over about %(y)s years") % {"y": facts["years_left"]}
            p2 += "."
        if v["discount_pct"]:
            p2 += " " + _("The owner has reduced the price by %(pct)s%% for a quicker sale.") % {"pct": f"{float(v['discount_pct']):g}"}
        note.append(p2)
    elif s["total"]:
        note.append(_("The owner has already paid %(pct)s%% of the %(total)s contract to the developer.") % {"pct": s["pct"], "total": _money(s["total"])})

    # selling points
    hl = []

    def add(title, text=""):
        hl.append({"t": title, "x": text})
    deal = None
    if v and v["discount_pct"]:
        pct = f"{float(v['discount_pct']):g}"
        deal = {"pct": pct, "save": v["discount"]}
        add(_("Reduced by %(pct)s%%") % {"pct": pct}, _("You save %(amt)s on the owner's price.") % {"amt": _money(v["discount"])})
    dev_saving = None
    if v and prop.developer_price_now and v["total"] < prop.developer_price_now:
        dev_saving = prop.developer_price_now - v["total"]
        add(_("Cheaper than new from the developer"),
            _("%(amt)s less than the developer charges for the same unit today.") % {"amt": _money(dev_saving)})
    if prop.negotiable:
        add(_("Open to offers"), _("The owner is willing to discuss the price."))
    if prop.construction == "Completed":
        add(_("Ready to move in"), _("No waiting for handover."))
    elif prop.delivery_date and (prop.delivery_date - today).days <= 400:
        add(_("Handover soon"), prop.delivery_note or prop.delivery_date.strftime("%b %Y"))
    if s["total"] and s["pct"] >= 25:
        add(_("%(pct)s%% already paid") % {"pct": s["pct"]}, _("A big part of the price is behind you."))
    if facts["installment"] and facts["years_left"] and facts["years_left"] >= 1:
        add(_("Easy payment plan"), _("%(amt)s %(freq)s for about %(y)s years.") % {
            "amt": _money(facts["installment"]), "freq": _(facts["frequency"] or "per installment"), "y": facts["years_left"]})
    if prop.view in ("Sea", "Lagoon", "Nile", "Golf", "Pool", "Garden", "Park"):
        add(_("%(view)s view") % {"view": prop.get_view_display()})
    if facts["garden_area"] or facts["roof_area"]:
        add(_("Private outdoor space"), " · ".join(x for x in [
            _("garden %(a)s") % {"a": _ltr(f"{facts['garden_area']:.0f} m²")} if facts["garden_area"] else "",
            _("roof %(a)s") % {"a": _ltr(f"{facts['roof_area']:.0f} m²")} if facts["roof_area"] else ""] if x))
    if prop.title_type in ("registered", "court") and not prop.mortgaged and not prop.disputes:
        add(_("Clean papers"), _("%(t)s, no mortgage, no court case.") % {"t": prop.get_title_type_display()})
    if any(u.private_pool for u in units):
        add(_("Private swimming pool"))
    if prop.furnishing == "furnished":
        add(_("Fully furnished"))
    am = list(dict.fromkeys(list(prop.facilities or []) + prop.amenity_list()))
    if am:
        add(_("Compound facilities"), ", ".join(_(a) for a in am[:4]))

    # price & value table
    rows = []
    if v:
        rows.append((_("Asking price (paid to the owner)"), _money(v["price"])))
        if v["discount"]:
            rows.append((_("Price before the reduction"), _money(v["before_discount"])))
        if v["remaining"]:
            rows.append((_("Still to pay the developer"), _money(v["remaining"])))
            rows.append((_("Total cost to you"), _money(v["total"]), True))
        if us["size"]:
            rows.append((_("Total cost per m²"), _money(Decimal(v["total"]) / Decimal(us["size"]))))
        if prop.developer_price_now:
            rows.append((_("Same unit from the developer today"), _money(prop.developer_price_now)))
            if dev_saving:
                rows.append((_("You save"), _money(dev_saving), True))
    elif prop.contract_value:
        rows.append((_("Contract value"), _money(prop.contract_value)))
        if facts["per_m2"]:
            rows.append((_("Contract price per m²"), _money(facts["per_m2"])))
    return note, hl[:9], deal, [r if len(r) == 3 else (*r, False) for r in rows]


WATERMARK = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="440" height="260" viewBox="0 0 440 260">'
    '<g font-family="DejaVu Sans, Arial, sans-serif" font-weight="700" font-size="21" fill="#0b6b5c" fill-opacity=".05" text-anchor="middle">'
    '<text transform="translate(110 75) rotate(-24)">Diyar.market</text>'
    '<text transform="translate(330 205) rotate(-24)">Diyar.market</text></g></svg>')


def watermark():
    return "data:image/svg+xml;base64," + base64.b64encode(WATERMARK.encode()).decode()
