from django import forms
from django.utils.translation import gettext_lazy as _

from .models import WantedRequest

CONSENT = _("I agree that Diyar.market keeps these details and shows my request (without my phone or email) to sellers, "
            "and contacts me about it, under Egypt's Personal Data Protection Law 151/2020. I can ask for them to be deleted at any time.")


class WantedForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))  # honeypot
    consent = forms.BooleanField(label=CONSENT, required=True)

    class Meta:
        model = WantedRequest
        fields = ["kind", "type", "region", "area", "budget", "bedrooms", "ready_only", "notes", "name", "phone", "email", "consent"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3}), "budget": forms.NumberInput(attrs={"min": 0, "step": 10000}),
                   "bedrooms": forms.NumberInput(attrs={"min": 0, "max": 10})}

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise forms.ValidationError("bot")
        return ""

    def clean(self):
        c = super().clean()
        if c.get("kind") in ("valuation", "finance", "sell_help", "legal") and not c.get("phone"):
            self.add_error("phone", _("Please give a phone number so we can call you back."))
        return c
