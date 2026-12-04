import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase

from apps.api.models import AppToken

User = get_user_model()


def png():
    import io

    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (8, 8), "red").save(b, "PNG")
    return b.getvalue()


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()
        call_command("seed_demo", email="demo@x.test", password="x", stdout=open("/dev/null", "w"))
        self.owner = User.objects.get(email="demo@x.test")

    def sign_in(self, email):
        from datetime import timedelta

        from django.utils import timezone

        from apps.api.models import AppCode
        AppCode.objects.update(created=timezone.now() - timedelta(minutes=1))
        r = self.client.post("/api/v1/auth/start/", {"email": email}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        r = self.client.post("/api/v1/auth/verify/", {"email": email, "code": code, "device": "Pixel"}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        return r.json()["token"]

    def h(self, tok):
        return {"HTTP_AUTHORIZATION": f"Bearer {tok}"}

    def test_sign_in_new_and_existing(self):
        tok = self.sign_in("new.buyer@example.com")
        u = User.objects.get(email="new.buyer@example.com")
        self.assertFalse(u.has_usable_password())
        me = self.client.get("/api/v1/me/", **self.h(tok)).json()
        self.assertTrue(me["email_verified"])
        self.assertEqual(self.client.get("/api/v1/me/").status_code, 401)
        bad = self.client.post("/api/v1/auth/verify/", {"email": "demo@x.test", "code": "000000"}, content_type="application/json")
        self.assertEqual(bad.status_code, 400)
        tok2 = self.sign_in("demo@x.test")
        self.assertEqual(self.client.get("/api/v1/me/", **self.h(tok2)).json()["properties"], 5)
        self.client.post("/api/v1/auth/logout/", **self.h(tok2))
        self.assertEqual(self.client.get("/api/v1/me/", **self.h(tok2)).status_code, 401)

    def test_password_change_and_suspension_end_tokens(self):
        tok = self.sign_in("demo@x.test")
        self.owner.set_password("new-pass-123")
        self.owner.save()
        self.assertEqual(self.client.get("/api/v1/me/", **self.h(tok)).status_code, 401)
        tok = self.sign_in("demo@x.test")
        User.objects.filter(pk=self.owner.pk).update(is_active=False)
        self.assertEqual(self.client.get("/api/v1/me/", **self.h(tok)).status_code, 401)

    def test_code_expires_after_five_wrong_tries(self):
        self.client.post("/api/v1/auth/start/", {"email": "demo@x.test"}, content_type="application/json")
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        for _ in range(5):
            self.client.post("/api/v1/auth/verify/", {"email": "demo@x.test", "code": "1"}, content_type="application/json")
        r = self.client.post("/api/v1/auth/verify/", {"email": "demo@x.test", "code": code}, content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_listings_detail_save_compare_map(self):
        meta = self.client.get("/api/v1/meta/").json()
        self.assertTrue(meta["sorts"])
        d = self.client.get("/api/v1/listings/?sort=cheap").json()
        self.assertEqual(d["total"], 3)
        lid = d["items"][0]["id"]
        det = self.client.get(f"/api/v1/listings/{lid}/").json()
        self.assertIn("facts", det)
        self.assertIn("value", det)
        tok = self.sign_in("buyer@example.com")
        self.assertTrue(self.client.post(f"/api/v1/listings/{lid}/save/", **self.h(tok)).json()["saved"])
        self.assertEqual(self.client.get("/api/v1/listings/?saved=1", **self.h(tok)).json()["total"], 1)
        ids = ",".join(i["id"] for i in d["items"])
        cmp = self.client.get(f"/api/v1/listings/compare/?ids={ids}").json()
        self.assertEqual(len(cmp["items"]), 3)
        self.assertIn("points", self.client.get("/api/v1/map/").json())

    def test_messages_between_buyer_and_owner(self):
        lid = self.client.get("/api/v1/listings/").json()["items"][0]["id"]
        buyer = self.sign_in("buyer2@example.com")
        th = self.client.post(f"/api/v1/listings/{lid}/message/", **self.h(buyer)).json()["thread"]
        r = self.client.post(f"/api/v1/threads/{th}/", {"body": "Is it still available?"}, content_type="application/json", **self.h(buyer))
        self.assertEqual(r.status_code, 200, r.content)
        owner = self.sign_in("demo@x.test")
        poll = self.client.get("/api/v1/poll/?since=0", **self.h(owner)).json()
        self.assertEqual(poll["unread"], 1)
        self.assertEqual(poll["messages"][0]["body"], "Is it still available?")
        t = self.client.get(f"/api/v1/threads/{th}/", **self.h(owner)).json()
        self.assertEqual(t["role"], "seller")
        self.assertEqual(self.client.get("/api/v1/poll/", **self.h(owner)).json()["unread"], 0)
        r = self.client.post(f"/api/v1/threads/{th}/", {"action": "offer", "price": "1000000", "confirm": True},
                             content_type="application/json", **self.h(buyer))
        self.assertIsNotNone(r.json()["open_offer"])
        stranger = self.sign_in("x3@example.com")
        self.assertEqual(self.client.get(f"/api/v1/threads/{th}/", **self.h(stranger)).status_code, 404)

    def test_owner_dashboard_payments_files(self):
        tok = self.sign_in("demo@x.test")
        d = self.client.get("/api/v1/dashboard/", **self.h(tok)).json()
        self.assertEqual(len(d["properties"]), 5)
        pid = d["properties"][0]["id"]
        p = self.client.get(f"/api/v1/properties/{pid}/", **self.h(tok)).json()
        open_pay = next(x for x in p["payments"] if x["status"] != "paid")
        r = self.client.post(f"/api/v1/payments/{open_pay['id']}/paid/", {}, content_type="application/json", **self.h(tok)).json()
        self.assertEqual(r["status"], "paid")
        up = self.client.post(f"/api/v1/properties/{pid}/photos/", {"files": [SimpleUploadedFile("a.png", png(), "image/png")]}, **self.h(tok))
        self.assertEqual(up.status_code, 200, up.content)
        fid = up.json()["added"][0]["id"]
        self.assertEqual(self.client.get(f"/api/v1/files/{fid}/", **self.h(tok)).status_code, 200)
        other = self.sign_in("nosy@example.com")
        self.assertEqual(self.client.get(f"/api/v1/files/{fid}/", **self.h(other)).status_code, 404)
        self.assertEqual(self.client.get(f"/api/v1/properties/{pid}/", **self.h(other)).status_code, 404)
        bad = self.client.post(f"/api/v1/properties/{pid}/documents/", {"files": [SimpleUploadedFile("x.html", b"<script>", "text/html")]}, **self.h(tok))
        self.assertEqual(bad.status_code, 400)

    def test_web_link_signs_in_once(self):
        tok = self.sign_in("demo@x.test")
        url = self.client.post("/api/v1/auth/web-link/", {"path": "/app/"}, content_type="application/json", **self.h(tok)).json()["url"]
        path = url.split("pm.wf1.com")[-1] if "pm.wf1.com" in url else url[url.index("/api/"):]
        r = self.client.get(path, HTTP_USER_AGENT="Android DiyarApp/2.0.0")
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "/app/")
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.owner.pk)
        self.client.logout()
        self.assertNotEqual(self.client.get(path)["Location"], "/app/")
        bad = self.client.post("/api/v1/auth/web-link/", {"path": "//evil.com"}, content_type="application/json", **self.h(tok))
        self.assertEqual(bad.status_code, 400)

    def test_extras(self):
        r = self.client.get("/api/v1/tax/?mv=2000000&use=res").json()
        self.assertGreater(r["result"]["annual"], 0)
        self.assertIn("developers", self.client.get("/api/v1/guides/").json())
        self.assertIn("solicitors", self.client.get("/api/v1/solicitors/").json())
        r = self.client.post("/api/v1/wanted/", {"kind": "buy", "type": "apartment", "region": "", "name": "Ali", "email": "ali@example.com",
                                                 "consent": True, "notes": "2 beds"}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(len(self.client.get("/api/v1/wanted/").json()["items"]), 1)
        self.assertNotIn("email", self.client.get("/api/v1/wanted/").json()["items"][0])

    def test_totp_members_need_authenticator_code(self):
        from allauth.mfa.models import Authenticator
        from allauth.mfa.totp.internal.auth import TOTP, generate_totp_secret
        secret = generate_totp_secret()
        TOTP.activate(self.owner, secret)
        self.client.post("/api/v1/auth/start/", {"email": "demo@x.test"}, content_type="application/json")
        code = re.search(r"\b(\d{6})\b", mail.outbox[-1].body).group(1)
        r = self.client.post("/api/v1/auth/verify/", {"email": "demo@x.test", "code": code}, content_type="application/json").json()
        self.assertTrue(r.get("need_totp"))
        from allauth.mfa.totp.internal.auth import hotp_value, yield_hotp_counters_from_time
        counter = next(iter(yield_hotp_counters_from_time()))
        t = f"{hotp_value(secret, counter):06d}"
        r = self.client.post("/api/v1/auth/verify/", {"email": "demo@x.test", "code": code, "totp": t}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(AppToken.objects.filter(user=self.owner).exists())
        self.assertTrue(Authenticator.objects.filter(user=self.owner).exists())


class ReviewerTests(TestCase):
    def test_reviewer_fixed_code(self):
        from apps.siteadmin.models import SiteSettings
        cache.clear()
        User.objects.create_user(email="review@example.com", password=None)
        conf = SiteSettings.get()
        conf.app_review_email, conf.app_review_code = "review@example.com", "246810"
        conf.save()
        cache.clear()
        self.client.post("/api/v1/auth/start/", {"email": "review@example.com"}, content_type="application/json")
        self.assertEqual(len(mail.outbox), 0)
        r = self.client.post("/api/v1/auth/verify/", {"email": "review@example.com", "code": "246810"}, content_type="application/json")
        self.assertIn("token", r.json())
