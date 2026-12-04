from django import forms
from django.utils.translation import gettext_lazy as _

from apps.properties.models import Property

from .models import SERVICES, LegalRequest, Review


class _Styled:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if not isinstance(f.widget, (forms.CheckboxInput, forms.RadioSelect, forms.ClearableFileInput)):
                f.widget.attrs.setdefault("class", "inp")


class RequestForm(_Styled, forms.ModelForm):
    class Meta:
        model = LegalRequest
        fields = ["service", "property", "share_documents", "phone", "message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *a, user=None, solicitor=None, listing=None, **k):
        super().__init__(*a, **k)
        self.fields["property"].queryset = Property.objects.filter(owner=user)
        self.fields["property"].required = False
        offered = set(solicitor.services) if solicitor and solicitor.services else {c for c, _l in SERVICES}
        self.fields["service"].choices = [(c, l) for c, l in SERVICES if c in offered]
        self.listing = listing
        if listing:
            del self.fields["property"]
            del self.fields["share_documents"]
            self.fields["service"].initial = "buyer"
        self.fields["phone"].initial = getattr(user, "phone", "")
        self.fields["message"].label = _("What do you need?")

    def clean(self):
        c = super().clean()
        if not self.listing and c.get("service") in ("review", "authenticate") and not c.get("property"):
            self.add_error("property", _("Choose the property whose contract should be checked."))
        return c


class ReviewForm(_Styled, forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "title", "text"]
        widgets = {"rating": forms.RadioSelect, "text": forms.Textarea(attrs={"rows": 4})}


class SolicitorUpdateForm(_Styled, forms.ModelForm):
    class Meta:
        model = LegalRequest
        fields = ["status", "quote", "solicitor_note", "report"]
        widgets = {"solicitor_note": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["status"].choices = [c for c in LegalRequest.STATUS if c[0] != "cancelled"]

    def clean_report(self):
        from apps.core.security import upload_problem
        f = self.cleaned_data.get("report")
        if f and hasattr(f, "content_type"):
            why = upload_problem(f)
            if why:
                raise forms.ValidationError(_("This file cannot be used: %(why)s.") % {"why": why})
        return f
