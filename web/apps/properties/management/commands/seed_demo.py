"""Create (or recreate) the demo account with four different kinds of property.

    python manage.py seed_demo                       # test@wf1.com / $$$Test$$$
    python manage.py seed_demo --email x@y --password '…'
"""
from datetime import date
from decimal import Decimal as D

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.core import rates
from apps.properties.models import BankAccount, Contact, Document, Payment, Property, Reminder, Unit
from apps.properties.utils import add_months

from . import demo_media as media

TODAY = date.today()


def plan(prop, kind, start, n, step, amount, paid_until=None, label=None, paid_with=None, eur=True):
    rows = []
    for i in range(n):
        d = add_months(start, i * step)
        p = Payment(property=prop, payment_type=kind, due_date=d, amount_due=D(amount),
                    label=label.format(i=i + 1, d=d) if label else f"{kind} {i + 1}")
        if paid_until and d <= paid_until:
            p.amount_paid, p.paid_date = p.amount_due, d
            p.method, p.account = "Bank transfer", paid_with
            if eur:
                r, _a = rates.rate_on(d, "EUR")
                if r:
                    p.gbp_paid, p.paid_currency = (p.amount_due / r).quantize(D("1")), "EUR"
        rows.append(p)
    Payment.objects.bulk_create(rows)


def doc(prop, kind, name, content, ctype, unit=None, photo=False, public=False):
    Document.objects.create(property=prop, unit=unit, doc_type=kind, is_photo=photo, public=public, name=name,
                            content_type=ctype, size=len(content), file=ContentFile(content, name=name))


class Command(BaseCommand):
    help = "Create the demo account (test@wf1.com) with five properties (three listed for sale), payment plans, contacts, photos and documents."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="test@wf1.com")
        parser.add_argument("--password", default="$$$Test$$$")

    @transaction.atomic
    def handle(self, *args, email, password, **opts):
        old = User.objects.filter(email=email).first()
        if old:
            for d in Document.objects.filter(property__owner=old):
                d.delete()
            from apps.deals.models import Message, Thread          # demo conversations go with the demo account
            from django.db.models import Q
            th = Thread.objects.filter(Q(buyer=old) | Q(property__owner=old))
            Message.objects.filter(thread__in=th).delete()
            th.delete()
            old.delete()
        u = User.objects.create_user(email=email, password=password, full_name="Test User", phone="+44 7700 900123",
                                     country="United Kingdom", city="London", home_currency="EUR", currency="EGP",
                                     show_fx=True, email_2fa=False, reminder_days=14)
        from allauth.account.models import EmailAddress
        EmailAddress.objects.create(user=u, email=email, verified=True, primary=True)
        bank = BankAccount.objects.create(owner=u, name="Demo Bank Current ••0001")
        BankAccount.objects.create(owner=u, name="Demo Savings ••0002")

        # 1 ── apartment, under construction, quarterly plan, some overdue
        a = Property.objects.create(owner=u, position=10, color=1, name="Apartment B12-305", development="Nile Breeze Residence",
                                    developer="Delta Homes (demo)", developer_website="example.com", contract_value=D(6500000),
                                    finishing="Semi-finished", construction="Under construction", delivery_date=date(2027, 9, 30),
                                    delivery_note="Q3 2027", club="Optional", parking=1, amenities="Gym, kids area, security",
                                    address="New Cairo, Cairo", maps="30.0250, 31.4700", latitude=D("30.025"), longitude=D("31.47"),
                                    owner_name="Test User", owner_status="Preliminary contract", purchase_type="Direct from developer")
        Unit.objects.create(property=a, label="B12-305", unit_type="2 bedrooms", building="B12", floor="3", flat="305",
                            bedrooms=2, bathrooms=2, size=D(145), market_value=D(5800000))
        Payment.objects.create(property=a, payment_type="Deposit", label="Down payment 10%", due_date=date(2023, 5, 15),
                               amount_due=D(650000), amount_paid=D(650000), paid_date=date(2023, 5, 15), method="Bank transfer", account=bank)
        plan(a, "Installment", date(2023, 8, 15), 32, 3, 172000, paid_until=add_months(TODAY, -4), label="Installment {i}",
             paid_with=bank)
        Payment.objects.create(property=a, payment_type="Maintenance & Services", label="Maintenance deposit 8%",
                               due_date=date(2027, 9, 30), amount_due=D(520000))
        Contact.objects.create(property=a, name="Mona Adel", job="Account manager", company="Delta Homes (demo)",
                               phones="+20 100 000 0101", email="mona@example.com", is_main=True, notes="Sundays to Thursdays, 10:00–17:00")
        Contact.objects.create(property=a, name="Karim Fathy", job="Site engineer", company="Delta Homes (demo)", phones="+20 100 000 0102")

        # 2 ── villa, completed, resale with broker, yearly payments, tax due
        v = Property.objects.create(owner=u, position=20, color=3, name="Villa 27", development="Palm Shade Villas",
                                    developer="Green Valley Developments (demo)", contract_value=D(18000000), finishing="Fully finished",
                                    construction="Completed", delivery_date=date(2024, 6, 1), club="Included", club_notes="Family membership",
                                    parking=2, amenities="Private pool, garden, roof terrace", address="Sheikh Zayed, Giza",
                                    maps="30.0450, 30.9760", latitude=D("30.045"), longitude=D("30.976"), owner_name="Test User",
                                    owner_status="Final contract", purchase_type="Resale", original_price=D(14000000), over_amount=D(2500000),
                                    buyer_name="Samir Nabil", buyer_phones="+20 100 000 0201", broker_used=True, broker_name="Hany Lotfy",
                                    broker_company="Nile Realty (demo)", broker_phones="+20 100 000 0202", broker_pct=D("2.5"))
        Unit.objects.create(property=v, label="Villa 27", unit_type="Villa", plot="27", levels=["Ground", "First", "Roof"],
                            land_area=D(420), bedrooms=4, bathrooms=4, size=D(310), garden=True, market_value=D(16000000))
        Payment.objects.create(property=v, payment_type="Deposit", label="Over amount to seller", due_date=date(2024, 2, 1),
                               amount_due=D(2500000), amount_paid=D(2500000), paid_date=date(2024, 2, 1), method="Bank transfer", account=bank)
        plan(v, "Yearly payment", date(2024, 3, 1), 6, 12, 1750000, paid_until=TODAY, label="Yearly payment {d:%Y}", paid_with=bank)
        plan(v, "Maintenance & Services", date(2025, 1, 15), 3, 12, 45000, paid_until=add_months(TODAY, -2),
             label="Service charge {d:%Y}", paid_with=bank, eur=False)
        Payment.objects.create(property=v, payment_type="Fees / Commission", label="Broker commission 2.5%", due_date=date(2024, 2, 1),
                               amount_due=D(350000), amount_paid=D(350000), paid_date=date(2024, 2, 1), method="Cash")
        Contact.objects.create(property=v, name="Hany Lotfy", job="Broker", company="Nile Realty (demo)", phones="+20 100 000 0202",
                               email="hany@example.com", is_main=True)
        Contact.objects.create(property=v, name="Compound management office", job="Facility management", phones="+20 2 0000 0203",
                               email="office@example.com")
        Reminder.objects.create(property=v, title="Home insurance renewal", due_date=add_months(TODAY, 1), repeat="yearly",
                                amount=D(18000), days_before=21)

        # 3 ── chalet, north coast, monthly plan, club
        c = Property.objects.create(owner=u, position=30, color=2, name="Chalet G-14", development="Blue Bay Coast",
                                    developer="Sea Line (demo)", contract_value=D(5200000), finishing="Fully finished",
                                    construction="Under construction", delivery_date=date(2027, 7, 1), delivery_note="Summer 2027",
                                    club="Included", parking=1, amenities="Beach access, lagoon, pools", address="North Coast (Sahel), Matrouh",
                                    maps="30.9500, 28.8500", latitude=D("30.95"), longitude=D("28.85"), owner_name="Test User",
                                    owner_status="Reservation", purchase_type="Direct from developer")
        Unit.objects.create(property=c, label="G-14", unit_type="Chalet", building="G", floor="Ground", flat="14", bedrooms=2,
                            bathrooms=1, size=D(95), garden=True, market_value=D(4700000), residential=True)
        Payment.objects.create(property=c, payment_type="Down payment", label="Down payment 5%", due_date=date(2024, 4, 1),
                               amount_due=D(260000), amount_paid=D(260000), paid_date=date(2024, 4, 1), method="Bank transfer", account=bank)
        plan(c, "Installment", date(2024, 5, 1), 72, 1, 68000, paid_until=add_months(TODAY, -2), label="Month {i}", paid_with=bank)
        Payment.objects.create(property=c, payment_type="Club / Parking", label="Club membership", due_date=add_months(TODAY, 1),
                               amount_due=D(90000))
        Payment.objects.create(property=c, payment_type="Maintenance & Services", label="Maintenance & Services",
                               due_date=date(2027, 7, 1), amount_due=D(416000))
        Contact.objects.create(property=c, name="Yasmine Hassan", job="Sales executive", company="Sea Line (demo)",
                               phones="+20 100 000 0301", whatsapp="+20 100 000 0399", email="yasmine@example.com", is_main=True)
        Reminder.objects.create(property=c, title="Summer booking for family", due_date=date(TODAY.year + 1, 5, 1), repeat="yearly",
                                days_before=30)

        # 4 ── studio, completed, fully paid, furnished (rental)
        s = Property.objects.create(owner=u, position=40, color=7, name="Studio 1104", development="Capital Downtown Tower",
                                    developer="Capital Towers (demo)", contract_value=D(2400000), finishing="Fully furnished",
                                    construction="Completed", delivery_date=date(2025, 3, 1), parking=0,
                                    amenities="Concierge, rooftop lounge", address="New Administrative Capital",
                                    maps="30.0150, 31.7350", latitude=D("30.015"), longitude=D("31.735"), owner_name="Test User",
                                    owner_status="Registered (Shahr Aqari)", purchase_type="Direct from developer",
                                    notes="Rented out (demo): E£ 15,000 / month.")
        Unit.objects.create(property=s, label="1104", unit_type="Studio", building="Tower A", floor="11", flat="1104", bedrooms=0,
                            bathrooms=1, size=D(48), market_value=D(2600000), residential=False)
        plan(s, "Installment", date(2022, 1, 10), 8, 6, 300000, paid_until=TODAY, label="Installment {i}", paid_with=bank)
        plan(s, "Maintenance & Services", date(2025, 3, 1), 2, 12, 24000, paid_until=TODAY, label="Service charge {d:%Y}",
             paid_with=bank, eur=False)
        Contact.objects.create(property=s, name="Omar Said", job="Tenant", phones="01000000401", is_main=True,
                               notes="Lease until Feb next year (demo)")
        Contact.objects.create(property=s, name="Tower reception", job="Building management", phones="+20 2 0000 0402")

        # 5 ── townhouse bought in 2021 for E£7,000,000, quarterly installments (Jan, Apr, Jul, Oct) — the listing example
        t = Property.objects.create(owner=u, position=50, color=5, name="Townhouse T-9", development="Zayed Heights",
                                    developer="Orchard Homes (demo)", contract_value=D(7000000), finishing="Semi-finished",
                                    construction="Completed", delivery_date=date(2025, 10, 1), club="Optional", parking=2,
                                    amenities="Garden, roof terrace, 24/7 security", address="Sheikh Zayed, Giza",
                                    maps="30.0610, 30.9900", latitude=D("30.061"), longitude=D("30.99"), owner_name="Test User",
                                    owner_status="Final contract", purchase_type="Direct from developer")
        Unit.objects.create(property=t, label="T-9", unit_type="Townhouse", plot="T-9", levels=["Ground", "First", "Roof"],
                            land_area=D(240), bedrooms=3, bathrooms=3, size=D(210), garden=True, market_value=D(9500000))
        Payment.objects.create(property=t, payment_type="Down payment", label="Down payment 10%", due_date=date(2021, 1, 10),
                               amount_due=D(700000), amount_paid=D(700000), paid_date=date(2021, 1, 10), method="Bank transfer", account=bank)
        plan(t, "Installment", date(2021, 4, 10), 32, 3, 196875, paid_until=TODAY, label="Installment {i}", paid_with=bank, eur=False)
        Contact.objects.create(property=t, name="Sherif Kamal", job="Customer care", company="Orchard Homes (demo)",
                               phones="+20 100 000 0501", email="care@example.com", is_main=True)

        # documents & photos
        scenes = {a: ("apartment", "sky"), v: ("villa", "sky"), c: ("chalet", "sea"), s: ("tower", "sky"), t: ("villa", "sky")}
        for i, (prop, (kind, scene)) in enumerate(scenes.items()):
            unit = prop.units.first()
            doc(prop, "Contract", f"{prop.name} - contract.pdf", media.pdf(f"Sale contract - {prop.display_name}", [
                f"Buyer: {u.full_name}", f"Developer / seller: {prop.developer}", f"Unit: {unit.location_line() or unit.label}",
                f"Contract value: EGP {prop.contract_value:,.0f}", f"Delivery: {prop.delivery_note or prop.delivery_date}",
                "", "1. The buyer pays according to the attached payment plan.", "2. Maintenance deposit is due at handover.",
                "3. Late payments may incur fees as stated by the developer."]), "application/pdf", unit=unit)
            doc(prop, "Other", f"{prop.name} - payment plan.pdf", media.pdf(f"Payment plan - {prop.name}", [
                f"{x.due_date:%d %b %Y}   {x.label:<28}   EGP {x.amount_due:,.0f}" for x in prop.payments.all()[:40]]),
                "application/pdf")
            doc(prop, "Floor plan", f"{prop.name} - floor plan.png", media.plan_image(prop.name), "image/png", unit=unit)
            doc(prop, "Master plan", f"{prop.development} - master plan.png", media.plan_image(prop.development + " master plan"), "image/png")
            doc(prop, "Photos", "outside.jpg", media.photo(kind, scene, f"{prop.name} · outside", i), "image/jpeg", photo=True, public=True)
            doc(prop, "Photos", "living-room.jpg", media.photo(kind, "interior", f"{prop.name} · living room", i + 10), "image/jpeg", photo=True)
            doc(prop, "Photos", "view.jpg", media.photo(kind, "sea" if scene == "sea" else "sky", f"{prop.name} · view", i + 20),
                "image/jpeg", photo=True)
        # a receipt on a paid payment
        first = a.payments.filter(amount_paid__isnull=False).order_by("due_date").first()
        if first:
            Document.objects.create(property=a, payment=first, doc_type="Payment receipts", name="receipt.pdf",
                                    content_type="application/pdf",
                                    file=ContentFile(media.pdf("Payment receipt", [f"Received EGP {first.amount_due:,.0f}",
                                                                                   f"Date: {first.due_date}"]), name="receipt.pdf"))
        # verified seller + three approved listings (one with "Over", one discounted)
        from django.utils import timezone

        from apps.listings.models import SellerVerification
        from apps.listings.valuation import valuate
        SellerVerification.objects.create(user=u, status="verified", legal_name="Test User", nationality="Egyptian",
                                          id_type="passport", reviewed=timezone.now(),
                                          id_file=ContentFile(media.photo("tower", "interior", "DEMO ID", 99), name="id.jpg"))
        listings = [
            (t, "Townhouse with garden in Zayed Heights (demo)", "USD", D(500000), True, "", None,
             "Finished 3-bedroom townhouse on 240 m² of land, garden and roof terrace. Bought from the developer in 2021."),
            (c, "Ground-floor chalet with garden, Blue Bay Coast (demo)", "GBP", None, False, "percent", D(7),
             "Two-bedroom chalet steps from the lagoon. Delivery summer 2027. Owner relocating — 7% off for a quick sale."),
            (s, "Furnished studio, Capital Downtown Tower (demo)", "USD", D(150000), True, "amount", D(100000),
             "Fully furnished studio on the 11th floor, currently rented. Registered title."),
        ]
        for prop, title, base, over, allowed, dtype, dval, desc in listings:
            prop.listing_title, prop.listing_base, prop.listing_over, prop.over_allowed = title, base, over, allowed
            prop.discount_type, prop.discount_value, prop.listing_description = dtype, dval, desc
            prop.listing_status, prop.is_listed, prop.listed_at, prop.listing_requested_at = "approved", True, timezone.now(), timezone.now()
            prop.asking_price, prop.asking_currency = valuate(prop)["price"], "EGP"
            prop.save()
            prop.documents.filter(is_photo=True).update(public=True)
        # demo solicitors (clearly marked as demo) with a completed request and a review
        from apps.legal.models import LegalRequest, Review, Solicitor
        Solicitor.objects.filter(is_demo=True).delete()
        sols = [
            Solicitor.objects.create(name="Demo Law Office — Cairo", firm="Example Legal (demo)", region="east_cairo", city="New Cairo",
                                     phone="+20 2 0000 0001", email="cairo-solicitor@example.com", languages="Arabic, English",
                                     services=["review", "authenticate", "buyer", "poa"], fees="From E£ 5,000 per contract (demo)",
                                     about="Demo entry to show how solicitors appear. Not a real firm.", approved=True, is_demo=True),
            Solicitor.objects.create(name="Demo Coastal Legal", firm="Example Legal (demo)", region="north_coast", city="New Alamein",
                                     phone="+20 46 000 0002", email="coast-solicitor@example.com", languages="Arabic, English, French",
                                     services=["review", "buyer", "seller"], fees="Fixed fee for resale checks (demo)",
                                     about="Demo entry for North Coast resale checks. Not a real firm.", approved=True, is_demo=True),
            Solicitor.objects.create(name="Demo Red Sea Advocates", firm="Example Legal (demo)", region="red_sea", city="Hurghada",
                                     phone="+20 65 000 0003", email="redsea-solicitor@example.com", languages="Arabic, English, German",
                                     services=["review", "authenticate", "poa"], about="Demo entry. Not a real firm.", approved=True, is_demo=True),
        ]
        r = LegalRequest.objects.create(user=u, solicitor=sols[0], service="review", property=a, message="Please review my contract (demo).",
                                        status="done", solicitor_note="Contract reviewed — two clauses to renegotiate (demo).", quote="E£ 5,000")
        Review.objects.create(solicitor=sols[0], user=u, request=r, rating=5, title="Clear and quick (demo review)",
                              text="Demo review to show how verified reviews look.", verified=True, is_demo=True)
        LegalRequest.objects.create(user=u, solicitor=sols[1], service="buyer", listing=c, message="Checking a chalet before buying (demo).",
                                    status="progress", quote="E£ 8,000")
        for prop in (a, v, c, s, t):
            from apps.core.places import nearest
            city, region = nearest(prop.latitude, prop.longitude)
            Property.objects.filter(pk=prop.pk).update(city=city or "", region=region or "")
        # v3.16 details: lifts, view, contract date, what the compound offers, photo descriptions
        from datetime import date as _d
        extras = [(2, 9, "City", ["Lift", "Garage", "24-hour security", "Close to services"]),
                  (0, 3, "Garden", ["Gated compound", "24-hour security", "Clubhouse", "Swimming pool", "Kids area"]),
                  (1, 4, "Lagoon", ["Lift", "Beach access", "Swimming pool", "Clubhouse", "Shops & restaurants"]),
                  (6, 28, "Open view", ["Lift", "Garage", "24-hour security", "Gym", "Central air conditioning"]),
                  (0, 3, "Park", ["Gated compound", "Garage", "Mosque", "School nearby", "24-hour security"])]
        caps = ["Building front", "Living room", "View from the window", "Master bedroom", "Kitchen"]
        for n, prop in enumerate(Property.objects.filter(owner=u).order_by("pk")):
            lifts, floors, view, fac = extras[n % len(extras)]
            first_pay = prop.payments.order_by("due_date").first()
            Property.objects.filter(pk=prop.pk).update(lifts=lifts, building_floors=floors, view=view, facilities=fac, negotiable=(n % 2 == 1),
                                                       contract_date=first_pay.due_date if first_pay and first_pay.due_date else _d(2023, 1, 1))
            for i, d in enumerate(prop.documents.filter(is_photo=True).order_by("created")):
                d.caption, d.is_cover = caps[i % len(caps)], i == 0
                d.save(update_fields=["caption", "is_cover"])
        self.stdout.write(self.style.SUCCESS(f"Demo account ready: {email} with 5 properties (3 listed for sale), "
                                             f"{Payment.objects.filter(property__owner=u).count()} payments, "
                                             f"{Document.objects.filter(property__owner=u).count()} files."))
