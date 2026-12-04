"""Data export (ZIP with JSON, Excel and files) and import (web export or offline-app export)."""
import base64
import io
import json
import zipfile
from datetime import date, datetime
from decimal import Decimal

from django.core.files.base import ContentFile
from django.db import transaction

from apps.properties.models import BankAccount, Contact, Document, Payment, Property, Unit
from apps.properties.utils import parse_coords

PROP_FIELDS = [f.name for f in Property._meta.fields if f.name not in ("id", "owner", "public_id", "created", "updated")]
UNIT_FIELDS = [f.name for f in Unit._meta.fields if f.name not in ("id", "property")]
CONTACT_FIELDS = ["name", "job", "company", "phones", "email", "notes"]
PAY_FIELDS = ["payment_type", "label", "due_date", "amount_due", "amount_paid", "paid_date", "gbp_paid", "method", "via", "reference", "notes"]


def _j(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return str(v)
    return v


def export_dict(user):
    props = []
    for p in Property.objects.filter(owner=user).prefetch_related("units", "contacts", "payments", "documents"):
        props.append({
            "id": p.pk, **{f: _j(getattr(p, f)) for f in PROP_FIELDS},
            "units": [{"id": u.pk, **{f: _j(getattr(u, f)) for f in UNIT_FIELDS}} for u in p.units.all()],
            "contacts": [{f: getattr(c, f) for f in CONTACT_FIELDS} for c in p.contacts.all()],
            "payments": [{"id": x.pk, **{f: _j(getattr(x, f)) for f in PAY_FIELDS}, "account": x.account.name if x.account else ""}
                         for x in p.payments.all()],
            "documents": [{"id": d.pk, "doc_type": d.doc_type, "name": d.name, "is_photo": d.is_photo, "public": d.public,
                           "unit": d.unit_id, "payment": d.payment_id, "content_type": d.content_type,
                           "path": f"files/{d.pk}_{d.name}"} for d in p.documents.all()],
        })
    profile = {k: _j(getattr(user, k)) for k in ("email", "full_name", "phone", "whatsapp", "country", "city", "address",
                                                  "contact_email", "language", "currency", "theme", "custom_payment_types",
                                                  "custom_document_types", "combined_developments")}
    return {"format": "pms-web-export", "version": 1, "exported": datetime.now().isoformat(), "profile": profile,
            "bank_accounts": [a.name for a in BankAccount.objects.filter(owner=user)], "properties": props}


def export_zip(user):
    data = export_dict(user)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("data.json", json.dumps(data, ensure_ascii=False, indent=1))
        z.writestr("data.xlsx", export_xlsx(user))
        for d in Document.objects.filter(property__owner=user):
            try:
                with d.file.open("rb") as fh:
                    z.writestr(f"files/{d.pk}_{d.name}", fh.read())
            except FileNotFoundError:
                continue
    return buf.getvalue()


def export_xlsx(user):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook()
    sheets = {
        "Properties": (["Property", "Development", "Developer", "Contract value (EGP)", "Construction", "Delivery", "Purchase type",
                        "Original price", "Over", "Broker commission", "Owner", "Ownership status", "Address", "Listed"],
                       [[p.name, p.development, p.developer, p.contract_value, p.construction, p.delivery_date, p.purchase_type,
                         p.original_price, p.over_amount, p.broker_commission, p.owner_name, p.owner_status, p.address, p.is_listed]
                        for p in Property.objects.filter(owner=user)]),
        "Units": (["Property", "Label", "Type", "Building", "Floor", "Flat", "Plot", "Levels", "Bedrooms", "Bathrooms", "Size m2", "Garden"],
                  [[u.property.display_name, u.label, u.unit_type, u.building, u.floor, u.flat, u.plot, ", ".join(u.levels or []),
                    u.bedrooms, u.bathrooms, u.size, u.garden] for u in Unit.objects.filter(property__owner=user).select_related("property")]),
        "Payments": (["Property", "Type", "Description", "Due date", "EGP due", "EGP paid", "Date paid", "GBP paid", "Method", "Reference", "Status", "Notes"],
                     [[x.property.display_name, x.payment_type, x.label, x.due_date, x.amount_due, x.amount_paid, x.paid_date, x.gbp_paid,
                       x.method, x.reference, x.status, x.notes] for x in Payment.objects.filter(property__owner=user).select_related("property")]),
        "Contacts": (["Property", "Name", "Job", "Company", "Phones", "Email"],
                     [[c.property.display_name, c.name, c.job, c.company, c.phones, c.email] for c in Contact.objects.filter(property__owner=user).select_related("property")]),
        "Documents": (["Property", "Type", "File", "Size (KB)", "Added"],
                      [[d.property.display_name, d.doc_type, d.name, round(d.size / 1024), d.created.replace(tzinfo=None)]
                       for d in Document.objects.filter(property__owner=user).select_related("property")]),
    }
    first = True
    for title, (head, rows) in sheets.items():
        ws = wb.active if first else wb.create_sheet()
        first = False
        ws.title = title
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True)
        for r in rows:
            ws.append([float(v) if isinstance(v, Decimal) else v for v in r])
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = 18
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ------------------------------------------------------------------ import
def _d(v):
    if v in (None, ""):
        return None
    try:
        return Decimal(str(v))
    except Exception:  # noqa: BLE001
        return None


def _date(v):
    if not v:
        return None
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def from_offline(S, docs):
    """Convert the offline app's state (v2.x) into the web export structure."""
    rows_by_prop = {}
    for r in S.get("rows", []):
        rows_by_prop.setdefault(r.get("prop"), []).append(r)
    acct = {a["id"]: a["name"] for a in S.get("accounts", [])}
    props = []
    for p in S.get("props", []):
        pu = p.get("purchase") or {}
        br, by = pu.get("broker") or {}, pu.get("buyer") or {}
        c = parse_coords(p.get("maps") or "")
        props.append({
            "id": p["id"], "name": p.get("name") or "Property", "development": p.get("development", ""), "developer": p.get("developer", ""),
            "developer_website": p.get("website", ""), "contract_value": p.get("contract"), "finishing": p.get("finishing", ""),
            "construction": p.get("construction", ""), "delivery_date": p.get("delivery") or None, "delivery_note": p.get("deliveryNote", ""),
            "club": p.get("club", ""), "club_notes": p.get("clubNotes", ""), "parking": p.get("parking"), "parking_notes": p.get("parkingNotes", ""),
            "amenities": p.get("amenities", ""), "address": p.get("address", ""), "maps": p.get("maps", ""),
            "latitude": str(c[0]) if c else None, "longitude": str(c[1]) if c else None,
            "owner_name": p.get("ownerName", ""), "owner_status": p.get("ownerStatus", ""), "owner_notes": p.get("ownerNotes", ""),
            "purchase_type": pu.get("type", ""), "original_price": pu.get("origPrice"), "over_amount": pu.get("over"),
            "buyer_name": by.get("name", ""), "buyer_phones": by.get("phones", ""), "buyer_email": by.get("email", ""), "buyer_notes": by.get("notes", ""),
            "broker_used": bool(br.get("used")), "broker_name": br.get("name", ""), "broker_company": br.get("company", ""),
            "broker_phones": br.get("phones", ""), "broker_email": br.get("email", ""), "broker_pct": br.get("pct"),
            "broker_amount": br.get("amount"), "broker_notes": br.get("notes", ""), "notes": p.get("notes", ""), "color": p.get("color", 1),
            "units": [{"id": u.get("id"), "label": u.get("label", ""), "unit_type": u.get("type", ""), "building": u.get("building", ""),
                       "floor": u.get("floor", ""), "flat": u.get("flat", ""), "plot": u.get("plot", ""), "levels": u.get("levels") or [],
                       "land_area": u.get("land"), "bedrooms": u.get("bedrooms"), "bathrooms": u.get("bathrooms"), "size": u.get("size"),
                       "garden": bool(u.get("garden")), "market_value": u.get("mv"), "residential": u.get("use") != "Non-residential",
                       "primary_residence": bool(u.get("primary"))} for u in p.get("units", [])],
            "contacts": [{k: c.get(k, "") for k in CONTACT_FIELDS} for c in p.get("contacts", []) if c.get("name") or c.get("phones")],
            "payments": [{"id": r.get("id"), "payment_type": r.get("type") or "Installment", "label": r.get("label", ""), "due_date": r.get("due"),
                          "amount_due": r.get("egpDue") or 0, "amount_paid": r.get("egpPaid"), "paid_date": r.get("paidDate") or None,
                          "gbp_paid": r.get("gbpPaid"), "method": r.get("method", ""), "via": r.get("via", ""), "reference": r.get("ref", ""),
                          "notes": r.get("notes", ""), "account": acct.get(r.get("account"), "")} for r in rows_by_prop.get(p["id"], [])],
            "documents": [{"doc_type": "Photos" if d.get("cat") == "Photos" else d.get("cat") or "Other", "name": d.get("name", "file"),
                           "is_photo": d.get("cat") == "Photos", "unit": d.get("unit") or None, "payment": d.get("row") or None,
                           "content_type": d.get("type", ""), "data": d.get("data")} for d in docs if d.get("prop") == p["id"]],
        })
    combine = S.get("combine") or {}
    profile = {"custom_payment_types": S.get("customTypes", []), "custom_document_types": S.get("docTypes", []),
               "combined_developments": [k for k, v in combine.items() if v]}
    return {"format": "pms-web-export", "profile": profile, "bank_accounts": [a["name"] for a in S.get("accounts", [])], "properties": props}


@transaction.atomic
def import_data(user, data, files=None, replace=False):
    """Create properties for `user` from a web-export dict. `files` maps zip paths -> bytes."""
    files = files or {}
    if replace:
        for d in Document.objects.filter(property__owner=user):
            d.delete()
        Property.objects.filter(owner=user).delete()
    prof = data.get("profile") or {}
    for k in ("custom_payment_types", "custom_document_types", "combined_developments"):
        cur = list(getattr(user, k) or [])
        for v in prof.get(k) or []:
            if v not in cur:
                cur.append(v)
        setattr(user, k, cur)
    user.save()
    accounts = {}
    for name in data.get("bank_accounts") or []:
        accounts[name], _ = BankAccount.objects.get_or_create(owner=user, name=name[:80])
    n_props = n_pay = n_docs = 0
    for pd in data.get("properties") or []:
        kw = {}
        for f in PROP_FIELDS:
            if f not in pd:
                continue
            v = pd[f]
            field = Property._meta.get_field(f)
            it = field.get_internal_type()
            if it == "DecimalField":
                v = _d(v)
            elif it == "DateField":
                v = _date(v)
            elif it == "DateTimeField":
                v = None
            elif it in ("PositiveSmallIntegerField",):
                v = int(v) if v not in (None, "") else (None if field.null else 1)
            elif it == "BooleanField":
                v = bool(v)
            elif v is None and not field.null:
                v = ""
            kw[f] = v
        kw["is_listed"] = False  # listings must be re-published deliberately
        prop = Property.objects.create(owner=user, **kw)
        n_props += 1
        unit_map = {}
        for ud in pd.get("units") or [{}]:
            u = Unit.objects.create(property=prop, label=ud.get("label") or "", unit_type=ud.get("unit_type") or "",
                                    building=ud.get("building") or "", floor=ud.get("floor") or "", flat=ud.get("flat") or "",
                                    plot=ud.get("plot") or "", levels=ud.get("levels") or [], land_area=_d(ud.get("land_area")),
                                    bedrooms=ud.get("bedrooms") or None, bathrooms=ud.get("bathrooms") or None, size=_d(ud.get("size")),
                                    garden=bool(ud.get("garden")), market_value=_d(ud.get("market_value")),
                                    residential=ud.get("residential", True), primary_residence=bool(ud.get("primary_residence")))
            unit_map[ud.get("id")] = u
        for cd in pd.get("contacts") or []:
            Contact.objects.create(property=prop, **{k: (cd.get(k) or "")[:300] for k in CONTACT_FIELDS})
        pay_map = {}
        for x in pd.get("payments") or []:
            p = Payment.objects.create(property=prop, payment_type=(x.get("payment_type") or "Installment")[:60], label=(x.get("label") or "")[:200],
                                       due_date=_date(x.get("due_date")), amount_due=_d(x.get("amount_due")) or 0,
                                       amount_paid=_d(x.get("amount_paid")), paid_date=_date(x.get("paid_date")), gbp_paid=_d(x.get("gbp_paid")),
                                       method=(x.get("method") or "")[:20], via=(x.get("via") or "")[:150], reference=(x.get("reference") or "")[:150],
                                       notes=x.get("notes") or "", account=accounts.get(x.get("account")) if x.get("account") else None)
            pay_map[x.get("id")] = p
            n_pay += 1
        for dd in pd.get("documents") or []:
            raw = base64.b64decode(dd["data"]) if dd.get("data") else files.get(dd.get("path"))
            if raw is None:
                continue
            Document.objects.create(property=prop, unit=unit_map.get(dd.get("unit")), payment=pay_map.get(dd.get("payment")),
                                    doc_type=(dd.get("doc_type") or "Other")[:80], is_photo=bool(dd.get("is_photo")),
                                    public=False, name=(dd.get("name") or "file")[:255], content_type=(dd.get("content_type") or "")[:120],
                                    size=len(raw), file=ContentFile(raw, name=dd.get("name") or "file"))
            n_docs += 1
    return {"properties": n_props, "payments": n_pay, "documents": n_docs}


def load_any(upload):
    """Accept a web export (.zip or data.json) or an offline-app export (.json)."""
    name = (upload.name or "").lower()
    raw = upload.read()
    files = {}
    if name.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            data = json.loads(z.read("data.json"))
            files = {n: z.read(n) for n in z.namelist() if n.startswith("files/")}
    else:
        data = json.loads(raw)
    if data.get("format") == "pms-offline-export":
        return from_offline(data["S"], data.get("docs") or []), files
    if data.get("format") == "pms-web-export":
        return data, files
    raise ValueError("Unrecognised file")
