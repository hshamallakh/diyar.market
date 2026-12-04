from django import forms
from django.utils.translation import gettext_lazy as _

from .models import SiteSettings


class _Styled:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            if not isinstance(f.widget, forms.CheckboxInput):
                f.widget.attrs.setdefault("class", "inp")


class _SecretMixin:
    """Password-type fields that keep the saved value when left empty."""
    secrets = {}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for name, attr in self.secrets.items():
            has = bool(getattr(self.instance, attr + "_enc"))
            self.fields[name] = forms.CharField(label=self.fields_labels[name], required=False,
                                                widget=forms.PasswordInput(attrs={"class": "inp", "autocomplete": "new-password",
                                                                                  "placeholder": "•••••••• (saved)" if has else ""}),
                                                help_text=_("Leave empty to keep the saved value.") if has else "")
            self.fields[name + "_clear"] = forms.BooleanField(label=_("Remove the saved value"), required=False) if has else forms.BooleanField(required=False, widget=forms.HiddenInput)

    def save(self, commit=True):
        obj = super().save(commit=False)
        for name, attr in self.secrets.items():
            v = self.cleaned_data.get(name)
            if self.cleaned_data.get(name + "_clear"):
                setattr(obj, attr, "")
            elif v:
                setattr(obj, attr, v)
        if commit:
            obj.save()
        return obj


class GeneralForm(_SecretMixin, _Styled, forms.ModelForm):
    secrets = {"google_key_new": "google_key", "google_browser_key_new": "google_browser_key"}
    fields_labels = {"google_key_new": _("Google API key (Places API — used by the server)"),
                     "google_browser_key_new": _("Google API key for the map (Maps JavaScript API — used in the browser; optional)")}

    class Meta:
        model = SiteSettings
        fields = ["site_name", "support_email", "registration_open", "site_paused", "pause_message", "reminder_hour", "listing_min_completion",
                  "featured_days", "compare_max", "map_provider", "nearby_provider", "overpass_url", "nearby_radius"]
        widgets = {"pause_message": forms.Textarea(attrs={"rows": 3}),
                   "reminder_hour": forms.Select(choices=[(h, f"{h:02d}:00") for h in range(24)])}


class EmailForm(_Styled, _SecretMixin, forms.ModelForm):
    secrets = {"smtp_password_new": "smtp_password", "graph_secret_new": "graph_secret"}
    fields_labels = {"smtp_password_new": _("password"), "graph_secret_new": _("client secret")}

    class Meta:
        model = SiteSettings
        fields = ["email_mode", "email_from", "smtp_host", "smtp_port", "smtp_security", "smtp_user",
                  "graph_tenant", "graph_client_id", "graph_sender"]


class SMSForm(_Styled, _SecretMixin, forms.ModelForm):
    secrets = {"sms_token_new": "sms_token"}
    fields_labels = {"sms_token_new": _("API access token")}

    class Meta:
        model = SiteSettings
        fields = ["sms_enabled", "sms_url", "sms_api", "sms_verify_tls", "sms_sender_note", "login_code_digits"]


class AppForm(_Styled, forms.ModelForm):
    class Meta:
        model = SiteSettings
        fields = ["app_play_url", "app_package", "app_cert_sha256", "app_sms_hash", "app_session_days", "privacy_policy",
                  "app_review_email", "app_review_code"]
        widgets = {"app_cert_sha256": forms.Textarea(attrs={"rows": 3, "dir": "ltr"}), "privacy_policy": forms.Textarea(attrs={"rows": 8})}

    def clean_app_sms_hash(self):
        v = (self.cleaned_data.get("app_sms_hash") or "").strip()
        if v and len(v) != 11:
            raise forms.ValidationError(_("The app hash is exactly 11 characters."))
        return v

    def clean_app_review_code(self):
        v = (self.cleaned_data.get("app_review_code") or "").strip()
        if v and not (v.isdigit() and len(v) == 6):
            raise forms.ValidationError(_("6 digits, please."))
        return v

    def clean_app_cert_sha256(self):
        import re
        out = []
        for ln in (self.cleaned_data.get("app_cert_sha256") or "").splitlines():
            ln = ln.strip().upper().replace("SHA256:", "").strip()
            if not ln:
                continue
            if not re.fullmatch(r"([0-9A-F]{2}:){31}[0-9A-F]{2}", ln):
                raise forms.ValidationError(_("Each line must look like AB:CD:… (32 pairs)."))
            out.append(ln)
        return "\n".join(out)


class AppearanceForm(_SecretMixin, _Styled, forms.ModelForm):
    secrets = {"pexels_key_new": "pexels_key"}
    fields_labels = {"pexels_key_new": _("Pexels API key (free, from pexels.com/api)")}

    class Meta:
        model = SiteSettings
        fields = ["skin", "layout", "font", "font_size", "corners", "facts_style", "hero_title", "show_version", "pexels_query", "pexels_members"]

    home_show = forms.MultipleChoiceField(label=_("Show on the home page"), required=False, choices=SiteSettings.HOME_SECTIONS,
                                          widget=forms.CheckboxSelectMultiple)

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in ("font_size", "facts_style", "show_version", "pexels_members", "pexels_query"):
            self.fields[f].required = False
        self.nav_rows = []
        on = self.instance.nav()
        for key, label in SiteSettings.NAV_ITEMS:
            self.nav_rows.append({"key": key, "label": label, "on": key in on,
                                  "pos": on.index(key) + 1 if key in on else len(SiteSettings.NAV_ITEMS)})
        self.nav_rows.sort(key=lambda r: (not r["on"], r["pos"]))
        hidden = set(self.instance.home_hidden or [])
        self.fields["home_show"].initial = [key for key, _l in SiteSettings.HOME_SECTIONS if key not in hidden]

    def clean_font_size(self):
        return self.cleaned_data.get("font_size") or self.instance.font_size or "large"

    def clean_facts_style(self):
        return self.cleaned_data.get("facts_style") or self.instance.facts_style or "text"

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.data.get("home_form") != "1" and self.instance.pk:       # a partial form (e.g. only the photo key): keep the ticks
            saved = self.instance.__class__.objects.get(pk=self.instance.pk)
            obj.show_version, obj.pexels_members = saved.show_version, saved.pexels_members
            if "pexels_query" not in self.data:
                obj.pexels_query = saved.pexels_query
        if self.data.get("nav_form") == "1":
            rows = []
            for i, (key, _l) in enumerate(SiteSettings.NAV_ITEMS):
                if self.data.get(f"nav_on_{key}"):
                    try:
                        pos = int(self.data.get(f"nav_pos_{key}") or 99)
                    except ValueError:
                        pos = 99
                    rows.append((pos, i, key))
            obj.nav_order = [k for _p, _i, k in sorted(rows)] or list(SiteSettings.NAV_DEFAULT)
        if "home_show" in self.cleaned_data and self.data.get("home_form") == "1":
            shown = set(self.cleaned_data["home_show"])
            obj.home_hidden = [key for key, _l in SiteSettings.HOME_SECTIONS if key not in shown]
        if commit:
            obj.save()
        return obj
        widgets = {"skin": forms.RadioSelect, "layout": forms.RadioSelect}


class CertificateForm(_Styled, forms.ModelForm):
    class Meta:
        from .models import Certificate
        model = Certificate
        fields = ["name", "issuer", "number", "valid_until", "link", "badge"]
        widgets = {"valid_until": forms.DateInput(attrs={"type": "date"})}
