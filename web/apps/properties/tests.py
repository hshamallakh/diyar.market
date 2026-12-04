import io
import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.accounts import dataio
from apps.accounts.models import User
from apps.core import tax
from apps.properties.models import Document, Payment, Property, Unit
from apps.properties.utils import grid_to_rows, parse_date_any


def make_user(email="a@example.com", **kw):
    u = User.objects.create_user(email, "Pass-word-12345", **kw)
    from allauth.account.models import EmailAddress
    EmailAddress.objects.create(user=u, email=email, verified=True, primary=True)
    return u


class ModelTests(TestCase):
    def setUp(self):
        self.u = make_user()
        self.p = Property.objects.create(owner=self.u, name="Test", contract_value=1000000)

    def test_status(self):
        t = date.today()
        mk = lambda **k: Payment(property=self.p, amount_due=100, **k)
        self.assertEqual(mk(due_date=t - timedelta(days=1)).status, "overdue")
        self.assertEqual(mk(due_date=t + timedelta(days=10)).status, "soon")
        self.assertEqual(mk(due_date=t + timedelta(days=90)).status, "upcoming")
        self.assertEqual(mk(due_date=t, amount_paid=100).status, "paid")
        self.assertEqual(mk(due_date=None).status, "tbc")

    def test_broker_on_original_price_for_resale(self):
        self.p.purchase_type, self.p.original_price, self.p.over_amount = "Resale", 800000, 200000
        self.p.broker_used, self.p.broker_pct = True, Decimal("2")
        self.assertEqual(self.p.broker_commission, Decimal("16000"))
        self.p.broker_amount = Decimal("15000")
        self.assertEqual(self.p.broker_commission, Decimal("15000"))

    def test_tax(self):
        c = tax.calc(8000000, residential=True, primary=True)
        self.assertAlmostEqual(float(c["net"]), 100800, places=0)
        self.assertAlmostEqual(float(c["annual"]), 60, places=0)


class ParsingTests(TestCase):
    def test_dates(self):
        self.assertEqual(parse_date_any("01/02/2027"), date(2027, 2, 1))
        self.assertEqual(parse_date_any("2027-03-19"), date(2027, 3, 19))
        self.assertEqual(parse_date_any("Mar 2027"), date(2027, 3, 1))
        self.assertEqual(parse_date_any("١٩/٠٣/٢٠٢٧"), date(2027, 3, 19))

    def test_grid(self):
        rows = grid_to_rows([["Date", "Amount", "Desc"], ["01/01/2027", "298,775", "Q1 2027"], ["01/07/2027", "351500", "Maintenance", "yes"]])
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["payment_type"], "Maintenance & Services")
        self.assertEqual(rows[1]["amount_paid"], Decimal("351500"))


class IsolationTests(TestCase):
    """A user must never see another user's data or files."""

    def setUp(self):
        self.a, self.b = make_user("a@example.com", email_2fa=False), make_user("b@example.com", email_2fa=False)
        self.pa = Property.objects.create(owner=self.a, name="A home")
        self.doc = Document.objects.create(property=self.pa, doc_type="Contract", name="c.pdf", size=3,
                                           file=SimpleUploadedFile("c.pdf", b"%PD"))
        self.pay = Payment.objects.create(property=self.pa, amount_due=10)

    def test_other_user_blocked(self):
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(f"/app/p/{self.pa.pk}/overview/").status_code, 404)
        self.assertEqual(self.client.get(f"/app/payment/{self.pay.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"/app/file/{self.doc.pk}/").status_code, 403)
        self.assertEqual(self.client.post(f"/app/payment/{self.pay.pk}/inline/", {"field": "amount_due", "value": "1"}).status_code, 404)

    def test_owner_allowed(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.get(f"/app/p/{self.pa.pk}/overview/").status_code, 200)
        self.assertEqual(self.client.get(f"/app/file/{self.doc.pk}/").status_code, 200)

    def test_private_photo_not_public(self):
        ph = Document.objects.create(property=self.pa, doc_type="Photos", is_photo=True, name="x.jpg", size=1, file=SimpleUploadedFile("x.jpg", b"x"))
        self.assertEqual(self.client.get(f"/listings/photo/{ph.pk}/").status_code, 404)
        self.pa.is_listed = True
        self.pa.save()
        self.assertEqual(self.client.get(f"/listings/photo/{ph.pk}/").status_code, 404)
        ph.public = True
        ph.save()
        self.assertEqual(self.client.get(f"/listings/photo/{ph.pk}/").status_code, 404)   # not approved / seller not verified
        from apps.listings.models import SellerVerification
        SellerVerification.objects.create(user=self.pa.owner, status="verified", legal_name="A", nationality="EG")
        self.pa.listing_status = "approved"
        self.pa.save()
        self.assertEqual(self.client.get(f"/listings/photo/{ph.pk}/").status_code, 200)


class FlowTests(TestCase):
    def setUp(self):
        self.u = make_user(email_2fa=False)
        self.client.force_login(self.u)

    def test_dashboard_and_pages(self):
        p = Property.objects.create(owner=self.u, name="X", contract_value=500000)
        Unit.objects.create(property=p)
        for url in ["/app/", "/app/?chart=all", "/app/schedule/", "/app/tax/?mv=5000000", "/app/report/", "/me/", "/me/data/",
                    "/me/security/", "/listings/", f"/app/p/{p.pk}/plan/", f"/app/p/{p.pk}/units/", f"/app/p/{p.pk}/documents/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_generate_and_import_plan(self):
        p = Property.objects.create(owner=self.u, name="X")
        r = self.client.post(f"/app/p/{p.pk}/plan/", {"action": "generate", "g-payment_type": "Installment", "g-frequency": "3",
                                                      "g-first_due": "2027-01-01", "g-count": "4", "g-amount": "1000"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(p.payments.count(), 4)
        self.client.post(f"/app/p/{p.pk}/plan/", {"action": "import", "i-mode": "all", "i-pasted": "01/01/2028\t5,000\tQ1 2028\n01/04/2028\t5,000\tQ2 2028"})
        self.assertEqual(p.payments.count(), 2)

    def test_export_import_roundtrip(self):
        p = Property.objects.create(owner=self.u, name="Round")
        Payment.objects.create(property=p, amount_due=123, due_date=date(2027, 1, 1))
        z = dataio.export_zip(self.u)
        other = make_user("c@example.com")
        data, files = dataio.load_any(SimpleUploadedFile("e.zip", z))
        res = dataio.import_data(other, data, files)
        self.assertEqual(res["properties"], 1)
        self.assertEqual(Payment.objects.filter(property__owner=other).count(), 1)


class OfflineImportTests(TestCase):
    def test_offline_export(self):
        S = {"props": [{"id": "cape-g72", "name": "G72 (Studio)", "development": "Cape Bay", "contract": 1053125, "units": [{"id": "u1", "flat": "G72", "type": "Studio", "garden": True}],
                        "contacts": [{"name": "M", "phones": "+20"}], "purchase": {"type": "Resale", "origPrice": 1, "broker": {"used": True, "pct": 2}}}],
             "rows": [{"id": "r1", "prop": "cape-g72", "type": "Installment", "label": "Feb 2027", "due": "2027-02-01", "egpDue": 43375}],
             "accounts": [{"id": "a1", "name": "HSBC"}], "combine": {"Cape Bay": True}}
        u = make_user()
        data = dataio.from_offline(S, [{"prop": "cape-g72", "cat": "Contract", "name": "c.pdf", "unit": "u1", "data": "JVBE"}])
        res = dataio.import_data(u, data)
        self.assertEqual(res, {"properties": 1, "payments": 1, "documents": 1})
        self.assertIn("Cape Bay", User.objects.get(pk=u.pk).combined_developments)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ReminderTests(TestCase):
    def test_digest_once(self):
        u = make_user()
        p = Property.objects.create(owner=u, name="X")
        Payment.objects.create(property=p, amount_due=100, due_date=date.today() + timedelta(days=5), label="soon")
        Payment.objects.create(property=p, amount_due=100, due_date=date.today() - timedelta(days=5), label="late")
        call_command("send_reminders")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("overdue", mail.outbox[0].subject.lower())
        call_command("send_reminders")
        self.assertEqual(len(mail.outbox), 1)  # not repeated the same day


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class TwoFactorTests(TestCase):
    def test_email_code_required_after_password(self):
        make_user("z@example.com")
        r = self.client.post("/accounts/login/", {"login": "z@example.com", "password": "Pass-word-12345"})
        self.assertEqual(r.status_code, 302)
        self.assertIn("/accounts/login/code/confirm/", r["Location"])
        self.assertEqual(self.client.get("/app/").status_code, 302)  # still not signed in
        self.assertTrue(any("code" in m.body.lower() for m in mail.outbox))
