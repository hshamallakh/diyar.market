"""Send SMS through an SMSEagle device (API v2, or v1 for older firmware)."""
import json
import logging
import re
import ssl
import urllib.parse
import urllib.request

log = logging.getLogger(__name__)


class SMSError(Exception):
    pass


def normalise(number):
    """Keep a leading + and digits only; 00 prefix becomes +."""
    n = re.sub(r"[^\d+]", "", number or "")
    if n.startswith("00"):
        n = "+" + n[2:]
    return n


# The GSM 7-bit alphabet (plus its extension table). Anything outside it — Arabic, emoji, curly quotes —
# must be sent as Unicode (UCS-2), otherwise the phone shows "?" or nothing.
GSM = set("@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÑÜ§"
          "¿abcdefghijklmnopqrstuvwxyzäöñüà^{}\\[~]|€")
PLAIN = str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "…": "...", "\u00a0": " ", "·": "-", "→": "->"})


def needs_unicode(text):
    return any(ch not in GSM for ch in text or "")


def prepare(text):
    """(text, unicode?) — typographic punctuation is simplified first, so English messages stay cheap 160-character SMS."""
    t = (text or "").translate(PLAIN)
    return t, needs_unicode(t)


def otp_line(code):
    """Last line that lets Android (Web OTP / SMS Retriever) and iOS (domain-bound codes) offer the code
    and fill it in automatically: "@pm.wf1.com #123456". It must be the very last line, with the site's exact host."""
    from django.conf import settings
    host = urllib.parse.urlparse(getattr(settings, "SITE_URL", "") or "").netloc
    return f"@{host} #{code}" if host and code else ""


def send(number, text, conf=None, otp=None):
    from .models import SiteSettings
    conf = conf or SiteSettings.get()
    if not conf.sms_ready:
        raise SMSError("SMS is not set up (Site admin → SMS).")
    number = normalise(number)
    if len(number.lstrip("+")) < 7:
        raise SMSError("Invalid phone number.")
    if conf.sms_sender_note:
        text = f"{text}\n- {conf.sms_sender_note}"
    if otp:
        line = otp_line(otp)
        app_hash = (getattr(conf, "app_sms_hash", "") or "").strip()
        tail = "\n".join(x for x in (app_hash, line) if x)   # app hash (Android SMS Retriever), then the Web OTP line last
        if tail:
            text = f"{text}\n\n{tail}"
    text, uni = prepare(text)
    base = conf.sms_url.rstrip("/")
    if not base.startswith("http"):
        base = "https://" + base
    ctx = None if conf.sms_verify_tls else ssl._create_unverified_context()  # noqa: S323 (LAN device, self-signed)
    try:
        if conf.sms_api == "v1":
            params = {"access_token": conf.sms_token, "to": number, "message": text}
            if uni:
                params["unicode"] = 1                     # SMSEagle API v1: send as Unicode (Arabic)
            q = urllib.parse.urlencode(params)
            with urllib.request.urlopen(f"{base}/http_api/send_sms?{q}", timeout=20, context=ctx) as r:
                body = r.read().decode(errors="ignore")
            if not body.strip().upper().startswith("OK"):
                raise SMSError(body[:200])
            return body.strip()
        req = urllib.request.Request(f"{base}/api/v2/messages/sms", method="POST",
                                     data=json.dumps({"to": [number], "text": text, "encoding": "unicode" if uni else "standard"},
                                                     ensure_ascii=False).encode("utf-8"),
                                     headers={"access-token": conf.sms_token, "Content-Type": "application/json; charset=utf-8"})
        with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
            body = r.read().decode(errors="ignore")
        return body[:300]
    except SMSError:
        raise
    except Exception as e:  # noqa: BLE001
        detail = getattr(e, "read", lambda: b"")().decode(errors="ignore")[:300]
        log.error("SMSEagle send failed: %s %s", e, detail)
        raise SMSError(f"{e} {detail}".strip()) from e
