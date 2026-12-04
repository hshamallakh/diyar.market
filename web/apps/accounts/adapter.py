from allauth.account.adapter import DefaultAccountAdapter
from allauth.mfa.utils import is_mfa_enabled


class AccountAdapter(DefaultAccountAdapter):
    def generate_login_code(self):
        """6 digits by default (Site admin → SMS): phones only offer to auto-fill codes that contain digits."""
        from apps.siteadmin.models import SiteSettings
        if SiteSettings.get().login_code_digits:
            from django.utils.crypto import get_random_string
            return get_random_string(6, "0123456789")
        return super().generate_login_code()

    def is_open_for_signup(self, request):
        from apps.siteadmin.models import SiteSettings
        return SiteSettings.get().registration_open

    def is_login_by_code_required(self, login):
        """Email code as a second factor.

        Users who switched on an authenticator app / passkey use that instead;
        everybody else gets an emailed one-time code after their password
        (unless they turned it off in Security settings).
        """
        user = login.user
        if user is None or not getattr(user, "pk", None) or getattr(login, "signup", False):
            # right after sign-up the email-verification code already proves the address
            return False
        if is_mfa_enabled(user):
            return False
        if getattr(user, "sms_2fa", False):
            # chose SMS: texted code instead (see signals.require_sms_code); if texting isn't possible right now
            # (admin switched SMS off, or the number changed), fall back to the emailed code rather than no code
            return not user.sms_login_possible
        return bool(getattr(user, "email_2fa", True))

    def send_mail(self, template_prefix, email, context):
        """Sign-in codes, password resets, address confirmations… in the language the member chose."""
        from django.utils import translation

        from apps.accounts.models import User
        from apps.siteadmin.notify import lang_of
        user = context.get("user")
        if user is not None and getattr(user, "pk", None):
            lang = lang_of(user)
        elif User.objects.filter(email__iexact=email).exists():
            lang = lang_of(email)
        else:
            lang = translation.get_language()          # not a member yet: the language they are using the site in
        with translation.override(lang):
            return super().send_mail(template_prefix, email, context)
