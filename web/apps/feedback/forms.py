from django import forms

from .models import KINDS, STATUSES, Feedback


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["kind", "title", "message"]
        widgets = {"kind": forms.RadioSelect(choices=KINDS), "message": forms.Textarea(attrs={"rows": 5, "class": "inp"}),
                   "title": forms.TextInput(attrs={"class": "inp"})}


class ReplyForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ["status", "reply"]
        widgets = {"status": forms.Select(choices=STATUSES, attrs={"class": "inp"}),
                   "reply": forms.Textarea(attrs={"rows": 3, "class": "inp"})}
