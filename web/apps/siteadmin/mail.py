"""Email backend that reads its configuration from Site settings at send time.

Modes: env (the EMAIL_* variables in .env), smtp (settings typed in the console),
graph (Microsoft 365 via the Graph API with an app registration — no passwords, works after
Microsoft switches off basic SMTP authentication), off (write to the log).
"""
import json
import logging
import time
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend
from django.core.mail.backends.console import EmailBackend as ConsoleBackend
from django.core.mail.backends.smtp import EmailBackend as SMTPBackend
from django.utils.module_loading import import_string

log = logging.getLogger(__name__)
_token = {"value": None, "exp": 0, "key": None}


def from_address():
    from .models import SiteSettings
    s = SiteSettings.get()
    return s.email_from or settings.DEFAULT_FROM_EMAIL


def _graph_token(s):
    key = (s.graph_tenant, s.graph_client_id)
    if _token["value"] and _token["key"] == key and _token["exp"] > time.time() + 60:
        return _token["value"]
    data = urllib.parse.urlencode({"client_id": s.graph_client_id, "client_secret": s.graph_secret,
                                   "scope": "https://graph.microsoft.com/.default", "grant_type": "client_credentials"}).encode()
    url = f"https://login.microsoftonline.com/{s.graph_tenant}/oauth2/v2.0/token"
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=20) as r:
        j = json.loads(r.read())
    _token.update(value=j["access_token"], exp=time.time() + int(j.get("expires_in", 3600)), key=key)
    return _token["value"]


class GraphBackend(BaseEmailBackend):
    def __init__(self, conf, **kw):
        super().__init__(**kw)
        self.conf = conf

    def send_messages(self, messages):
        n = 0
        for m in messages:
            html = next((c for c, t in getattr(m, "alternatives", []) if t == "text/html"), None)
            body = {"contentType": "HTML", "content": html} if html else {"contentType": "Text", "content": m.body}
            payload = {"message": {"subject": m.subject, "body": body,
                                   "toRecipients": [{"emailAddress": {"address": a}} for a in m.to],
                                   "ccRecipients": [{"emailAddress": {"address": a}} for a in m.cc],
                                   "bccRecipients": [{"emailAddress": {"address": a}} for a in m.bcc],
                                   "replyTo": [{"emailAddress": {"address": a}} for a in m.reply_to]},
                       "saveToSentItems": False}
            sender = self.conf.graph_sender
            req = urllib.request.Request(f"https://graph.microsoft.com/v1.0/users/{urllib.parse.quote(sender)}/sendMail",
                                         data=json.dumps(payload).encode(), method="POST",
                                         headers={"Authorization": "Bearer " + _graph_token(self.conf),
                                                  "Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=30).close()
                n += 1
            except Exception as e:  # noqa: BLE001
                detail = getattr(e, "read", lambda: b"")().decode(errors="ignore")[:400]
                log.error("Graph sendMail failed: %s %s", e, detail)
                if not self.fail_silently:
                    raise RuntimeError(f"Microsoft 365 refused the message: {e} {detail}") from e
        return n


def backend_for(conf, fail_silently=False):
    mode = conf.email_mode
    if mode == "smtp" and conf.smtp_host:
        return SMTPBackend(host=conf.smtp_host, port=conf.smtp_port, username=conf.smtp_user or None,
                           password=conf.smtp_password or None, use_tls=conf.smtp_security == "starttls",
                           use_ssl=conf.smtp_security == "ssl", timeout=20, fail_silently=fail_silently)
    if mode == "graph" and conf.graph_tenant and conf.graph_client_id and conf.graph_sender:
        return GraphBackend(conf, fail_silently=fail_silently)
    if mode == "off":
        return ConsoleBackend(fail_silently=fail_silently)
    return import_string(settings.PMS_ENV_EMAIL_BACKEND)(fail_silently=fail_silently)


class DynamicBackend(BaseEmailBackend):
    def send_messages(self, messages):
        from .models import SiteSettings
        conf = SiteSettings.get()
        frm = conf.email_from
        if frm:
            for m in messages:
                if not m.from_email or m.from_email == settings.DEFAULT_FROM_EMAIL:
                    m.from_email = frm
        from .emailstyle import style
        for m in messages:
            style(m)
        return backend_for(conf, self.fail_silently).send_messages(messages)
