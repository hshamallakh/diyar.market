from datetime import date

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.core.management.base import BaseCommand
from django.template.loader import render_to_string
from django.utils import translation

from apps.accounts.models import User
from apps.core import rates
from apps.notifications import engine
from apps.siteadmin import sms
from apps.siteadmin.models import SiteSettings


def amount_text(user, egp):
    if egp is None:
        return ""
    s = rates.fmt(egp, "EGP")
    if user.currency != "EGP":
        s = rates.fmt(egp / rates.egp_per(user.currency, user), user.currency) + (f" ({s})" if user.show_fx else "")
    return s


class Command(BaseCommand):
    help = "Send each user their due reminders (payments, maintenance, property tax, own reminders) by email and/or SMS."

    def _copy_to_viewers(self, owner, soon, over, conf):
        """Send the same reminder (their properties only) to people a property is shared with, when the owner ticked 'reminders'."""
        from types import SimpleNamespace

        from apps.properties.models import PropertyShare
        from apps.siteadmin.emailstyle import shell
        ids = {i["prop"].pk for i in soon + over}
        per = {}
        for sh in PropertyShare.objects.filter(property_id__in=ids, notify=True):
            per.setdefault(sh.email, {"name": sh.name, "ids": set()})["ids"].add(sh.property_id)
        n = 0
        for email, v in per.items():
            ctx = {"user": SimpleNamespace(display_name=v["name"] or email.split("@")[0]), "site": settings.SITE_URL, "app": conf.site_name,
                   "soon": [i for i in soon if i["prop"].pk in v["ids"]], "over": [i for i in over if i["prop"].pk in v["ids"]]}
            try:
                with translation.override(owner.language or "en"):
                    subject = render_to_string("emails/reminder_subject.txt", ctx).strip()
                    msg = EmailMultiAlternatives(subject, render_to_string("emails/reminder.txt", ctx), None, [email])
                    msg.attach_alternative(shell(subject, render_to_string("emails/reminder.html", ctx), site_name=conf.site_name,
                                                 rtl=(owner.language or "en") == "ar", preheader=subject), "text/html")
                msg.send()
                n += 1
            except Exception as e:  # noqa: BLE001
                self.stderr.write(f"{email}: shared reminder failed: {e}")
        return n

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Only list what would be sent.")
        parser.add_argument("--user", help="Only this email address.")

    def handle(self, *args, dry_run=False, user=None, **opts):
        today = date.today()
        conf = SiteSettings.get()
        users = User.objects.filter(is_active=True, reminders_enabled=True)
        if user:
            users = users.filter(email__iexact=user)
        n_mail = n_sms = 0
        for u in users:
            res = engine.collect(u, today)
            soon, over = res["soon"], res["over"]
            if not soon and not over:
                continue
            for it in soon + over:
                it["amount_text"] = amount_text(u, it["amount"])
            with translation.override(u.language or "en"):
                ctx = {"user": u, "soon": soon, "over": over, "site": settings.SITE_URL, "app": conf.site_name}
                subject = render_to_string("emails/reminder_subject.txt", ctx).strip()
                text = render_to_string("emails/reminder.txt", ctx)
                from apps.siteadmin.emailstyle import shell
                html = shell(subject, render_to_string("emails/reminder.html", ctx), site_name=conf.site_name,
                             rtl=(u.language or "en") == "ar", preheader=subject)
                sms_text = render_to_string("emails/reminder_sms.txt", ctx).strip()
            by_mail = u.remind_by_email
            by_sms = u.remind_by_sms and conf.sms_ready and u.phone_is_verified
            if dry_run:
                self.stdout.write(f"[preview] {u.email}: {subject}" + (" [email]" if by_mail else "") + (" [sms]" if by_sms else ""))
                for it in over + soon:
                    self.stdout.write(f"    {it['date']:%d %b %Y}  {it['kind']:<11} {it['prop'].display_name} · {it['title']}  {it['amount_text']}")
                continue
            sent = False
            if by_mail:
                try:
                    msg = EmailMultiAlternatives(subject, text, None, [u.email])
                    msg.attach_alternative(html, "text/html")
                    msg.send()
                    n_mail += 1
                    sent = True
                except Exception as e:  # noqa: BLE001
                    self.stderr.write(f"{u.email}: email failed: {e}")
            if by_sms:
                try:
                    sms.send(u.phone, sms_text, conf)
                    n_sms += 1
                    sent = True
                except sms.SMSError as e:
                    self.stderr.write(f"{u.email}: SMS failed: {e}")
            if sent and by_mail:
                n_mail += self._copy_to_viewers(u, soon, over, conf)
            if sent:
                engine.mark_sent(soon + over, today)
        self.stdout.write(self.style.SUCCESS(f"Reminders sent: {n_mail} email(s), {n_sms} SMS."))
