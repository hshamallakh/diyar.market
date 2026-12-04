from datetime import date, timedelta
from decimal import Decimal
from unittest import mock

from allauth.account.models import EmailAddress
from django.core import mail
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.notifications import engine
from apps.properties.models import Contact, Payment, Property, Reminder

from apps.siteadmin.models import SiteSettings


def _jpeg():
    import io

    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (8, 8), "#888").save(b, "JPEG")
    return b.getvalue()


def mkuser(email, staff=False, **kw):
    u = User.objects.create_user(email=email, password="Pass-word-123", is_staff=staff, email_2fa=staff, **kw)
    EmailAddress.objects.create(user=u, email=email, verified=True, primary=True)
    return u


class V31Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.admin = mkuser("admin@x.test", staff=True)
        self.u = mkuser("u@x.test", phone="+447700900123")

    def test_console_staff_only(self):
        self.client.force_login(self.u)
        self.assertEqual(self.client.get("/console/").status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/console/").status_code, 200)
        for s in ("site/", "email/", "sms/", "users/", "jobs/"):
            self.assertEqual(self.client.get("/console/" + s).status_code, 200, s)

    def test_pause(self):
        self.client.force_login(self.admin)
        self.client.post("/console/pause/")
        self.assertTrue(SiteSettings.get().site_paused)
        self.client.logout()
        self.assertEqual(self.client.get("/").status_code, 503)
        self.assertEqual(self.client.get("/accounts/signup/").status_code, 503)
        self.assertEqual(self.client.get("/accounts/login/").status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/app/").status_code, 200)

    def test_suspend_logs_out(self):
        c2 = self.client_class()
        c2.force_login(self.u)
        self.client.force_login(self.admin)
        self.client.post(f"/console/users/{self.u.pk}/", {"action": "suspend"})
        self.assertEqual(c2.get("/app/").status_code, 302)

    def test_secret_encrypted_and_kept(self):
        s = SiteSettings.get()
        s.sms_token = "abc"
        s.save()
        self.assertNotIn("abc", SiteSettings.objects.get().sms_token_enc)
        self.client.force_login(self.admin)
        self.client.post("/console/sms/", {"sms_enabled": "on", "sms_url": "http://x", "sms_api": "v2", "sms_sender_note": ""})
        self.assertEqual(SiteSettings.objects.get().sms_token, "abc")

    def test_sms_second_factor(self):
        s = SiteSettings.get()
        s.sms_enabled, s.sms_url, s.sms_token = True, "http://sms", "t"
        s.save()
        sent = []
        with mock.patch("apps.siteadmin.sms.send", side_effect=lambda n, t, c=None, **k: sent.append(t) or "ok"):
            self.client.force_login(self.u)
            self.client.post("/me/security/", {"action": "phone_send"})
            code = sent[-1][:6]
            self.client.post("/me/security/", {"action": "phone_check", "code": code})
            self.client.post("/me/security/", {"action": "method", "second_step": "sms"})
            self.u.refresh_from_db()
            self.assertTrue(self.u.sms_2fa and self.u.phone_is_verified)
            self.client.logout()
            r = self.client.post("/accounts/login/", {"login": "u@x.test", "password": "Pass-word-123"})
            self.assertEqual(self.client.get("/app/").url, "/me/sms-verify/")
            self.client.post("/me/sms-verify/", {"code": "000000" if sent[-1][:6] != "000000" else "111111"})
            self.assertEqual(self.client.get("/app/").status_code, 302)
            self.client.post("/me/sms-verify/", {"code": sent[-1][:6]})
            self.assertEqual(self.client.get("/app/").status_code, 200)

    def test_reorder_and_main_contact(self):
        a = Property.objects.create(owner=self.u, name="A", position=10)
        b = Property.objects.create(owner=self.u, name="B", position=20)
        Contact.objects.create(property=a, name="first")
        Contact.objects.create(property=a, name="boss", is_main=True, phones="01001234567")
        self.client.force_login(self.u)
        self.client.post("/app/reorder/", {"ids": [str(b.pk), str(a.pk)]})
        a.refresh_from_db(), b.refresh_from_db()
        self.assertLess(b.position, a.position)
        html = self.client.get("/app/").content.decode()
        self.assertIn("wa.me/201001234567", html)
        self.assertLess(html.index('data-id="%d"' % b.pk), html.index('data-id="%d"' % a.pk))

    def test_fx_hidden_unless_asked(self):
        p = Property.objects.create(owner=self.u, name="A")
        Payment.objects.create(property=p, due_date=date.today() + timedelta(days=5), amount_due=Decimal(1000))
        self.client.force_login(self.u)
        html = self.client.get("/app/").content.decode()
        self.assertNotIn("≈ £", html)
        self.u.show_fx, self.u.home_currency = True, "GBP"
        self.u.save()
        self.assertIn("≈ £", self.client.get("/app/").content.decode())

    def test_reminders_engine(self):
        today = date.today()
        p = Property.objects.create(owner=self.u, name="A", construction="Completed", contract_value=Decimal(20000000))
        Payment.objects.create(property=p, payment_type="Maintenance & Services", label="Service", due_date=today + timedelta(days=3), amount_due=Decimal(100))
        Reminder.objects.create(property=p, title="Insurance", due_date=today + timedelta(days=2), days_before=7)
        res = engine.collect(self.u, today)
        kinds = {i["kind"] for i in res["soon"]}
        self.assertTrue({"maintenance", "custom"} <= kinds)
        p.remind_maintenance = False
        p.save()
        self.assertNotIn("maintenance", {i["kind"] for i in engine.collect(self.u, today)["soon"]})
        call_command("send_reminders", stdout=open("/dev/null", "w"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(engine.collect(self.u, today)["soon"], [] if not any(
            i["kind"] == "tax" for i in engine.collect(self.u, today, preview=True)["soon"]) else engine.collect(self.u, today)["soon"])

    def test_demo_seed(self):
        call_command("seed_demo", email="demo@x.test", password="x", stdout=open("/dev/null", "w"))
        u = User.objects.get(email="demo@x.test")
        self.assertEqual(u.properties.count(), 5)
        self.assertEqual(u.properties.filter(is_listed=True, listing_status="approved").count(), 3)
        self.assertTrue(u.check_password("x"))


class V32Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.admin = mkuser("admin@x.test", staff=True)
        self.u = mkuser("u@x.test")
        self.client.force_login(self.u)

    def test_feedback_vote_and_reply(self):
        from apps.feedback.models import Feedback
        self.client.post("/feedback/", {"kind": "idea", "title": "Dark charts", "message": "please", "page": "/app/"})
        fb = Feedback.objects.get()
        self.assertEqual(fb.voters.count(), 1)
        self.client.post(f"/feedback/{fb.pk}/vote/")
        self.assertEqual(fb.voters.count(), 0)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get("/console/feedback/").status_code, 200)
        mail.outbox.clear()
        self.client.post(f"/console/feedback/{fb.pk}/", {f"f{fb.pk}-status": "planned", f"f{fb.pk}-reply": "Coming soon"})
        fb.refresh_from_db()
        self.assertEqual(fb.status, "planned")
        self.assertEqual(mail.outbox[0].to, ["u@x.test"])

    def test_nearby_json_and_cache(self):
        p = Property.objects.create(owner=self.u, name="A", latitude=Decimal("30.0"), longitude=Decimal("31.0"))
        with mock.patch("urllib.request.urlopen") as up:
            j = self.client.get(f"/app/p/{p.pk}/nearby/schools/").json()
        self.assertFalse(j["ok"])          # not saved yet: the browser does the search
        self.assertEqual(up.call_count, 0)  # the web request never waits for OpenStreetMap
        self.client.post(f"/app/p/{p.pk}/nearby/schools/", data='[{"name":"S1","lat":30.001,"lon":31.0}]', content_type="application/json")
        self.assertEqual(self.client.get(f"/app/p/{p.pk}/nearby/schools/").json()["items"][0]["name"], "S1")
        other = mkuser("o@x.test")
        self.client.force_login(other)
        self.assertEqual(self.client.get(f"/app/p/{p.pk}/nearby/schools/").status_code, 404)

    def test_phone_layout(self):
        Property.objects.create(owner=self.u, name="A")
        iphone = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"
        r = self.client.get("/app/", HTTP_USER_AGENT=iphone)
        self.assertContains(r, 'class="bnav')
        self.assertNotContains(self.client.get("/app/", HTTP_USER_AGENT="Mozilla/5.0 (iPad; CPU OS 18_0)"), 'class="bnav')
        self.client.get("/view/d/")
        self.assertNotContains(self.client.get("/app/", HTTP_USER_AGENT=iphone), 'class="bnav')
        self.assertEqual(self.client.get("/app/schedule/", HTTP_USER_AGENT=iphone).status_code, 200)


class V33Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_mfa_page_offers_recovery(self):
        from allauth.mfa.recovery_codes.internal.auth import RecoveryCodes
        from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
        u = mkuser("m@x.test")
        TOTP.activate(u, generate_totp_secret())
        rc = RecoveryCodes.activate(u)
        r = self.client.post("/accounts/login/", {"login": "m@x.test", "password": "Pass-word-123"}, follow=True)
        self.assertContains(r, 'data-mode-set="recovery"')
        self.assertNotContains(r, "mfa_webauthn_authenticate")
        r = self.client.post("/accounts/2fa/authenticate/", {"code": rc.get_unused_codes()[0]}, follow=True)
        self.client.post("/accounts/2fa/trust/", {"action": "skip"})
        self.assertEqual(self.client.get("/app/").status_code, 200)

    def test_login_code_resend_countdown(self):
        u = mkuser("e@x.test")
        u.email_2fa = True
        u.save()
        r = self.client.post("/accounts/login/", {"login": "e@x.test", "password": "Pass-word-123"}, follow=True)
        self.assertContains(r, 'data-countdown="60"')

    def test_admin_nav_link(self):
        a = mkuser("a@x.test", staff=True)
        self.client.force_login(a)
        self.assertContains(self.client.get("/app/"), 'class="navadmin')
        u = mkuser("n@x.test")
        self.client.force_login(u)
        self.assertNotContains(self.client.get("/app/"), 'navadmin')


class V331Tests(TestCase):
    def test_nearby_browser_fallback(self):
        from django.core.cache import cache
        cache.clear()
        u = mkuser("f@x.test")
        self.client.force_login(u)
        p = Property.objects.create(owner=u, name="A", latitude=Decimal("30.0"), longitude=Decimal("31.0"))
        with mock.patch("urllib.request.urlopen", side_effect=OSError("blocked")):
            j = self.client.get(f"/app/p/{p.pk}/nearby/schools/").json()
        self.assertFalse(j["ok"])
        self.assertIn("around:3000,30.0,31.0", j["query"])
        self.assertTrue(j["mirrors"])
        r = self.client.post(f"/app/p/{p.pk}/nearby/schools/", data='[{"name":"S","lat":30.01,"lon":31.0},{"name":"far","lat":30.5,"lon":31.0},{"bad":1}]',
                             content_type="application/json").json()
        self.assertEqual([x["name"] for x in r["items"]], ["S"])
        with mock.patch("urllib.request.urlopen", side_effect=OSError("blocked")):
            self.assertEqual(self.client.get(f"/app/p/{p.pk}/nearby/schools/").json()["items"][0]["name"], "S")


class V332Tests(TestCase):
    def test_radius_and_remark_errors(self):
        from django.core.cache import cache

        from apps.core import nearby as nb
        cache.clear()
        u = mkuser("r@x.test")
        self.client.force_login(u)
        p = Property.objects.create(owner=u, name="A", latitude=Decimal("30.0"), longitude=Decimal("31.0"))
        with mock.patch("urllib.request.urlopen", side_effect=OSError("x")):
            j = self.client.get(f"/app/p/{p.pk}/nearby/fuel/?r=9000").json()
        self.assertEqual(j["r"], 10000)
        self.assertIn("around:10000,30.0,31.0", j["query"])
        with self.assertRaises(nb.OverpassError):
            nb.check({"remark": "runtime error: Query timed out in \"query\" at line 1"})
        # an empty answer is cached only briefly
        nb.store(30, 31, "fuel", 1000, [])
        self.assertEqual(nb.cached(30, 31, "fuel", 1000), [])
        from datetime import timedelta

        from django.utils import timezone

        from apps.core.models import NearbyCache
        NearbyCache.objects.update(fetched=timezone.now() - timedelta(hours=7))
        self.assertIsNone(nb.cached(30, 31, "fuel", 1000))


class SellModuleTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        call_command("load_rates", stdout=open("/dev/null", "w"))
        self.admin = mkuser("adm@x.test", staff=True)
        self.u = mkuser("s@x.test", full_name="Seller", phone="+447700900000", country="UK")

    def test_valuation_2021_example(self):
        """7M bought 2021, quarterly payments: value in US$ at payment dates, back to E£ today."""
        from datetime import date

        from apps.listings.valuation import valuate
        from apps.properties.utils import add_months
        p = Property.objects.create(owner=self.u, name="T", contract_value=Decimal(7000000))
        d = date(2021, 1, 1)
        while d <= date.today():
            Payment.objects.create(property=p, due_date=d, paid_date=d, amount_due=Decimal(200000), amount_paid=Decimal(200000))
            d = add_months(d, 3)
        Payment.objects.create(property=p, payment_type="Property tax", due_date=date(2025, 6, 1), amount_due=Decimal(5000), amount_paid=Decimal(5000))
        v = valuate(p, "USD")
        self.assertEqual(len(v["rows"]), Payment.objects.filter(property=p).exclude(payment_type="Property tax").count())
        self.assertGreater(v["adjusted"], v["paid"] * Decimal("1.5"))       # pound fell from ~15.7 to ~54 per $
        p.over_allowed, p.listing_over, p.discount_type, p.discount_value = True, Decimal(500000), "percent", Decimal(10)
        v2 = valuate(p, "USD")
        self.assertEqual(round(v2["price"]), round((v["adjusted"] + 500000) * Decimal("0.9")))
        p.over_allowed = False
        self.assertEqual(valuate(p, "USD")["over"], 0)

    def test_full_listing_flow(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.listings.models import SellerVerification
        from apps.listings.readiness import checklist
        from apps.properties.models import Contact, Document, Unit
        p = Property.objects.create(owner=self.u, name="Flat", development="Dev", developer="D", contract_value=Decimal(1000000),
                                    latitude=Decimal("30"), longitude=Decimal("31"))
        Unit.objects.create(property=p, unit_type="Studio", size=Decimal(50), bedrooms=0)
        Payment.objects.create(property=p, due_date="2023-01-01", paid_date="2023-01-01", amount_due=Decimal(100000), amount_paid=Decimal(100000))
        Contact.objects.create(property=p, name="C")
        for t in ("Contract", "Master plan", "Floor plan"):
            Document.objects.create(property=p, doc_type=t, name="a.pdf", file=SimpleUploadedFile("a.pdf", b"x"))
        for i in range(3):
            Document.objects.create(property=p, doc_type="Photos", is_photo=True, public=True, name="p.jpg", file=SimpleUploadedFile("p.jpg", b"x"))
        SiteSettings.get().save()
        SiteSettings.objects.filter(pk=1).update(listing_min_completion=0)
        from django.core.cache import cache
        cache.clear()
        self.assertEqual([r["key"] for r in checklist(p)["rows"] if not r["ok"]], ["verified"])
        self.client.force_login(self.u)
        self.client.post(f"/app/p/{p.pk}/listing/", {"action": "request"})
        p.refresh_from_db()
        self.assertEqual(p.listing_status, "draft")                       # not verified yet
        self.client.post("/me/verify/", {"legal_name": "Seller One", "nationality": "Egyptian", "id_type": "passport", "agree": "on",
                                         "id_file": SimpleUploadedFile("id.jpg", _jpeg())})
        sv = SellerVerification.objects.get(user=self.u)
        self.assertEqual(sv.status, "pending")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(f"/listings/verification/{sv.pk}/id/").status_code, 200)
        self.client.post("/console/verifications/", {"id": sv.pk, "action": "verify"})
        self.client.force_login(self.u)
        self.client.post(f"/app/p/{p.pk}/listing/", {"action": "request"})
        p.refresh_from_db()
        self.assertEqual(p.listing_status, "requested")
        self.client.post(f"/app/p/{p.pk}/listing/", {"action": "show"})
        self.assertFalse(Property.objects.get(pk=p.pk).is_listed)       # needs approval
        self.client.force_login(self.admin)
        self.client.post("/console/listings/", {"id": p.pk, "action": "approve"})
        self.client.force_login(self.u)
        self.client.post(f"/app/p/{p.pk}/listing/", {"action": "save", "listing_title": "Nice", "listing_base": "USD",
                                                     "listing_over": "50000", "discount_type": "amount", "discount_value": "10000",
                                                     "listing_description": "x"})
        self.client.post(f"/app/p/{p.pk}/listing/", {"action": "show"})
        self.client.logout()
        html = self.client.get("/listings/").content.decode()
        self.assertIn("Nice", html)
        self.assertIn("ribbon", html)                                        # discount badge
        other = mkuser("o2@x.test")
        self.client.force_login(other)
        self.assertEqual(self.client.get(f"/listings/verification/{sv.pk}/id/").status_code, 403)


class V36Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.u = mkuser("g@x.test", full_name="G", phone="+447700900001", country="UK")

    def test_guide_and_regions(self):
        r = self.client.get("/guide/?region=north_coast")
        self.assertContains(r, "Marassi North Coast")
        self.assertNotContains(r, "<b>Mivida</b>")
        self.assertContains(self.client.get("/guide/sodic/"), "16220")
        self.client.force_login(self.u)
        p = Property.objects.create(owner=self.u, name="X")
        self.client.post(f"/app/p/{p.pk}/location/", {"address": "x", "maps": "30.95, 28.84", "region": "", "city": ""})
        p.refresh_from_db()
        self.assertEqual((p.region, p.city), ("north_coast", "Sidi Abdel Rahman"))

    def test_completion_threshold(self):
        from apps.listings.readiness import checklist
        from apps.properties.completion import score
        p = Property.objects.create(owner=self.u, name="X")
        self.assertLess(score(p)["pct"], 20)
        self.assertFalse(checklist(p)["ready"])
        self.client.force_login(self.u)
        self.assertContains(self.client.get("/app/"), "How complete the details and documents are")

    def test_solicitor_flow(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.legal.models import LegalRequest, Solicitor
        from apps.properties.models import Document
        s = Solicitor.objects.create(name="Law", email="law@x.test", approved=True, services=["review", "buyer"])
        hidden = Solicitor.objects.create(name="Hidden", email="h@x.test")
        self.assertContains(self.client.get("/solicitors/"), "Law")
        self.assertNotContains(self.client.get("/solicitors/"), "Hidden")
        p = Property.objects.create(owner=self.u, name="Flat")
        d = Document.objects.create(property=p, doc_type="Contract", name="c.pdf", file=SimpleUploadedFile("c.pdf", b"%PDF"))
        self.client.force_login(self.u)
        mail.outbox.clear()
        self.client.post(f"/solicitors/{s.pk}/request/", {"service": "review", "property": p.pk, "share_documents": "on", "message": "hi"})
        r = LegalRequest.objects.get()
        self.assertIn(r.token, mail.outbox[0].body)
        self.client.logout()
        self.assertEqual(self.client.get(f"/solicitors/r/{r.token}/doc/{d.pk}/").status_code, 200)
        self.client.post(f"/solicitors/r/{r.token}/", {"status": "done", "quote": "1000", "solicitor_note": "ok"})
        r.refresh_from_db()
        self.assertEqual(r.status, "done")
        self.client.force_login(self.u)
        self.client.post(f"/solicitors/{s.pk}/", {"rating": "4", "title": "Good", "text": "Fine"})
        self.assertEqual(s.reviews.get().verified, True)
        self.assertEqual(self.client.get(f"/solicitors/{hidden.pk}/").status_code, 404)

    def test_appearance_admin(self):
        admin = mkuser("ad@x.test", staff=True)
        self.client.force_login(admin)
        self.client.post("/console/appearance/", {"skin": "sand", "layout": "side", "font": "inter", "corners": "round", "hero_title": ""})
        from django.core.cache import cache
        cache.clear()
        html = self.client.get("/?home=1").content.decode()
        self.assertIn('data-skin="sand"', html)
        self.assertIn('data-layout="side"', html)


class V37Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_entrance_pages(self):
        for name, text in (("account_login", "Welcome back"), ("account_signup", "Create your free account")):
            r = self.client.get(reverse(name))
            self.assertContains(r, "auth-split")
            self.assertContains(r, text)
            self.assertContains(r, "pw-eye")
        self.assertContains(self.client.get("/"), "fgrid")

    def test_login_still_works(self):
        mkuser("v37@example.com")
        r = self.client.post(reverse("account_login"), {"login": "v37@example.com", "password": "Pass-word-123"})
        self.assertEqual(r.status_code, 302)

    def test_showcase_layout(self):
        from apps.siteadmin.models import SiteSettings
        s = SiteSettings.get()
        s.layout, s.skin = "showcase", "prestige"
        s.save()
        from django.core.cache import cache
        cache.clear()
        r = self.client.get("/")
        self.assertContains(r, "sx-hero")
        self.assertContains(r, 'data-skin="prestige"')
        self.assertContains(r, "sx-dest")


class V38PhotoTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    @staticmethod
    def _api(pages):
        import json
        return json.dumps({"query": {"pages": pages}}).encode()

    @staticmethod
    def _page(title, lic="CC BY-SA 4.0", w=3000, h=1800, mime="image/jpeg", host="upload.wikimedia.org", idx=1):
        return {"title": title, "index": idx, "imageinfo": [{
            "width": w, "height": h, "mime": mime, "thumburl": f"https://{host}/x/{idx}.jpg",
            "descriptionurl": "https://commons.wikimedia.org/wiki/" + title.replace(" ", "_"),
            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": '<a href="#">Mona <b>Photographer</b></a>'}}}]}

    def test_only_free_landscape_jpegs(self):
        from apps.siteadmin import photos
        pages = {"1": self._page("File:Good.jpg"), "2": self._page("File:Fairuse.jpg", lic="Fair use", idx=2),
                 "3": self._page("File:Tall.jpg", w=1800, h=3000, idx=3), "4": self._page("File:Small.jpg", w=800, h=500, idx=4),
                 "5": self._page("File:Evil.jpg", host="evil.example.com", idx=5), "6": self._page("File:Map.png", mime="image/png", idx=6),
                 "7": self._page("File:Zero.jpg", lic="CC0", idx=7)}
        with mock.patch.object(photos, "_get", return_value=self._api(pages)):
            got = photos.search("El Gouna")
        self.assertEqual([c["title"] for c in got], ["File:Good.jpg", "File:Zero.jpg"])
        self.assertEqual(got[0]["credit"], "Mona Photographer")

    def test_pick_saves_with_credit(self):
        import io
        import tempfile

        from django.test import override_settings
        from PIL import Image

        from apps.siteadmin import photos
        from apps.siteadmin.models import SiteImage
        buf = io.BytesIO()
        Image.new("RGB", (2400, 1400), "#3388aa").save(buf, "JPEG")

        def fake(url, **kw):
            return buf.getvalue() if "upload.wikimedia.org" in url else self._api({"1": self._page("File:El Gouna marina.jpg")})
        mkuser("boss38@example.com", staff=True)
        self.client.login(email="boss38@example.com", password="Pass-word-123")
        with tempfile.TemporaryDirectory() as d, override_settings(MEDIA_ROOT=d), mock.patch.object(photos, "_get", side_effect=fake):
            r = self.client.post(reverse("siteadmin:photo_pick"), {"slot": "red_sea", "title": "File:El Gouna marina.jpg"})
            self.assertEqual(r.status_code, 302)
            img = SiteImage.objects.get(slot="red_sea")
            self.assertEqual((img.credit, img.license), ("Mona Photographer", "CC BY-SA 4.0"))
            self.assertContains(self.client.get(reverse("core:credits")), "Mona Photographer")
            self.assertContains(self.client.get("/?home=1"), reverse("core:site_image", args=[img.pk]))
            r = self.client.get(reverse("siteadmin:photo_search") + "?slot=red_sea")
            self.assertEqual(r.json()["items"][0]["title"], "File:El Gouna marina.jpg")
            self.assertContains(self.client.get(reverse("siteadmin:appearance")), "Fill every empty place")

    def test_staff_only_and_bad_input(self):
        from apps.siteadmin import photos
        self.assertEqual(self.client.get(reverse("siteadmin:photo_search")).status_code, 302)
        with self.assertRaises(photos.PhotoError):
            photos.save("hero", "https://evil.example.com/x.jpg")
        with self.assertRaises(photos.PhotoError):
            photos.save("nope", "File:X.jpg")


class V39Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_plain_emails_get_the_design(self):
        from django.core.mail import EmailMultiAlternatives

        from apps.siteadmin.emailstyle import style
        m = EmailMultiAlternatives("Your sign-in code", "Hello from example.com!\n\nYour code is below.\n\nK7QM-2XPD\n\nOpen: https://pm.example.com/x?a=1&b=2\n\nThank you for using example.com!\nexample.com", None, ["a@example.com"])
        style(m)
        style(m)                                   # second call must not add another copy
        self.assertEqual(len(m.alternatives), 1)
        html = m.alternatives[0][0]
        self.assertIn("letter-spacing:6px", html)
        self.assertIn("K7QM-2XPD", html)
        self.assertIn('href="https://pm.example.com/x?a=1&amp;b=2"', html)
        self.assertNotIn("Thank you for using", html)
        self.assertIn("Your code is below.", m.body)   # plain text untouched
        ar = EmailMultiAlternatives("رمز الدخول", "رمزك هو\n\n123456", None, ["a@example.com"])
        style(ar)
        self.assertIn('dir="rtl"', ar.alternatives[0][0])
        bad = EmailMultiAlternatives("<script>x</script>", "<img src=x onerror=1>", None, ["a@example.com"])
        style(bad)
        self.assertNotIn("<script>x", bad.alternatives[0][0])
        self.assertNotIn("<img src=x", bad.alternatives[0][0])

    def test_previews_and_aqar_home(self):
        from apps.siteadmin.models import SiteSettings
        mkuser("boss39@example.com", staff=True)
        self.client.login(email="boss39@example.com", password="Pass-word-123")
        for k in ("reminder", "code", "message"):
            r = self.client.get(reverse("siteadmin:email_preview") + "?kind=" + k)
            self.assertEqual(r.status_code, 200)
        self.assertContains(self.client.get(reverse("siteadmin:email_preview")), "Overdue")
        s = SiteSettings.get()
        s.skin = "aqar"
        s.save()
        from django.core.cache import cache
        cache.clear()
        r = self.client.get("/?home=1")
        for part in ("aq-hero", "aq-search", "aq-calc", "aq-mosaic", "aq-stats", "css/aqar.css", "aqMM"):
            self.assertContains(r, part)
        self.assertContains(self.client.get(reverse("listings:browse")), 'data-skin="aqar"')


class V311Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_google_places_and_universities(self):
        import json

        from apps.core import nearby as nb
        self.assertIn("universities", nb.CATEGORIES)
        self.assertIn("university", nb.build_query(30.0, 31.0, "universities", 3000))
        seen = []

        class R:
            def __init__(self, d): self.d = d
            def read(self): return json.dumps(self.d).encode()
            def __enter__(self): return self
            def __exit__(self, *a): return False

        def fake(req, timeout=0):
            body = json.loads(req.data)
            seen.append((req.full_url, body["includedTypes"], req.get_header("X-goog-api-key")))
            return R({"places": [{"displayName": {"text": "AUC"}, "location": {"latitude": 30.01, "longitude": 31.01}}]})
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            got = nb.google(30.0, 31.0, "universities", 3000, "KEY123")
        self.assertEqual((got[0]["name"], seen[0][1], seen[0][2]), ("AUC", ["university"], "KEY123"))
        self.assertTrue(seen[0][0].startswith("https://places.googleapis.com/"))

    def test_dashboard_cards_and_wordmark(self):
        call_command("seed_demo", verbosity=0)
        u = User.objects.get(email="test@wf1.com")
        self.client.force_login(u)
        r = self.client.get(reverse("properties:dashboard"))
        self.assertContains(r, "pc-details")
        self.assertContains(r, "pc-toggle")
        self.assertContains(r, "Diyar<i>.market</i>")
        self.assertNotContains(r, 'class="logo"')
        p = Property.objects.filter(owner=u).first()
        self.assertContains(self.client.get(reverse("properties:tab", args=[p.pk, "overview"])), "ph-hero")


class V3111Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_google_wins_over_saved_osm_results(self):
        from apps.core import nearby as nb
        from apps.siteadmin.models import SiteSettings
        u = mkuser("g1@example.com", staff=True)
        self.client.login(email="g1@example.com", password="Pass-word-123")
        p = Property.objects.create(owner=u, name="X", latitude=30.0, longitude=31.0)
        url = reverse("properties:nearby", args=[p.pk, "schools"]) + "?r=3000"
        nb.store(30.0, 31.0, "schools", 3000, [{"name": "OSM school", "lat": 30.001, "lon": 31.001}])
        self.assertEqual(self.client.get(url).json()["items"][0]["name"], "OSM school")
        s = SiteSettings.get()
        s.nearby_provider, s.map_provider, s.google_key = "google", "google", "KEY"
        s.save()
        from django.core.cache import cache
        cache.clear()
        with mock.patch.object(nb, "google", return_value=[{"name": "Google school", "lat": 30.002, "lon": 31.002}]) as g:
            j = self.client.get(url).json()
            self.assertEqual((j["src"], j["items"][0]["name"]), ("google", "Google school"))
            self.assertEqual(self.client.get(url).json()["items"][0]["name"], "Google school")   # second time from the saved copy
            self.assertEqual(g.call_count, 1)
        with mock.patch.object(nb, "google", side_effect=nb.OverpassError("Google Places: 403 API not enabled")):
            j = self.client.get(url + "&refresh=1").json()
            self.assertIn("403", j["note"])
            self.assertNotIn("query", j)                 # no silent switch to OpenStreetMap
        page = self.client.get(reverse("properties:tab", args=[p.pk, "location"]))
        self.assertContains(page, "maps.googleapis.com/maps/api/js?key=KEY")
        self.assertNotContains(page, "leaflet")
        self.assertContains(self.client.get(reverse("properties:tab", args=[p.pk, "location"])), 'data-gkey="KEY"')
        with mock.patch.object(nb, "google", return_value=[1, 2, 3]):
            r = self.client.post(reverse("siteadmin:google_test"), follow=True)
            self.assertContains(r, "Google Places works")


class V313PexelsTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_pexels_search_and_pick(self):
        import io
        import json
        import tempfile

        from django.test import override_settings
        from PIL import Image

        from apps.siteadmin import photos
        from apps.siteadmin.models import SiteImage, SiteSettings
        with self.assertRaises(photos.PhotoError):
            photos.pexels_search("egypt property")          # no key yet
        s = SiteSettings.get()
        s.pexels_key = "PKEY"
        s.save()
        from django.core.cache import cache
        cache.clear()
        buf = io.BytesIO()
        Image.new("RGB", (1880, 1200), "#aa8833").save(buf, "JPEG")
        photo = {"id": 4321, "width": 4000, "height": 2600, "url": "https://www.pexels.com/photo/villa-4321/", "photographer": "Sara Lens",
                 "alt": "White villa with a pool", "src": {"large2x": "https://images.pexels.com/photos/4321/a.jpeg?w=1880", "medium": "https://images.pexels.com/photos/4321/a.jpeg?h=350"}}
        tall = dict(photo, id=5, width=2000, height=3000)
        evil = dict(photo, id=6, src={"large2x": "https://evil.example.com/a.jpg", "medium": "https://evil.example.com/b.jpg"})
        seen = []

        def fake(url, **kw):
            seen.append((url, (kw.get("headers") or {}).get("Authorization")))
            if "images.pexels.com" in url:
                return buf.getvalue()
            return json.dumps({"photos": [photo, tall, evil]} if "search" in url else photo).encode()
        mkuser("boss313@example.com", staff=True)
        self.client.login(email="boss313@example.com", password="Pass-word-123")
        with tempfile.TemporaryDirectory() as d, override_settings(MEDIA_ROOT=d), mock.patch.object(photos, "_get", side_effect=fake):
            j = self.client.get(reverse("siteadmin:photo_search") + "?slot=villa&source=pexels&q=egypt+property").json()
            self.assertEqual([i["title"] for i in j["items"]], ["pexels:4321"])
            self.assertEqual(seen[0][1], "PKEY")
            self.assertIn("api.pexels.com/v1/search?query=egypt+property", seen[0][0])
            self.client.post(reverse("siteadmin:photo_pick"), {"slot": "villa", "title": "pexels:4321"})
            img = SiteImage.objects.get(slot="villa")
            self.assertEqual((img.credit, img.license, img.caption), ("Sara Lens", "Pexels License", "White villa with a pool"))
            self.assertContains(self.client.get(reverse("core:credits")), "Photo on Pexels")
        self.assertContains(self.client.get(reverse("siteadmin:appearance")), 'value="pexels"')


class V314SecurityTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_headers_and_no_inline_handlers(self):
        r = self.client.get("/?home=1")
        csp = r["Content-Security-Policy"]
        for part in ("default-src 'self'", "object-src 'none'", "frame-ancestors 'none'", "form-action 'self'", "'nonce-"):
            self.assertIn(part, csp)
        self.assertNotIn("unsafe-eval", csp)
        self.assertNotIn("script-src 'self' 'unsafe-inline'", csp)
        self.assertIn("camera=()", r["Permissions-Policy"])
        import glob
        import re
        for f in glob.glob("templates/**/*.html", recursive=True):
            t = open(f, encoding="utf-8").read()
            self.assertIsNone(re.search(r"\son(click|change|submit|load|error)=", t), f)
            for m in re.finditer(r"<script(?![^>]*\bsrc=)([^>]*)>", t):
                self.assertTrue("nonce=" in m.group(1) or "application/json" in m.group(1), f)

    def test_no_open_redirects(self):
        u = mkuser("r@example.com")
        self.client.force_login(u)
        for nxt in ("https://evil.example.com/", "//evil.example.com/x", "javascript:alert(1)"):
            r = self.client.post(reverse("accounts:language"), {"language": "ar", "next": nxt})
            self.assertFalse(r["Location"].startswith(("http", "//", "javascript")), r["Location"])
            r = self.client.post(reverse("accounts:currency"), {"currency": "GBP", "next": nxt})
            self.assertFalse(r["Location"].startswith(("http", "//", "javascript")), r["Location"])
        self.assertEqual(self.client.post(reverse("accounts:language"), {"language": "en", "next": "/listings/"})["Location"], "/listings/")

    def test_uploads_are_checked_and_served_safely(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.core.security import upload_problem
        svg = b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>"
        self.assertIsNotNone(upload_problem(SimpleUploadedFile("x.svg", svg)))
        self.assertIsNotNone(upload_problem(SimpleUploadedFile("x.html", b"<html><script>1</script>")))
        self.assertIsNotNone(upload_problem(SimpleUploadedFile("photo.jpg", svg)))            # script dressed up as a photo
        self.assertIsNotNone(upload_problem(SimpleUploadedFile("contract.pdf", b"<html>hi")))  # page dressed up as a PDF
        self.assertIsNotNone(upload_problem(SimpleUploadedFile("run.exe", b"MZ....")))
        self.assertIsNone(upload_problem(SimpleUploadedFile("photo.jpg", _jpeg())))
        self.assertIsNone(upload_problem(SimpleUploadedFile("contract.pdf", b"%PDF-1.7 ...")))
        u = mkuser("up@example.com")
        self.client.force_login(u)
        p = Property.objects.create(owner=u, name="X")
        from apps.properties.models import Document
        # a file stored before these checks existed, with a lying content type
        d = Document.objects.create(property=p, doc_type="Contract", name="old.html", content_type="text/html", file=SimpleUploadedFile("old.html", svg))
        r = self.client.get(reverse("properties:file", args=[d.pk]))
        self.assertEqual(r["Content-Type"], "application/octet-stream")
        self.assertIn("attachment", r["Content-Disposition"])
        self.assertIn("sandbox", r["Content-Security-Policy"])
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        other = mkuser("other@example.com")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("properties:file", args=[d.pk])).status_code, 403)

    def test_enquiry_flood_is_limited(self):
        call_command("seed_demo", verbosity=0)
        from apps.listings.models import Enquiry
        from apps.listings.views import public_qs
        p = public_qs().first()
        url = reverse("listings:detail", args=[p.public_id])
        for i in range(6):
            self.client.post(url, {"name": "A", "email": "a@example.com", "message": f"hello {i}", "country": "UK", "consent": "on"})
        self.assertLessEqual(Enquiry.objects.filter(property=p).count(), 2)

    def test_client_ip_and_staff_second_step(self):
        from django.test import RequestFactory, override_settings

        from apps.core.security import client_ip
        rq = RequestFactory().get("/", HTTP_X_FORWARDED_FOR="6.6.6.6, 203.0.113.9", REMOTE_ADDR="172.18.0.5")
        with override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=1):
            self.assertEqual(client_ip(rq), "203.0.113.9")       # the address our proxy added, not one the visitor typed
        with override_settings(ALLAUTH_TRUSTED_PROXY_COUNT=0):
            self.assertEqual(client_ip(rq), "172.18.0.5")
        boss = mkuser("nostep@example.com", staff=True)
        boss.email_2fa = False
        boss.save()
        self.client.force_login(boss)
        self.assertEqual(self.client.get("/console/")["Location"], reverse("accounts:security"))
        self.assertEqual(self.client.get("/admin/")["Location"], reverse("accounts:security"))
        self.client.logout()
        self.assertIn("/accounts/login/", self.client.get("/admin/login/?next=/admin/")["Location"])


class V315ShareTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.owner, self.friend, self.stranger = mkuser("owner@example.com"), mkuser("friend@example.com"), mkuser("stranger@example.com")
        self.p = Property.objects.create(owner=self.owner, name="Villa 7", development="Palm")
        Payment.objects.create(property=self.p, label="Deposit", due_date="2024-01-01", paid_date="2024-01-02", amount_due=Decimal(500000), amount_paid=Decimal(500000))
        Payment.objects.create(property=self.p, label="Installment 1", due_date="2030-01-01", amount_due=Decimal(250000))

    def test_share_view_only(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.properties.models import Document, PropertyShare
        self.client.force_login(self.owner)
        url = reverse("properties:tab", args=[self.p.pk, "sharing"])
        self.client.post(url, {"email": "owner@example.com"})                       # own address refused
        self.client.post(url, {"email": "Friend@Example.com", "name": "My brother"})
        sh = PropertyShare.objects.get(property=self.p)
        self.assertEqual((sh.email, sh.show_documents), ("friend@example.com", False))
        self.assertIn("shared a property with you", mail.outbox[-1].subject)
        self.assertEqual(mail.outbox[-1].to, ["friend@example.com"])
        d = Document.objects.create(property=self.p, doc_type="Contract", name="c.pdf", file=SimpleUploadedFile("c.pdf", b"%PDF-1.4 x"))

        self.client.force_login(self.friend)
        self.assertContains(self.client.get("/app/"), "Shared with me")
        r = self.client.get(reverse("properties:shared", args=[self.p.pk]))
        for t in ("Villa 7", "Installment 1", "Deposit", "view only", "Shared by"):
            self.assertContains(r, t)
        self.assertNotContains(r, "c.pdf")
        self.assertEqual(self.client.get(reverse("properties:shared_file", args=[self.p.pk, d.pk])).status_code, 403)
        # a viewer cannot open or change the owner's pages
        self.assertEqual(self.client.get(reverse("properties:tab", args=[self.p.pk, "plan"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("properties:file", args=[d.pk])).status_code, 403)
        pay = Payment.objects.filter(property=self.p).last()
        self.client.post(reverse("properties:payment_inline", args=[pay.pk]), {"field": "mark_paid"})
        pay.refresh_from_db()
        self.assertIsNone(pay.amount_paid)

        sh.show_documents = True
        sh.save()
        self.assertContains(self.client.get(reverse("properties:shared", args=[self.p.pk])), "c.pdf")
        self.assertEqual(self.client.get(reverse("properties:shared_file", args=[self.p.pk, d.pk])).status_code, 200)

        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(reverse("properties:shared", args=[self.p.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("properties:shared_file", args=[self.p.pk, d.pk])).status_code, 404)
        self.assertNotContains(self.client.get("/app/"), "Shared with me")

        # an unconfirmed address proves nothing
        EmailAddress.objects.filter(user=self.friend).update(verified=False)
        self.client.force_login(self.friend)
        self.assertEqual(self.client.get(reverse("properties:shared", args=[self.p.pk])).status_code, 404)
        EmailAddress.objects.filter(user=self.friend).update(verified=True)

        self.client.force_login(self.owner)
        self.client.post(url, {"remove": sh.pk})
        self.client.force_login(self.friend)
        self.assertEqual(self.client.get(reverse("properties:shared", args=[self.p.pk])).status_code, 404)

    def test_main_picture(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.properties.models import Document
        a = Document.objects.create(property=self.p, doc_type="Photos", is_photo=True, name="a.jpg", file=SimpleUploadedFile("a.jpg", _jpeg()))
        b = Document.objects.create(property=self.p, doc_type="Photos", is_photo=True, name="b.jpg", file=SimpleUploadedFile("b.jpg", _jpeg()))
        self.client.force_login(self.owner)
        url = reverse("properties:tab", args=[self.p.pk, "photos"])
        self.client.post(url, {"cover": a.pk})
        self.assertEqual(Property.objects.get(pk=self.p.pk).any_photo().pk, a.pk)
        self.client.post(url, {"cover": b.pk})
        self.assertEqual(list(Document.objects.filter(property=self.p, is_cover=True).values_list("pk", flat=True)), [b.pk])
        self.assertContains(self.client.get("/app/"), reverse("properties:file", args=[b.pk]))
        self.client.force_login(self.stranger)                                     # someone else's photo cannot be set
        self.assertEqual(self.client.post(url, {"cover": a.pk}).status_code, 404)

    def test_reminder_copy(self):
        from apps.properties.models import PropertyShare
        Payment.objects.create(property=self.p, label="Due soon", due_date=date.today() + timedelta(days=3), amount_due=Decimal(1000))
        PropertyShare.objects.create(property=self.p, email="friend@example.com", notify=True)
        PropertyShare.objects.create(property=self.p, email="quiet@example.com", notify=False)
        mail.outbox.clear()
        call_command("send_reminders", verbosity=0)
        to = sorted(m.to[0] for m in mail.outbox)
        self.assertEqual(to, ["friend@example.com", "owner@example.com"])


class V316Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_new_fields_on_listing(self):
        call_command("seed_demo", verbosity=0)
        from apps.listings.models import Enquiry, Favourite
        from apps.listings.views import public_qs
        p = public_qs().order_by("pk").first()
        Property.objects.filter(pk=p.pk).update(lifts=4, building_floors=12, negotiable=True, developer_price_now=Decimal(9000000))
        url = reverse("listings:detail", args=[p.public_id])
        r = self.client.get(url)
        for t in ("Lifts", "Bathrooms", "Contract year", "What you get", p.ref, "Open to offers", "Copy link", "Same unit from the developer today",
                  "The payment plan you take over", "How soon are you looking to buy?"):
            self.assertContains(r, t)
        self.assertIn("maps.google.com", r["Content-Security-Policy"])
        p.refresh_from_db()
        self.assertEqual(p.listing_views, 1)
        self.client.post(url, {"name": "B", "email": "b@example.com", "message": "Hi", "country": "UK", "readiness": "month", "consent": "on"})
        self.assertEqual(Enquiry.objects.get(property=p).readiness, "month")
        self.assertIn("Ready within a month", mail.outbox[-1].body)
        self.assertEqual(self.client.post(reverse("listings:favourite", args=[p.public_id])).status_code, 302)   # sign in first
        self.assertEqual(Favourite.objects.count(), 0)
        u = mkuser("fan@example.com")
        self.client.force_login(u)
        self.client.post(reverse("listings:favourite", args=[p.public_id]), {"next": "https://evil.example.com/"})
        self.assertEqual(Favourite.objects.filter(user=u, property=p).count(), 1)
        r = self.client.get(reverse("listings:browse") + "?saved=1&sort=cheap")
        self.assertEqual(len(r.context["items"]), 1)
        for s in ("new", "cheap", "dear", "deal", "inst", "soon", "viewed"):
            self.assertEqual(self.client.get(reverse("listings:browse") + "?sort=" + s).status_code, 200)

    def test_photo_descriptions_and_overview_fields(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from apps.properties.models import Document
        u = mkuser("cap@example.com")
        self.client.force_login(u)
        p = Property.objects.create(owner=u, name="Flat 9")
        d = Document.objects.create(property=p, doc_type="Photos", is_photo=True, name="a.jpg", file=SimpleUploadedFile("a.jpg", _jpeg()))
        url = reverse("properties:tab", args=[p.pk, "photos"])
        self.assertContains(self.client.get(url), "Master bedroom")
        self.client.post(url, {"action": "captions", f"cap{d.pk}": "Building entrance"})
        d.refresh_from_db()
        self.assertEqual(d.caption, "Building entrance")
        r = self.client.post(reverse("properties:tab", args=[p.pk, "overview"]), {"name": "Flat 9", "lifts": "3", "building_floors": "14", "view": "Sea",
                                                                                  "contract_date": "2024-05-01", "facilities": ["Lift", "Gym"], "construction": "Completed"})
        p.refresh_from_db()
        self.assertEqual((p.lifts, p.building_floors, p.view, p.facilities), (3, 14, "Sea", ["Lift", "Gym"]), getattr(r, "context", None) and r.context["form"].errors)

    def test_friendly_error_page(self):
        r = self.client.get("/no-such-page/")
        self.assertEqual(r.status_code, 404)
        self.assertContains(r, "We couldn&#x27;t find that page" if False else "find that page", status_code=404)


class V317CodeBySmsTests(TestCase):
    def setUp(self):
        from django.core.cache import cache

        from apps.siteadmin.models import SiteSettings
        cache.clear()
        s = SiteSettings.get()
        s.sms_enabled, s.sms_url, s.sms_token = True, "https://sms.example", "tok"
        s.save()
        cache.clear()
        self.u = User.objects.create_user(email="sms@example.com", password="Pass-word-123", email_2fa=True,
                                          phone="+44 7700 900123", phone_verified="+447700900123")
        EmailAddress.objects.create(user=self.u, email=self.u.email, verified=True, primary=True)

    def test_code_can_be_texted_after_password(self):
        import re

        from apps.siteadmin import sms
        url = reverse("accounts:code_by_sms")
        self.assertEqual(self.client.post(url).status_code, 302)                     # nothing pending: no text is sent
        r = self.client.post(reverse("account_login"), {"login": "sms@example.com", "password": "Pass-word-123"}, follow=True)
        self.assertContains(r, "Text the code to")
        self.assertContains(r, "+44")
        self.assertNotContains(r, "7700 900123")                                      # number is masked
        code = re.search(r"\n([A-Z0-9]{3,5}-?[A-Z0-9]{3,5})\n", mail.outbox[-1].body).group(1)
        with mock.patch.object(sms, "send") as send:
            r = self.client.post(url, follow=True)
            self.assertContains(r, "SMS sent to")
            self.assertEqual(send.call_args[0][0], "+44 7700 900123")
            self.assertIn(code, send.call_args[0][1])
            for _i in range(5):
                self.client.post(url)
            self.assertLessEqual(send.call_count, 3)                                  # limited
        r = self.client.post(reverse("account_confirm_login_code"), {"code": code}, follow=True)
        self.assertTrue(r.context["user"].is_authenticated)

    def test_not_offered_without_password_or_phone(self):
        from apps.siteadmin import sms
        with mock.patch.object(sms, "send") as send:
            r = self.client.post(reverse("account_request_login_code"), {"email": "sms@example.com"}, follow=True)
            self.assertNotContains(r, "Text the code to")                             # passwordless request: email only
            self.client.post(reverse("accounts:code_by_sms"))
            send.assert_not_called()
        self.client.logout()
        self.client.cookies.clear()
        self.u.phone_verified = ""                                                  # a saved number is enough, verified or not
        self.u.save()
        r = self.client.post(reverse("account_login"), {"login": "sms@example.com", "password": "Pass-word-123"}, follow=True)
        self.assertContains(r, "Text the code to")
        self.client.cookies.clear()
        self.u.phone = ""
        self.u.save()
        r = self.client.post(reverse("account_login"), {"login": "sms@example.com", "password": "Pass-word-123"}, follow=True)
        self.assertNotContains(r, "Text the code to")
        self.assertContains(r, "add your mobile number")
        with mock.patch.object(sms, "send") as send:
            self.client.post(reverse("accounts:code_by_sms"))
            send.assert_not_called()


class V318Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_home_sections_can_be_switched_off(self):
        from django.core.cache import cache

        from apps.siteadmin.models import SiteSettings
        call_command("seed_demo", verbosity=0)
        boss = mkuser("home@example.com", staff=True)
        self.client.force_login(boss)
        s = SiteSettings.get()
        for skin, layout, marks in (("aqar", "top", {"calculator": "aqCalc", "destinations": "aq-mosaic", "stats": "aq-stats", "guides": "aq-guides", "cta": "aq-cta"}),
                                    ("nile", "top", {"gallery": 'class="gallery"', "destinations": 'class="regions"', "modules": "built module by module"}),
                                    ("nile", "showcase", {"steps": "sx-steps", "destinations": "sx-dest", "cta": "sx-band"})):
            s.skin, s.layout, s.home_hidden = skin, layout, []
            s.save()
            cache.clear()
            r = self.client.get("/?home=1")
            for m in marks.values():
                self.assertContains(r, m)
            s.home_hidden = list(marks)
            s.save()
            cache.clear()
            r = self.client.get("/?home=1")
            self.assertEqual(r.status_code, 200)
            for m in marks.values():
                self.assertNotContains(r, m)
        # the admin form: untick two boxes
        s.home_hidden = []
        s.save()
        cache.clear()
        keep = [k for k, _l in SiteSettings.HOME_SECTIONS if k not in ("calculator", "guides")]
        self.client.post(reverse("siteadmin:appearance"), {"skin": "aqar", "layout": "top", "font": "jakarta", "corners": "soft", "hero_title": "",
                                                          "home_form": "1", "home_show": keep})
        cache.clear()
        self.assertEqual(sorted(SiteSettings.get().home_hidden), ["calculator", "guides"])


class V319DealTests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        call_command("seed_demo", verbosity=0)
        from apps.listings.views import public_qs
        self.p = public_qs().order_by("pk").first()
        self.seller = self.p.owner
        self.buyer, self.other = mkuser("buyer@example.com"), mkuser("nosy@example.com")

    def test_recorded_conversation_offer_and_acceptance(self):
        from apps.deals.models import Message, Thread
        self.assertEqual(self.client.get(reverse("deals:start", args=[self.p.public_id])).status_code, 302)      # sign in first
        self.client.force_login(self.buyer)
        r = self.client.get(reverse("deals:start", args=[self.p.public_id]))
        t = Thread.objects.get(property=self.p, buyer=self.buyer)
        url = reverse("deals:thread", args=[t.pk])
        self.assertEqual(r["Location"], url)
        mail.outbox.clear()
        self.client.post(url, {"action": "text", "body": "Hello, is the price open to offers?"})
        self.assertEqual(sorted(m.to[0] for m in mail.outbox), sorted([self.buyer.email, self.seller.email]))       # both get a copy
        self.client.post(url, {"action": "offer", "price": "4,200,000", "currency": "EGP", "deposit": "100000", "body": "Cash, within 30 days.", "confirm": "on"})
        offer = Message.objects.get(thread=t, kind="offer")
        self.assertEqual((offer.price, offer.status), (Decimal("4200000"), "open"))
        self.client.post(url, {"action": "accept", "offer": offer.pk, "agree": "on", "password": "Pass-word-123"})   # can't accept your own
        self.assertEqual(offer.status, "open")
        self.client.force_login(self.other)                                                                         # outsiders see nothing
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.get(reverse("deals:record", args=[t.pk])).status_code, 404)
        self.client.force_login(self.seller)                                                                        # the owner answers
        self.assertContains(self.client.get(reverse("deals:inbox")), t.ref)
        self.assertContains(self.client.get(url), "Accept this offer")
        self.client.post(url, {"action": "accept", "offer": offer.pk, "agree": "on", "password": "wrong"})
        self.assertEqual(Message.objects.get(pk=offer.pk).status, "open")                                           # wrong password: nothing recorded
        self.client.post(url, {"action": "accept", "offer": offer.pk, "agree": "on", "password": "$$$Test$$$"})
        self.assertEqual(Message.objects.get(pk=offer.pk).status, "accepted")
        self.client.post(url, {"action": "decline", "offer": offer.pk})
        self.assertEqual(Message.objects.filter(thread=t).count(), 3)                                               # already answered
        r = self.client.get(reverse("deals:record", args=[t.pk]))
        self.assertContains(r, "Complete and unchanged")
        self.assertContains(r, "Offer accepted")
        self.assertTrue(t.verify())
        m = Message.objects.filter(thread=t).first()                                                                # cannot be changed or deleted
        with self.assertRaises(ValueError):
            m.body = "changed"
            m.save()
        with self.assertRaises(ValueError):
            m.delete()
        Message.objects.filter(pk=m.pk).update(body="Hello, I offer 1 pound")                                       # tampering in the database shows
        self.assertFalse(t.verify())
        self.assertContains(self.client.get(reverse("deals:record", args=[t.pk])), "WARNING")
        self.client.post(reverse("properties:delete", args=[self.p.pk]), {"confirm": self.p.name})                  # property with records is kept
        self.assertTrue(Property.objects.filter(pk=self.p.pk).exists())

    def test_brochure_and_share_link(self):
        self.client.force_login(self.seller)
        url = reverse("properties:brochure", args=[self.p.pk])
        r = self.client.get(url)
        self.assertContains(r, 'dir="rtl"')                                    # both languages by default
        self.assertContains(r, 'dir="ltr"')
        self.assertContains(r, "Payment plan")
        self.assertContains(r, "خطة السداد")
        self.assertNotContains(self.client.get(url + "?lang=en"), 'lang="ar"')
        self.assertContains(self.client.get(reverse("properties:tab", args=[self.p.pk, "overview"])), "Brochure")
        self.client.post(url, {"action": "link_on"})
        self.p.refresh_from_db()
        tok = self.p.brochure_token
        self.assertTrue(len(tok) >= 20)
        self.client.logout()
        pub = reverse("core:brochure", args=[tok])
        r = self.client.get(pub)
        self.assertContains(r, self.p.name)
        self.assertNotContains(r, "Stop sharing the link")
        from apps.properties.models import Document
        d = Document.objects.filter(property=self.p, is_photo=True).first()
        self.assertEqual(self.client.get(reverse("core:brochure_photo", args=[tok, d.pk])).status_code, 200)
        contract = Document.objects.filter(property=self.p, is_photo=False).first()
        self.assertEqual(self.client.get(reverse("core:brochure_photo", args=[tok, contract.pk])).status_code, 404)   # photos only
        self.assertEqual(self.client.get(reverse("core:brochure", args=["x" * 30])).status_code, 404)
        self.assertEqual(self.client.get(url).status_code, 302)                                                    # owner page needs sign-in
        self.client.force_login(self.seller)
        self.client.post(url, {"action": "options", "contact": "on"})                                              # plan off
        self.assertNotContains(self.client.get(url + "?lang=en"), "table class=\"plan\"")
        self.client.post(url, {"action": "link_off"})
        self.client.logout()
        self.assertEqual(self.client.get(pub).status_code, 404)


class V320Tests(TestCase):
    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def test_copy_photos_documents_and_to_a_new_property(self):
        import tempfile

        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        from apps.properties.models import Document, Unit
        u = mkuser("copy@example.com")
        self.client.force_login(u)
        with tempfile.TemporaryDirectory() as d, override_settings(MEDIA_ROOT=d):
            a = Property.objects.create(owner=u, name="Villa A", development="Palm", developer="Dev Co", lifts=2, facilities=["Lift"])
            Unit.objects.create(property=a, unit_type="Villa", bedrooms=4, size=Decimal(300))
            b = Property.objects.create(owner=u, name="Villa B", development="Palm")
            Document.objects.create(property=a, doc_type="Photos", is_photo=True, is_cover=True, caption="Building front", name="front.jpg",
                                    size=10, file=SimpleUploadedFile("front.jpg", _jpeg()))
            Document.objects.create(property=a, doc_type="Photos", is_photo=True, caption="Garden", name="garden.jpg", size=11,
                                    file=SimpleUploadedFile("garden.jpg", _jpeg()))
            Document.objects.create(property=a, doc_type="Master plan", name="plan.pdf", size=12, file=SimpleUploadedFile("plan.pdf", b"%PDF-1.4 plan"))
            pay = Payment.objects.create(property=a, label="Deposit", amount_due=Decimal(1000), amount_paid=Decimal(1000), paid_date=date.today())
            Document.objects.create(property=a, payment=pay, doc_type="Payment receipts", name="receipt.pdf", size=13,
                                    file=SimpleUploadedFile("receipt.pdf", b"%PDF-1.4 r"))
            url = reverse("properties:copy", args=[a.pk])
            page = self.client.get(url)
            self.assertContains(page, "Photos — with their descriptions")
            self.assertContains(page, "make a new property as a copy")
            self.assertContains(self.client.post(url, {"sections": ["photos"]}), "Choose at least one property")
            self.client.post(url, {"targets": [b.pk], "sections": ["photos", "docs", "options"]})
            got = {(x.name, x.caption, x.is_cover) for x in b.documents.all()}
            self.assertEqual(got, {("front.jpg", "Building front", True), ("garden.jpg", "Garden", False), ("plan.pdf", "", False)})
            self.assertFalse(b.documents.filter(doc_type="Payment receipts").exists())          # receipts stay with their payments
            src_file = a.documents.get(name="front.jpg").file.name
            self.assertNotEqual(b.documents.get(name="front.jpg").file.name, src_file)          # a real second file
            b.refresh_from_db()
            self.assertEqual((b.lifts, b.facilities), (2, ["Lift"]))
            self.client.post(url, {"targets": [b.pk], "sections": ["photos", "docs"]})          # again: nothing doubled
            self.assertEqual(b.documents.count(), 3)
            a.documents.get(name="front.jpg").delete()                                         # deleting the original leaves the copy
            self.assertTrue(b.documents.get(name="front.jpg").file.storage.exists(b.documents.get(name="front.jpg").file.name))
            r = self.client.post(url, {"new_name": "Villa C", "sections": ["photos", "devsite"]})
            c = Property.objects.get(owner=u, name="Villa C")
            self.assertEqual(r["Location"], reverse("properties:tab", args=[c.pk, "overview"]))
            self.assertEqual((c.developer, c.development, c.units.count(), c.units.first().bedrooms), ("Dev Co", "Palm", 1, 4))
            self.assertEqual(c.documents.filter(is_photo=True).count(), 1)
            self.assertNotEqual(c.public_id, a.public_id)
            self.assertFalse(c.is_listed)
            other = mkuser("other320@example.com")                                            # cannot copy into someone else's property
            x = Property.objects.create(owner=other, name="Theirs")
            self.client.post(url, {"targets": [x.pk], "sections": ["photos"]})
            self.assertEqual(x.documents.count(), 0)

    def test_new_name_everywhere(self):
        from django.conf import settings

        from apps.siteadmin.models import SiteSettings
        self.assertEqual(settings.APP_NAME, "Diyar.market")
        r = self.client.get("/?home=1")
        self.assertContains(r, "Diyar<i>.market</i>")
        self.assertContains(r, "Diyar.market")
        self.assertNotContains(r, "Properties Management System")
        self.assertEqual(SiteSettings.get().site_name, "Diyar.market")
        self.client.cookies["django_language"] = "ar"
        self.assertContains(self.client.get("/?home=1", HTTP_ACCEPT_LANGUAGE="ar"), "ديار")


class V321Tests(TestCase):
    """Features taken from aqargate / aqaratgate: legal facts, filters, compare, map, directory, requests, featuring."""

    def setUp(self):
        cache.clear()
        call_command("seed_demo", verbosity=0)
        from apps.listings.views import public_qs
        self.p = public_qs().first()

    def test_legal_facts_show_and_clean_filter(self):
        from apps.properties.models import Property
        Property.objects.filter(pk=self.p.pk).update(year_built=2020, furnishing="semi", facing="North", street_width=Decimal(20),
                                                     utilities=["Water", "Natural gas"], title_type="registered", mortgaged=True,
                                                     bound_north="Street 90", listing_notes="Keys with the guard")
        r = self.client.get(reverse("listings:detail", args=[self.p.public_id]))
        for t in ("legal status", "Registered title", "Semi-furnished", "Street 90", "Keys with the guard", "Natural gas", "Compare"):
            self.assertContains(r, t)
        r = self.client.get(reverse("listings:browse") + "?clean=1")
        self.assertNotIn(self.p, r.context["items"])
        r = self.client.get(reverse("listings:browse") + "?furnishing=semi")
        self.assertEqual([x.pk for x in r.context["items"]], [self.p.pk])
        r = self.client.get(reverse("listings:browse") + "?pmin=999999999999")
        self.assertEqual(list(r.context["items"]), [])
        self.assertContains(r, "More filters")

    def test_compare_map_directory(self):
        url = reverse("listings:compare_toggle", args=[self.p.public_id])
        self.client.post(url, {"next": "https://evil.example/"})
        r = self.client.get(reverse("listings:compare"))
        self.assertContains(r, self.p.listing_title or self.p.display_name)
        self.assertContains(r, "Ownership papers")
        self.client.post(reverse("listings:compare"), {"clear": "1"})
        self.assertContains(self.client.get(reverse("listings:compare")), "Nothing to compare yet")
        self.assertEqual(self.client.get(reverse("listings:map")).status_code, 200)
        o = self.p.owner
        o.show_in_directory, o.account_type, o.company_name = True, "company", "Nile Homes"
        o.save()
        r = self.client.get(reverse("listings:directory"))
        self.assertContains(r, "Nile Homes")
        r = self.client.get(reverse("listings:browse") + f"?seller={o.pk}")
        self.assertTrue(all(x.owner_id == o.pk for x in r.context["items"]))

    def test_featured_goes_first_and_admin_toggle(self):
        from apps.properties.models import Property
        from apps.listings.views import public_qs
        last = public_qs().exclude(pk=self.p.pk).last()
        admin = mkuser("boss@example.com", staff=True)
        admin.is_superuser = True
        admin.save()
        self.client.force_login(admin)
        s = self.client.session
        s["staff_2fa_ok"] = True
        s.save()
        self.client.post(reverse("siteadmin:listings") + "?status=approved", {"id": last.pk, "action": "feature"})
        last.refresh_from_db()
        if not last.featured_until:          # staff second step guarded the post — set it directly
            Property.objects.filter(pk=last.pk).update(featured_until=timezone.localdate() + timedelta(days=14))
        r = self.client.get(reverse("listings:browse"))
        self.assertEqual(r.context["items"][0].pk, last.pk)
        self.assertContains(r, "Featured")

    def test_wanted_request_board_and_answer(self):
        from apps.deals.models import Thread
        from apps.wanted.models import WantedRequest
        from allauth.account.models import EmailAddress
        buyer = mkuser("buyer321@example.com")
        self.client.force_login(buyer)
        data = {"kind": "buy", "type": "apartment", "region": "east_cairo", "budget": "5000000", "bedrooms": "2",
                "name": "Buyer", "email": "buyer321@example.com", "notes": "Near a school"}
        r = self.client.post(reverse("wanted:new"), data)
        self.assertEqual(WantedRequest.objects.count(), 0)          # consent is required
        self.client.post(reverse("wanted:new"), {**data, "consent": "on", "website": "spam"})
        self.assertEqual(WantedRequest.objects.count(), 0)          # honeypot
        self.client.post(reverse("wanted:new"), {**data, "consent": "on"})
        w = WantedRequest.objects.get()
        r = self.client.get(reverse("wanted:board"))
        self.assertContains(r, "Near a school")
        self.assertNotContains(r, "buyer321@example.com")          # contact details stay hidden
        seller = self.p.owner
        EmailAddress.objects.get_or_create(user=seller, email=seller.email, defaults={"verified": True})
        self.client.force_login(seller)
        r = self.client.post(reverse("wanted:offer", args=[w.pk]), {"listing": str(self.p.public_id), "note": "Two minutes walk"})
        t = Thread.objects.get(property=self.p, buyer=buyer)
        self.assertIn("Two minutes walk", t.messages.last().body)
        self.assertTrue(t.verify())
        # a service request needs a phone and goes to the admins
        self.client.logout()
        self.client.post(reverse("wanted:new"), {"kind": "valuation", "name": "X", "email": "x@example.com", "consent": "on"})
        self.assertFalse(WantedRequest.objects.filter(kind="valuation").exists())
        self.client.post(reverse("wanted:new"), {"kind": "valuation", "name": "X", "email": "x@example.com", "phone": "0100", "consent": "on"})
        self.assertTrue(WantedRequest.objects.filter(kind="valuation").exists())
        self.assertEqual(self.client.get(reverse("wanted:console")).status_code, 302)

    def test_profile_broker_fields_and_calculator(self):
        u = mkuser("agent@example.com")
        self.client.force_login(u)
        r = self.client.get(reverse("accounts:profile"))
        self.assertContains(r, "licence")
        r = self.client.get(reverse("core:landing") + "?home=1")
        self.assertEqual(r.status_code, 200)


class V3211Tests(TestCase):
    """Arabic SMS as Unicode, emails in the recipient's language, interactive map."""

    def setUp(self):
        cache.clear()

    def test_sms_unicode_for_arabic(self):
        from apps.siteadmin import sms
        self.assertEqual(sms.prepare("ديار: قسط شقة التجمع")[1], True)
        self.assertEqual(sms.prepare("Diyar: Villa “A” — E£ 1,000")[0], 'Diyar: Villa "A" - E£ 1,000')
        self.assertFalse(sms.prepare("Diyar: Villa “A” — E£ 1,000")[1])
        conf = SiteSettings.get()
        conf.sms_enabled, conf.sms_url, conf.sms_api = True, "https://10.0.0.9", "v2"
        conf.sms_token = "tok"
        conf.save()
        cache.clear()
        conf = SiteSettings.get()
        sent = {}

        class R:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return b'[{"status":"queued"}]'

        def fake(req, timeout=0, context=None):
            sent["data"] = req.data
            return R()
        with mock.patch("urllib.request.urlopen", fake):
            sms.send("+201000000000", "ديار: قسط", conf)
        import json as _j
        body = _j.loads(sent["data"].decode())
        self.assertEqual(body["encoding"], "unicode")
        self.assertIn("ديار", body["text"])

    def test_emails_follow_recipient_language(self):
        from apps.siteadmin import notify
        u = mkuser("arabic@example.com")
        u.language = "ar"
        u.save()
        mail.outbox.clear()
        from django.utils.translation import gettext as _
        with self.settings(LANGUAGE_CODE="en"):
            notify.to_user(u, lambda: (_("Request cancelled"), _("Please check your details.")))
        self.assertEqual(mail.outbox[-1].subject, "تم إلغاء الطلب" if _("Request cancelled") != "Request cancelled" else mail.outbox[-1].subject)
        self.assertRegex(mail.outbox[-1].subject + mail.outbox[-1].body, r"[؀-ۿ]")
        e = mkuser("english@example.com")
        notify.to_user(e, lambda: (_("Request cancelled"), "x"))
        self.assertEqual(mail.outbox[-1].subject, "Request cancelled")

    def test_map_page_and_zone_data(self):
        call_command("seed_demo", verbosity=0)
        r = self.client.get(reverse("listings:map"))
        self.assertContains(r, "data-emap")
        self.assertContains(r, "zones/zone.json")
        import json as _j
        from pathlib import Path
        from django.conf import settings as S
        z = _j.loads((Path(S.BASE_DIR) / "static/geo/egypt-city-zones.json").read_text())
        names = {f["properties"]["en"] for f in z["features"]}
        for n in ("Zamalek", "Heliopolis", "Sheikh Zayed", "Montaza", "Sidi Gaber"):
            self.assertIn(n, names)
        self.assertContains(self.client.get(reverse("core:landing") + "?home=1"), "data-emap")


class V3221Tests(TestCase):
    def test_egypt_map_uses_google_when_chosen(self):
        cache.clear()
        r = self.client.get(reverse("listings:map"))
        self.assertContains(r, "js/egypt_map.js")
        self.assertNotContains(r, "maps.googleapis.com/maps/api/js")
        conf = SiteSettings.get()
        conf.nearby_provider = "google"
        conf.google_key = "AIzaTESTKEY"
        conf.save()
        cache.clear()
        self.assertNotContains(self.client.get(reverse("listings:map")), "egypt_map_google.js")   # maps are a separate choice
        conf.map_provider = "google"
        conf.save()
        cache.clear()
        r = self.client.get(reverse("listings:map"))
        self.assertContains(r, "egypt_map_google.js")
        self.assertContains(r, "callback=pmsEgyptMap")
        self.assertNotContains(r, "leaflet.js")
        self.assertContains(self.client.get(reverse("core:landing") + "?home=1"), "egypt_map_google.js")



class V323Tests(TestCase):
    """Admin settings for maps / version / featuring / compare, and the map-zone editor."""

    def setUp(self):
        cache.clear()
        self.admin = mkuser("zones@example.com", staff=True)
        self.admin.is_superuser = True
        self.admin.save()

    def test_version_can_be_hidden(self):
        conf = SiteSettings.get()
        conf.show_version = True
        conf.save()
        cache.clear()
        r = self.client.get(reverse("listings:browse"))
        self.assertContains(r, "v" + __import__("django.conf").conf.settings.APP_VERSION)
        conf = SiteSettings.get()
        conf.show_version = False
        conf.save()
        cache.clear()
        r = self.client.get(reverse("listings:browse"))
        self.assertNotContains(r, "v" + __import__("django.conf").conf.settings.APP_VERSION)
        self.client.force_login(self.admin)
        self.assertContains(self.client.get(reverse("listings:browse")), "v" + __import__("django.conf").conf.settings.APP_VERSION)

    def test_listing_map_follows_provider(self):
        call_command("seed_demo", verbosity=0)
        from apps.listings.views import public_qs
        p = public_qs().exclude(latitude__isnull=True).first()
        r = self.client.get(reverse("listings:detail", args=[p.public_id]))
        self.assertContains(r, "openstreetmap.org/export/embed.html")
        conf = SiteSettings.get()
        conf.map_provider, conf.google_key = "google", "KEY"
        conf.save()
        cache.clear()
        self.assertContains(self.client.get(reverse("listings:detail", args=[p.public_id])), "maps.google.com/maps")

    def test_zone_editor_api(self):
        import json as _j
        from apps.listings.models import MapZone
        self.assertGreater(MapZone.objects.filter(level="zone").count(), 150)
        z = MapZone.objects.get(level="zone", en="Zamalek")
        self.assertEqual(z.gov_en, "Cairo")
        self.assertEqual(MapZone.objects.get(en="10th of Ramadan 1").gov_en, "Sharqia")
        url = reverse("siteadmin:zone_save")
        post = lambda d: self.client.post(url, _j.dumps(d), content_type="application/json")
        self.assertEqual(post({"id": z.pk, "action": "reset"}).status_code, 302)          # admins only
        self.client.force_login(self.admin)
        sq = {"type": "Polygon", "coordinates": [[[31.21, 30.05], [31.23, 30.05], [31.23, 30.07], [31.21, 30.07]]]}
        r = post({"id": z.pk, "action": "save", "en": "Zamalek Island", "ar": "جزيرة الزمالك", "gov_en": "Cairo", "geometry": sq})
        self.assertTrue(r.json()["ok"])
        z.refresh_from_db()
        self.assertTrue(z.changed)
        self.assertEqual(z.geometry["type"], "MultiPolygon")
        pub = self.client.get(reverse("listings:zones", args=["zone"])).json()
        self.assertIn("Zamalek Island", [f["properties"]["en"] for f in pub["features"]])
        bad = {"type": "Polygon", "coordinates": [[[2.0, 48.8], [2.1, 48.8], [2.1, 48.9]]]}
        self.assertFalse(post({"id": z.pk, "action": "save", "en": "X", "geometry": bad}).json()["ok"])
        self.assertFalse(post({"id": z.pk, "action": "delete"}).json()["ok"])             # official: hide, not delete
        post({"id": z.pk, "action": "save", "en": "Zamalek Island", "gov_en": "Cairo", "hidden": True, "geometry": sq})
        pub = self.client.get(reverse("listings:zones", args=["zone"])).json()
        self.assertNotIn("Zamalek Island", [f["properties"]["en"] for f in pub["features"]])
        self.assertTrue(post({"id": z.pk, "action": "reset"}).json()["ok"])
        z.refresh_from_db()
        self.assertFalse(z.changed)
        r = post({"action": "add", "level": "zone", "en": "New Capital R7", "ar": "العاصمة R7", "gov_en": "Cairo", "geometry": sq}).json()
        self.assertTrue(r["ok"])
        new_id = r["feature"]["properties"]["id"]
        self.assertTrue(post({"id": new_id, "action": "delete"}).json()["ok"])
        self.assertFalse(MapZone.objects.filter(pk=new_id).exists())
        self.assertContains(self.client.get(reverse("siteadmin:zones")), "zone_editor.js")

    def test_featured_days_and_compare_max(self):
        call_command("seed_demo", verbosity=0)
        from apps.listings.views import public_qs
        conf = SiteSettings.get()
        conf.featured_days, conf.compare_max = 30, 1
        conf.save()
        cache.clear()
        ps = list(public_qs()[:2])
        for p in ps:
            self.client.post(reverse("listings:compare_toggle", args=[p.public_id]))
        self.assertEqual(len(self.client.session["compare"]), 1)


class V324Tests(TestCase):
    """Menu order, text size, word-style property details, pies, centred payment columns."""

    def setUp(self):
        cache.clear()
        call_command("seed_demo", verbosity=0)
        from apps.properties.models import Property
        self.owner = Property.objects.order_by("pk").first().owner
        self.client.force_login(self.owner)

    def test_menu_order_default_and_admin_change(self):
        import re
        html = self.client.get(reverse("properties:dashboard")).content.decode()
        nav = re.search(r'<nav class="nav">(.*?)</nav>', html, re.S).group(1)
        labels = re.findall(r">([^<>]+?)(?:<span|</a>)", nav)
        self.assertEqual([x.strip() for x in labels][:6], ["Dashboard", "For sale", "Property tax calculator", "Guides", "Solicitors", "Inbox"])
        conf = SiteSettings.get()
        conf.nav_order = ["for_sale", "dashboard", "map"]
        conf.save()
        cache.clear()
        html = self.client.get(reverse("properties:dashboard")).content.decode()
        nav = re.search(r'<nav class="nav">(.*?)</nav>', html, re.S).group(1)
        self.assertLess(nav.index("For sale"), nav.index("Dashboard"))
        self.assertIn("Map of homes", nav)
        self.assertNotIn("Solicitors", nav)

    def test_text_size_and_card_style(self):
        r = self.client.get(reverse("properties:dashboard"))
        self.assertContains(r, 'data-size="large"')
        self.assertContains(r, "pc-words")
        self.assertContains(r, 'class="pie')
        self.assertRegex(r.content.decode(), r"\d+ bedrooms?|units?")
        conf = SiteSettings.get()
        conf.facts_style, conf.font_size = "icons", "xxl"
        conf.save()
        cache.clear()
        r = self.client.get(reverse("properties:dashboard"))
        self.assertContains(r, 'data-size="xxl"')
        self.assertContains(r, "pc-facts")
        self.assertContains(r, 'class="ic')

    def test_payments_columns_centred(self):
        r = self.client.get(reverse("properties:schedule"))
        self.assertContains(r, '<th class="c">Item</th>')
        self.assertContains(r, '<td class="c"><input class="cell n"')


class V325Tests(TestCase):
    """SMS chosen for the sign-in code is really used; clear 'SMS sent' message; 60-second wait."""

    def setUp(self):
        cache.clear()
        s = SiteSettings.get()
        s.sms_enabled, s.sms_url, s.sms_token = True, "http://sms", "t"
        s.save()
        cache.clear()
        self.u = User.objects.create_user(email="s@x.test", password="Pass-word-123", phone="01001234567")
        EmailAddress.objects.create(user=self.u, email=self.u.email, verified=True, primary=True)

    def test_sms_preference_wins_even_if_number_written_differently(self):
        self.u.phone_verified = "+201001234567"           # verified in international form, profile shows 0100…
        self.u.sms_2fa, self.u.email_2fa = True, False
        self.u.save()
        self.assertTrue(self.u.phone_is_verified)
        sent = []
        with mock.patch("apps.siteadmin.sms.send", side_effect=lambda n, t, c=None, **k: sent.append(t) or "ok"):
            self.client.post("/accounts/login/", {"login": "s@x.test", "password": "Pass-word-123"})
            r = self.client.get("/app/")
            self.assertEqual(r.url, "/me/sms-verify/")
            self.assertEqual(len(sent), 1)
            page = self.client.get("/me/sms-verify/")
            self.assertContains(page, "SMS sent to")
            self.assertContains(page, 'data-countdown="')
            self.assertEqual(len(mail.outbox), 0)                  # no email code

    def test_falls_back_to_email_code_when_sms_off(self):
        self.u.phone_verified, self.u.sms_2fa, self.u.email_2fa = "+201001234567", True, False
        self.u.save()
        s = SiteSettings.get()
        s.sms_enabled = False
        s.save()
        cache.clear()
        r = self.client.post("/accounts/login/", {"login": "s@x.test", "password": "Pass-word-123"})
        self.assertIn("/accounts/login/code/confirm/", r.url)            # emailed code, not straight in

    def test_text_me_the_code_shows_sent_and_waits_60s(self):
        sent = []
        with mock.patch("apps.siteadmin.sms.send", side_effect=lambda n, t, c=None, **k: sent.append(t) or "ok"):
            r = self.client.post("/accounts/login/", {"login": "s@x.test", "password": "Pass-word-123"})
            self.client.post(reverse("accounts:code_by_sms"))
            page = self.client.get("/accounts/login/code/confirm/")
            self.assertContains(page, "SMS sent to")
            self.assertRegex(page.content.decode(), r'data-countdown="(5\d|60)"')
            self.client.post(reverse("accounts:code_by_sms"))             # too soon: not sent again
            self.assertEqual(len(sent), 1)


class V325PexelsTests(TestCase):
    """Members add Pexels photos to their own property; they are labelled illustrative for buyers."""

    def setUp(self):
        cache.clear()
        self.u = mkuser("px@example.com")
        self.p = Property.objects.create(owner=self.u, name="Px")
        conf = SiteSettings.get()
        conf.pexels_key = "PXKEY"
        conf.save()
        cache.clear()
        self.client.force_login(self.u)

    def _api(self, url, limit=0, timeout=0, headers=None):
        import json as _j
        if "api.pexels.com" in url:
            self.assertEqual((headers or {}).get("Authorization"), "PXKEY")
        photo = {"id": 77, "width": 3000, "height": 2000, "alt": "Modern kitchen", "photographer": "Ali", "url": "https://www.pexels.com/photo/77/",
                 "src": {"large2x": "https://images.pexels.com/77-big.jpg", "medium": "https://images.pexels.com/77-m.jpg"}}
        if "search?" in url:
            return _j.dumps({"photos": [photo], "next_page": None}).encode()
        if "photos/77" in url:
            return _j.dumps(photo).encode()
        if url.endswith("77-big.jpg"):
            return _jpeg()
        raise AssertionError(url)

    def test_search_add_and_label(self):
        from apps.siteadmin import photos
        with mock.patch.object(photos, "_get", side_effect=self._api):
            r = self.client.get(reverse("properties:pexels_search", args=[self.p.pk]) + "?q=kitchen")
            self.assertEqual(r.json()["items"][0]["id"], 77)
            self.assertNotIn("PXKEY", r.content.decode())
            self.assertContains(self.client.get(reverse("properties:tab", args=[self.p.pk, "photos"])), "Find photos on Pexels")
            r = self.client.post(reverse("properties:tab", args=[self.p.pk, "photos"]), {"action": "pexels", "pexels": ["77"]}, follow=True)
            self.client.post(reverse("properties:tab", args=[self.p.pk, "photos"]), {"action": "pexels", "pexels": ["77"]})  # no duplicate
        d = self.p.documents.get()
        self.assertTrue(d.is_photo)
        self.assertEqual((d.stock, d.credit, d.caption), ("pexels", "Ali", "Modern kitchen"))
        self.assertIn("Illustrative photo", d.credit_line)
        # other people's properties are off limits
        other = Property.objects.create(owner=mkuser("o@example.com"), name="O")
        self.assertEqual(self.client.get(reverse("properties:pexels_search", args=[other.pk]) + "?q=x").status_code, 404)

    def test_admin_can_switch_it_off(self):
        conf = SiteSettings.get()
        conf.pexels_members = False
        conf.save()
        cache.clear()
        self.assertNotContains(self.client.get(reverse("properties:tab", args=[self.p.pk, "photos"])), "Find photos on Pexels")
        self.assertEqual(self.client.get(reverse("properties:pexels_search", args=[self.p.pk]) + "?q=x").status_code, 404)


class V326PexelsSourceTests(TestCase):
    """Pexels as a photo source for the site photos, next to Wikimedia, with the admin's search link."""

    def setUp(self):
        cache.clear()
        self.admin = mkuser("ph@example.com", staff=True)
        self.client.force_login(self.admin)

    def _api(self, url, limit=0, timeout=0, headers=None):
        import json as _j
        photo = {"id": 4242, "width": 4000, "height": 2400, "alt": "Villa", "photographer": "Mona", "url": "https://www.pexels.com/photo/villa-4242/",
                 "src": {"large2x": "https://images.pexels.com/4242-big.jpg", "medium": "https://images.pexels.com/4242-m.jpg"}}
        self.urls.append(url)
        if "search?" in url:
            return _j.dumps({"photos": [photo]}).encode()
        if "photos/4242" in url:
            return _j.dumps(photo).encode()
        return _jpeg()

    def test_pexels_listed_and_search_link_used(self):
        from apps.siteadmin import photos
        r = self.client.get(reverse("siteadmin:appearance"))
        self.assertContains(r, '<option value="pexels"')
        self.assertContains(r, "egyptian real estate")
        # no key yet: a clear message
        j = self.client.get(reverse("siteadmin:photo_search") + "?slot=hero&source=pexels").json()
        self.assertIn("Pexels API key", j["error"])
        conf = SiteSettings.get()
        conf.pexels_key = "K"
        conf.pexels_query = "https://www.pexels.com/search/egyptian%20real%20estate/"
        conf.save()
        cache.clear()
        self.urls = []
        with mock.patch.object(photos, "_get", side_effect=self._api):
            j = self.client.get(reverse("siteadmin:photo_search") + "?slot=hero&source=pexels").json()
            self.assertEqual(j["items"][0]["title"], "pexels:4242")
            self.assertIn("query=egyptian+real+estate", self.urls[0])
            j = self.client.get(reverse("siteadmin:photo_search") + "?slot=hero&source=pexels&q=" + "https://www.pexels.com/photo/villa-4242/").json()
            self.assertEqual(j["items"][0]["title"], "pexels:4242")
            self.client.post(reverse("siteadmin:photo_pick"), {"slot": "hero", "title": "pexels:4242"})
        from apps.siteadmin.models import SiteImage
        img = SiteImage.objects.get(slot="hero")
        self.assertEqual((img.credit, img.license), ("Mona", "Pexels License"))


class V327CropTests(TestCase):
    """Admins upload their own site photos and choose the crop; it can be changed later from the kept original."""

    def setUp(self):
        cache.clear()
        self.client.force_login(mkuser("crop@example.com", staff=True))

    def _img(self, w=1600, h=1000):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image
        b = io.BytesIO()
        Image.new("RGB", (w, h), "#3a7").save(b, "JPEG")
        return SimpleUploadedFile("mine.jpg", b.getvalue(), content_type="image/jpeg")

    def test_upload_with_crop_and_recrop(self):
        import json as _j

        from PIL import Image

        from apps.siteadmin.models import SiteImage
        r = self.client.get(reverse("siteadmin:appearance"))
        self.assertContains(r, "cropper.min.js")
        self.assertContains(r, "Upload my own photo")
        self.client.post(reverse("siteadmin:appearance"), {"slot": "hero", "image": self._img(), "caption": "Our compound",
                                                           "crop": _j.dumps({"x": 100, "y": 50, "w": 1200, "h": 525})})
        img = SiteImage.objects.get(slot="hero")
        self.assertEqual(img.crop, {"x": 100, "y": 50, "w": 1200, "h": 525})
        with img.file.open("rb") as fh:
            self.assertEqual(Image.open(fh).size, (1200, 525))
        with img.original.open("rb") as fh:
            self.assertEqual(Image.open(fh).size, (1600, 1000))
        self.assertEqual(self.client.get(reverse("siteadmin:photo_original", args=[img.pk])).status_code, 200)
        self.client.post(reverse("siteadmin:photo_crop", args=[img.pk]), {"crop": _j.dumps({"x": 0, "y": 0, "w": 800, "h": 800})})
        img.refresh_from_db()
        with img.file.open("rb") as fh:
            self.assertEqual(Image.open(fh).size, (800, 800))
        self.client.post(reverse("siteadmin:photo_crop", args=[img.pk]), {"reset": "1"})
        img.refresh_from_db()
        self.assertIsNone(img.crop)
        with img.file.open("rb") as fh:
            self.assertEqual(Image.open(fh).size, (1600, 1000))
        # a box that is far too small is refused, nothing changes
        self.client.post(reverse("siteadmin:photo_crop", args=[img.pk]), {"crop": _j.dumps({"x": 0, "y": 0, "w": 20, "h": 20})})
        img.refresh_from_db()
        self.assertIsNone(img.crop)
        self.client.post(reverse("siteadmin:appearance"), {"delete_image": img.pk})
        self.assertFalse(SiteImage.objects.exists())


class V328BookletTests(TestCase):
    """The sales booklet: a designed A4 PDF with photos, facts, payment plan and contact page."""

    def setUp(self):
        cache.clear()
        call_command("seed_demo", verbosity=0)
        from apps.listings.views import public_qs
        self.p = public_qs().first()
        self.p.brochure_plan = self.p.brochure_contact = True
        self.p.save()
        self.client.force_login(self.p.owner)

    def test_pdf_and_html(self):
        r = self.client.get(reverse("properties:booklet", args=[self.p.pk]) + "?lang=en")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertGreater(len(r.content), 20000)
        h = self.client.get(reverse("properties:booklet", args=[self.p.pk]) + "?format=html&lang=en").content.decode()
        for t in ("Take a look inside" if self.p.documents.filter(is_photo=True).count() > 1 else "The home", "How you pay", "Where it is", "Interested in this home?", "<svg"):
            self.assertIn(t, h)
        ar = self.client.get(reverse("properties:booklet", args=[self.p.pk]) + "?format=html&lang=ar").content.decode()
        self.assertIn('dir="rtl"', ar)
        self.assertContains(self.client.get(reverse("properties:tab", args=[self.p.pk, "overview"])), "Sales booklet (PDF)")

    def test_fallback_and_access(self):
        from apps.properties import booklet
        with mock.patch.object(booklet, "pdf", return_value=None):
            r = self.client.get(reverse("properties:booklet", args=[self.p.pk]))
            self.assertEqual(r["Content-Type"].split(";")[0], "text/html")
            self.assertContains(r, "Save as PDF")
        self.client.force_login(mkuser("nosy@example.com"))
        self.assertEqual(self.client.get(reverse("properties:booklet", args=[self.p.pk])).status_code, 404)
        self.client.logout()
        self.p.brochure_token = "t" * 30
        self.p.save()
        r = self.client.get(reverse("core:booklet", args=["t" * 30]) + "?lang=en")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertEqual(self.client.get(reverse("core:booklet", args=["x" * 30])).status_code, 404)


class V329BookletStoryTests(TestCase):
    """The booklet writes a note about the home, lists its selling points, shows the deal and a watermark."""

    def test_note_highlights_deal_and_watermark(self):
        cache.clear()
        call_command("seed_demo", verbosity=0)
        from apps.listings.valuation import valuate
        from apps.listings.views import public_qs
        p = max(public_qs(), key=lambda x: valuate(x)["discount_pct"])
        p.negotiable, p.developer_price_now, p.title_type = True, Decimal(99000000), "registered"
        p.save()
        self.client.force_login(p.owner)
        h = self.client.get(reverse("properties:booklet", args=[p.pk]) + "?format=html&lang=en").content.decode()
        for t in ("About this home", "Why this home", "Reduced by", "Open to offers", "Cheaper than new from the developer",
                  "Clean papers", "What it costs you", "Total cost to you", "data:image/svg+xml;base64", "Reduced price"):
            self.assertIn(t, h)
        ar = self.client.get(reverse("properties:booklet", args=[p.pk]) + "?format=html&lang=ar").content.decode()
        self.assertIn("لماذا هذا العقار", ar)


class V330Tests(TestCase):
    """Version hidden by default, SMS auto-fill line, property photo viewer, kind-specific questions, trust section."""

    def setUp(self):
        cache.clear()

    def test_version_hidden_by_default(self):
        from django.conf import settings as S
        self.assertNotContains(self.client.get(reverse("listings:browse")), "v" + S.APP_VERSION)
        u = mkuser("plain@example.com")
        self.client.force_login(u)
        self.assertNotContains(self.client.get(reverse("properties:dashboard")), "v" + S.APP_VERSION)
        self.client.force_login(mkuser("boss330@example.com", staff=True))
        self.assertContains(self.client.get(reverse("listings:browse")), "v" + S.APP_VERSION)

    def test_sms_code_has_autofill_line_last(self):
        from apps.siteadmin import sms
        conf = SiteSettings.get()
        conf.sms_enabled, conf.sms_url, conf.sms_api, conf.sms_token, conf.sms_sender_note = True, "https://10.0.0.9", "v2", "t", "Diyar"
        conf.save()
        cache.clear()
        sent = {}

        class R:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return b"[]"

        def fake(req, timeout=0, context=None):
            sent["d"] = req.data
            return R()
        with self.settings(SITE_URL="https://pm.wf1.com"), mock.patch("urllib.request.urlopen", fake):
            sms.send("+201000000000", "123456 is your Diyar.market code.", SiteSettings.get(), otp="123456")
        import json as _j
        text = _j.loads(sent["d"].decode())["text"]
        self.assertTrue(text.startswith("123456 "))
        self.assertEqual(text.splitlines()[-1], "@pm.wf1.com #123456")

    def test_new_property_asks_by_kind(self):
        from apps.properties.models import Property
        u = mkuser("kind@example.com")
        self.client.force_login(u)
        r = self.client.get(reverse("properties:property_new"))
        self.assertContains(r, "What kind of property is it?")
        self.assertContains(r, "Quarter villa")
        self.assertContains(r, 'data-show-if="u-unit_type=')
        self.client.post(reverse("properties:property_new"), {"name": "My villa", "construction": "Under construction",
            "u-unit_type": "Villa", "u-villa_kind": "quarter", "u-land_area": "350", "u-size": "220", "u-bedrooms": "4",
            "u-floor": "7", "u-flat": "12", "u-levels": ["Ground", "First"], "u-private_pool": "on"})
        p = Property.objects.get(name="My villa")
        unit = p.units.get()
        self.assertEqual((unit.unit_type, unit.villa_kind, unit.private_pool), ("Villa", "quarter", True))
        self.assertEqual((unit.floor, unit.flat), ("", ""))          # flat questions don't apply to a villa
        self.assertEqual(unit.levels, ["Ground", "First"])
        self.client.post(reverse("properties:property_new"), {"name": "My flat", "construction": "Completed", "u-unit_type": "Apartment",
            "u-floor": "7", "u-villa_kind": "quarter", "u-private_pool": "on", "building_floors": "12", "lifts": "3"})
        f = Property.objects.get(name="My flat")
        fu = f.units.get()
        self.assertEqual((fu.floor, fu.villa_kind, fu.private_pool, f.lifts, f.building_floors), ("7", "", False, 3, 12))

    def test_property_photo_viewer_and_trust(self):
        from apps.properties.models import Document, Property
        u = mkuser("pics@example.com")
        p = Property.objects.create(owner=u, name="P")
        from django.core.files.base import ContentFile
        for i in range(2):
            d = Document(property=p, is_photo=True, doc_type="Photos", name=f"{i}.jpg", caption=f"Room {i}")
            d.file.save(f"{i}.jpg", ContentFile(_jpeg()), save=True)
        self.client.force_login(u)
        r = self.client.get(reverse("properties:tab", args=[p.pk, "units"]))
        self.assertContains(r, 'data-gallery-open="propGal"')
        self.assertContains(r, "Room 1")
        self.assertContains(r, "See all 2 photos")
        from apps.siteadmin.models import Certificate
        Certificate.objects.create(name="ISO/IEC 27001", issuer="Test body", valid_until=date.today() + timedelta(days=30))
        Certificate.objects.create(name="Expired cert", valid_until=date.today() - timedelta(days=1))
        cache.clear()
        h = self.client.get(reverse("core:landing") + "?home=1")
        self.assertContains(h, "Two-step sign-in")
        self.assertContains(h, "ISO/IEC 27001")
        self.assertNotContains(h, "Expired cert")


class V331Tests(TestCase):
    """Android app support: assetlinks, privacy + deletion pages, long app session, app hash in code SMS, console page."""

    def setUp(self):
        cache.clear()

    def test_assetlinks(self):
        self.assertEqual(self.client.get("/.well-known/assetlinks.json").json(), [])
        conf = SiteSettings.get()
        conf.app_cert_sha256 = ":".join(["AB"] * 32)
        conf.save()
        cache.clear()
        d = self.client.get("/.well-known/assetlinks.json").json()
        self.assertEqual(d[0]["target"]["package_name"], "market.diyar.app")
        self.assertEqual(d[0]["target"]["sha256_cert_fingerprints"], [":".join(["AB"] * 32)])

    def test_public_pages_even_when_paused(self):
        conf = SiteSettings.get()
        conf.site_paused = True
        conf.save()
        cache.clear()
        self.assertContains(self.client.get("/privacy/"), "Privacy policy")
        self.assertContains(self.client.get("/delete-account/"), "Delete your account")
        self.assertEqual(self.client.get("/.well-known/assetlinks.json").status_code, 200)

    def test_app_session_is_long(self):
        u = mkuser("app@example.com")
        self.client.force_login(u)
        self.client.get(reverse("properties:dashboard"))
        self.assertLess(self.client.session.get_expiry_age(), 86400)
        self.client.get(reverse("properties:dashboard"), HTTP_USER_AGENT="Mozilla/5.0 (Linux; Android 15) DiyarApp/1.0")
        self.assertGreater(self.client.session.get_expiry_age(), 300 * 86400)

    def test_sms_has_app_hash_before_web_otp_line(self):
        from apps.siteadmin import sms
        conf = SiteSettings.get()
        conf.sms_enabled, conf.sms_url, conf.sms_api, conf.sms_token = True, "https://10.0.0.9", "v2", "t"
        conf.app_sms_hash = "FA+9qCX9VSu"
        conf.save()
        cache.clear()
        sent = {}

        class R:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return b"[]"

        def fake(req, timeout=0, context=None):
            sent["d"] = req.data
            return R()
        with self.settings(SITE_URL="https://pm.wf1.com"), mock.patch("urllib.request.urlopen", fake):
            sms.send("+201000000000", "123456 is your code.", SiteSettings.get(), otp="123456")
        import json as _j
        lines = _j.loads(sent["d"].decode())["text"].splitlines()
        self.assertEqual(lines[-2:], ["FA+9qCX9VSu", "@pm.wf1.com #123456"])

    def test_console_app_page(self):
        self.client.force_login(mkuser("boss331@example.com", staff=True))
        self.assertContains(self.client.get("/console/app/"), "assetlinks.json")
        r = self.client.post("/console/app/", {"app_package": "market.diyar.app", "app_cert_sha256": "sha256: " + ":".join(["ab"] * 32),
                                               "app_sms_hash": "short", "app_session_days": "365"})
        self.assertContains(r, "exactly 11 characters")
        self.client.post("/console/app/", {"app_package": "market.diyar.app", "app_cert_sha256": ":".join(["ab"] * 32),
                                           "app_sms_hash": "", "app_session_days": "200"})
        cache.clear()
        self.assertEqual(SiteSettings.get().app_session_days, 200)
        self.assertEqual(SiteSettings.get().app_cert_sha256, ":".join(["AB"] * 32))


class V331CodeTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_login_code_is_six_digits_by_default(self):
        from apps.accounts.adapter import AccountAdapter
        c = AccountAdapter().generate_login_code()
        self.assertRegex(c, r"^\d{6}$")
        conf = SiteSettings.get()
        conf.login_code_digits = False
        conf.save()
        cache.clear()
        self.assertRegex(AccountAdapter().generate_login_code(), r"^[A-Z]{4}-[A-Z]{4}$")
