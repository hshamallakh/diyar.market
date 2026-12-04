"""One look for every email the site sends.

Plain-text emails (sign-in codes, confirmations, feedback replies, admin notices…) are given a designed
HTML version automatically by the mail backend; the plain text stays as the fallback. Colours are fixed
(email apps ignore site themes) and everything is inline, table-based markup so it works in Outlook/Gmail.
"""
import re

from django.conf import settings
from django.utils.html import escape

NIGHT, PAPER, GOLD, INK, MUTED, LINE = "#0F2B2D", "#FAF7F2", "#D9774A", "#173436", "#6B665F", "#E3DCCF"
FONT = "'Segoe UI',Tahoma,Arial,sans-serif"
URL = re.compile(r"https?://[^\s<>\"']+")
CODE = re.compile(r"^[A-Z0-9]{3,5}(?:[- ]?[A-Z0-9]{3,5})?$")
DROP = re.compile(r"^(thank you for using .*|hello from .*)$", re.I)


def _button(url, label):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin:22px 0 6px"><tr><td style="background:{GOLD};border-radius:12px">'
            f'<a href="{escape(url)}" style="display:inline-block;padding:13px 28px;font-family:{FONT};font-size:15px;font-weight:600;color:#ffffff;text-decoration:none">{escape(label)} &rarr;</a>'
            f'</td></tr></table>')


def _code(code):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" width="100%" style="margin:20px 0"><tr><td align="center" dir="ltr" '
            f'style="background:{PAPER};border:1px dashed {GOLD};border-radius:14px;padding:18px 12px;font-family:Consolas,Menlo,monospace;'
            f'font-size:32px;font-weight:700;letter-spacing:6px;color:{INK};-webkit-user-select:all;user-select:all">{escape(code)}</td></tr></table>')


def shell(title, inner, site_name=None, rtl=False, preheader=""):
    """The frame every email shares: dark band with the site name, white card, quiet footer."""
    site_name = site_name or _site_name()
    d, align = ("rtl", "right") if rtl else ("ltr", "left")
    site = getattr(settings, "SITE_URL", "")
    host = site.split("//")[-1].strip("/")
    return f'''<!doctype html><html dir="{d}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light"><title>{escape(title)}</title></head>
<body style="margin:0;padding:0;background:{PAPER}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAPER}"><tr><td align="center" style="padding:28px 12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:580px" dir="{d}">
<tr><td style="background:{NIGHT};border-radius:18px 18px 0 0;padding:20px 28px;font-family:{FONT}" align="{align}">
  <span style="display:inline-block;width:10px;height:10px;background:{GOLD};transform:rotate(45deg);margin:0 4px 1px"></span>
  <a href="{escape(site)}" style="color:#ffffff;text-decoration:none;font-size:17px;font-weight:600;letter-spacing:.2px">&nbsp;{escape(site_name)}</a></td></tr>
<tr><td style="background:#ffffff;border:1px solid {LINE};border-top:0;border-radius:0 0 18px 18px;padding:30px 28px 28px;font-family:{FONT};color:{INK};font-size:15px;line-height:1.65" align="{align}">
  <div style="width:34px;height:2px;background:{GOLD};margin:0 0 14px;font-size:0;line-height:0">&nbsp;</div>
  <h1 style="margin:0 0 14px;font-size:22px;line-height:1.3;font-weight:700;color:{INK}">{escape(title)}</h1>
  {inner}
</td></tr>
<tr><td align="center" style="padding:18px 20px 0;font-family:{FONT};font-size:12px;line-height:1.6;color:{MUTED}">
  {escape(site_name)}{' &middot; <a href="' + escape(site) + '" style="color:' + MUTED + '">' + escape(host) + '</a>' if host else ''}</td></tr>
</table></td></tr></table></body></html>'''


def _site_name():
    try:
        from .models import SiteSettings
        return SiteSettings.get().site_name
    except Exception:  # noqa: BLE001
        return "Diyar.market"


def from_text(subject, text):
    """A designed HTML version of a plain-text email: paragraphs, a big code box, links as buttons."""
    rtl = bool(re.search(r"[؀-ۿ]", (subject or "") + (text or "")))
    parts, para, buttons = [], [], 0

    def flush():
        if para:
            parts.append(f'<p style="margin:0 0 12px">{"<br>".join(para)}</p>')
            para.clear()
    for raw in (text or "").replace("\r", "").split("\n"):
        line = raw.strip()
        if not line:
            flush()
            continue
        if DROP.match(line) or re.fullmatch(r"[\w.-]+\.[a-z]{2,}(:\d+)?", line):
            continue
        if CODE.match(line) and (any(c.isdigit() for c in line) or "-" in line or len(line) >= 6):
            flush()
            parts.append(_code(line))
            continue
        m = URL.fullmatch(line) or (URL.search(line) if line.endswith(tuple(URL.findall(line) or ["\0"])) else None)
        if m:
            url, before = m.group(0), line[:m.start()].strip(" :—-")
            if before:
                para.append(escape(before))
            flush()
            buttons += 1
            parts.append(_button(url, "افتح" if rtl else "Open") if buttons == 1 else
                         f'<p style="margin:0 0 12px"><a href="{escape(url)}" style="color:#B4532A">{escape(url)}</a></p>')
            continue
        para.append(URL.sub(lambda u: f'<a href="{escape(u.group(0))}" style="color:#B4532A">{escape(u.group(0))}</a>', escape(line)))
    flush()
    pre = re.sub(r"\s+", " ", text or "")[:110]
    return shell(subject or _site_name(), "\n".join(parts), rtl=rtl, preheader=pre)


def style(message):
    """Give a plain-text message a designed HTML part (no-op if it already has one)."""
    try:
        if not hasattr(message, "attach_alternative") or any(t == "text/html" for _, t in getattr(message, "alternatives", [])):
            return
        if getattr(message, "content_subtype", "plain") != "plain":
            return
        message.attach_alternative(from_text(message.subject, message.body), "text/html")
    except Exception:  # noqa: BLE001  (never block an email because of its looks)
        pass
