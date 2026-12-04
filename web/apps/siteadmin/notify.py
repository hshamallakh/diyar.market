"""Small helpers to email admins and members.

Every email goes out in the language the *recipient* chose (English or Arabic), not the language of the person
whose action triggered it. Pass the subject as a function that returns (subject, body): it is run once per
recipient inside that person's language. Plain strings still work for text that needs no translation.
"""
from django.conf import settings
from django.core.mail import send_mail
from django.utils import translation


def lang_of(who):
    """The language for a user object or an email address (members' own choice; otherwise the site default)."""
    lang = getattr(who, "language", None)
    if lang is None and isinstance(who, str) and who:
        from apps.accounts.models import User
        lang = User.objects.filter(email__iexact=who).values_list("language", flat=True).first()
    return lang if lang in dict(settings.LANGUAGES) else settings.LANGUAGE_CODE


def invite_lang(address, inviter):
    """Someone invited by email: their own language if they have an account, otherwise the inviter's."""
    from apps.accounts.models import User
    return lang_of(address) if User.objects.filter(email__iexact=address).exists() else lang_of(inviter)


def _text(lang, subject, body):
    with translation.override(lang):
        if callable(subject):
            subject, body = subject()
        return str(subject), str(body or "")


def _send(address, lang, subject, body, path):
    s, b = _text(lang, subject, body)
    send_mail(s, f"{b}\n\n{settings.SITE_URL}{path}" if path else b, None, [address], fail_silently=True)


def admins():
    from apps.accounts.models import User

    from .models import SiteSettings
    conf = SiteSettings.get()
    return [conf.support_email] if conf.support_email else list(
        User.objects.filter(is_staff=True, is_active=True).values_list("email", flat=True))


def to_admins(subject, body="", path=""):
    for a in admins():
        _send(a, lang_of(a), subject, body, path)


def to_user(user, subject, body="", path=""):
    _send(user.email, lang_of(user), subject, body, path)


def to_email(address, subject, body="", path="", lang=None):
    _send(address, lang or lang_of(address), subject, body, path)
