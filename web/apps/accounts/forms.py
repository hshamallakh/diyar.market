from django import forms
from django.utils.translation import gettext_lazy as _

from .models import User


class _Styled:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if not isinstance(f.widget, (forms.CheckboxInput, forms.RadioSelect)):
                f.widget.attrs.setdefault("class", "inp")


class ProfileForm(_Styled, forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "phone", "whatsapp", "country", "city", "address", "contact_email", "show_phone_on_listings",
                  "account_type", "company_name", "licence_number", "coverage_areas", "show_in_directory"]
        widgets = {"address": forms.Textarea(attrs={"rows": 2})}


class PreferencesForm(_Styled, forms.ModelForm):
    class Meta:
        model = User
        fields = ["language", "theme", "home_currency", "currency", "show_fx", "gbp_rate"]

    def clean(self):
        c = super().clean()
        if not c.get("show_fx") and c.get("currency") not in ("EGP", c.get("home_currency")):
            # without "other currencies" you see one currency: E£ or your main currency
            c["currency"] = c.get("home_currency") or "EGP"
        return c


class NotificationsForm(_Styled, forms.ModelForm):
    class Meta:
        model = User
        fields = ["reminders_enabled", "remind_by_email", "remind_by_sms", "reminder_days", "overdue_reminders"]

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["reminder_days"].label = _("default: remind me this many days before")


SECOND_STEP = [("email", _("Email me a code")), ("sms", _("Text me a code (SMS)")), ("off", _("Password only (not recommended)"))]


class SecurityForm(_Styled, forms.Form):
    second_step = forms.ChoiceField(label=_("After my password"), choices=SECOND_STEP, widget=forms.RadioSelect)

    def __init__(self, *a, user=None, sms_ready=False, **k):
        self.user = user
        super().__init__(*a, initial={"second_step": "sms" if user.sms_2fa else "email" if user.email_2fa else "off"}, **k)
        if not sms_ready:
            self.fields["second_step"].choices = [c for c in SECOND_STEP if c[0] != "sms"]

    def clean_second_step(self):
        v = self.cleaned_data["second_step"]
        if v == "sms" and not self.user.phone_is_verified:
            raise forms.ValidationError(_("Verify your mobile number first (below)."))
        return v

    def save(self):
        v = self.cleaned_data["second_step"]
        self.user.sms_2fa, self.user.email_2fa = v == "sms", v == "email"
        self.user.save(update_fields=["sms_2fa", "email_2fa"])


class ImportForm(_Styled, forms.Form):
    file = forms.FileField(label=_("Export file (.json or .zip)"))
    replace = forms.BooleanField(label=_("Delete my current properties first"), required=False)


class DeleteAccountForm(_Styled, forms.Form):
    confirm = forms.CharField(label=_("Type DELETE to confirm"))
