from django import forms
from django.utils.translation import gettext_lazy as _

from apps.properties.models import Property

from .models import SellerVerification


class _Styled:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if not isinstance(f.widget, (forms.CheckboxInput, forms.RadioSelect, forms.ClearableFileInput)):
                f.widget.attrs.setdefault("class", "inp")


class VerificationForm(_Styled, forms.ModelForm):
    agree = forms.BooleanField(label=_("I confirm I am the owner (or legally authorised to sell) and the details are true"))

    class Meta:
        model = SellerVerification
        fields = ["legal_name", "nationality", "id_type", "id_file", "ownership_file"]

    def _checked(self, name):
        from apps.core.security import upload_problem
        f = self.cleaned_data.get(name)
        if f and hasattr(f, "size") and hasattr(f, "content_type"):
            why = upload_problem(f)
            if why:
                raise forms.ValidationError(_("This file cannot be used: %(why)s.") % {"why": why})
        return f

    def clean_id_file(self):
        return self._checked("id_file")

    def clean_ownership_file(self):
        return self._checked("ownership_file")


class PricingForm(_Styled, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["listing_title", "listing_base", "listing_over", "discount_type", "discount_value", "negotiable", "developer_price_now",
                  "listing_description", "listing_notes"]
        widgets = {"listing_description": forms.Textarea(attrs={"rows": 5}), "listing_notes": forms.Textarea(attrs={"rows": 3})}

    def clean(self):
        c = super().clean()
        t, v = c.get("discount_type"), c.get("discount_value")
        if t and not v:
            self.add_error("discount_value", _("Enter the discount."))
        if t == "percent" and v and not (0 < v < 100):
            self.add_error("discount_value", _("A percentage between 0 and 100."))
        if not t:
            c["discount_value"] = None
        if c.get("listing_over") is not None and c["listing_over"] < 0:
            self.add_error("listing_over", _("The Over amount can't be negative."))
        return c
