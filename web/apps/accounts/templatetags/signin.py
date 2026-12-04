from django import template

register = template.Library()


@register.simple_tag
def mfa_kinds(user):
    """Which second factors this user has set up: {'totp', 'recovery_codes', 'webauthn'}."""
    if user is None or not getattr(user, "pk", None):
        return set()
    from allauth.mfa.models import Authenticator
    return set(Authenticator.objects.filter(user=user).values_list("type", flat=True))
