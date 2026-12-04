from django import forms
from django.forms import inlineformset_factory
from django.utils.translation import gettext_lazy as _

from .models import DOCUMENT_TYPES, LEVELS, PAYMENT_TYPES, BankAccount, Contact, Payment, Property, Reminder, Unit
from .models import FACILITIES, UTILITIES  # noqa: E402,F811

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")


class StyledMixin:
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            w = f.widget
            if isinstance(w, (forms.CheckboxInput,)):
                continue
            w.attrs.setdefault("class", "inp")


class OverviewForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["name", "development", "developer", "developer_website", "contract_value", "contract_date", "finishing", "construction",
                  "delivery_date", "delivery_note", "view", "lifts", "building_floors", "year_built", "furnishing", "facing", "street_width",
                  "club", "club_notes", "parking", "parking_notes", "facilities", "utilities", "amenities", "notes"]
        widgets = {"delivery_date": DATE, "contract_date": DATE, "notes": forms.Textarea(attrs={"rows": 3})}

    facilities = forms.MultipleChoiceField(label=_("What the building or compound offers"), required=False,
                                           choices=[(x, _(x)) for x in FACILITIES], widget=forms.CheckboxSelectMultiple)
    utilities = forms.MultipleChoiceField(label=_("Connected services"), required=False,
                                          choices=[(x, _(x)) for x in UTILITIES], widget=forms.CheckboxSelectMultiple)


class PurchaseForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["owner_name", "owner_status", "owner_notes", "purchase_type", "original_price", "over_amount",
                  "buyer_name", "buyer_phones", "buyer_email", "buyer_notes", "broker_used", "broker_name", "broker_company",
                  "broker_phones", "broker_email", "broker_pct", "broker_amount", "broker_notes",
                  "title_type", "mortgaged", "mortgage_note", "disputes", "legal_notes", "bound_north", "bound_east", "bound_south", "bound_west"]
        widgets = {"legal_notes": forms.Textarea(attrs={"rows": 3})}


class LocationForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["address", "maps", "region", "city"]

    def save(self, commit=True):
        from .utils import parse_coords
        obj = super().save(commit=False)
        c = parse_coords(obj.maps)
        obj.latitude, obj.longitude = (c if c else (None, None))
        if obj.latitude is not None and (not obj.region or not obj.city):
            from apps.core.places import nearest
            city, region = nearest(obj.latitude, obj.longitude)
            obj.city = obj.city or city or ""
            obj.region = obj.region or region or ""
        if commit:
            obj.save()
        return obj


class ListingForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["is_listed", "listing_title", "asking_price", "asking_currency", "listing_description"]
        widgets = {"listing_description": forms.Textarea(attrs={"rows": 6})}


class UnitForm(StyledMixin, forms.ModelForm):
    levels = forms.MultipleChoiceField(label=_("levels"), required=False, choices=[(x, _(x)) for x in LEVELS],
                                       widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = Unit
        fields = ["label", "unit_type", "villa_kind", "building", "floor", "flat", "plot", "levels", "land_area", "bedrooms", "bathrooms",
                  "size", "garden", "garden_area", "roof_area", "private_pool", "market_value", "residential", "primary_residence"]


UnitFormSet = inlineformset_factory(Property, Unit, form=UnitForm, extra=0, can_delete=True, min_num=1, validate_min=True)


class ContactForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Contact
        fields = ["name", "job", "company", "phones", "whatsapp", "email", "notes", "is_main"]


ContactFormSet = inlineformset_factory(Property, Contact, form=ContactForm, extra=0, can_delete=True)


class ReminderSettingsForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["remind_payments", "remind_maintenance", "remind_tax", "remind_days"]


class ReminderForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Reminder
        fields = ["title", "due_date", "repeat", "amount", "days_before", "notes", "active"]
        widgets = {"due_date": DATE}


ReminderFormSet = inlineformset_factory(Property, Reminder, form=ReminderForm, extra=0, can_delete=True)


def type_choices(user, extra=None):
    names = PAYMENT_TYPES + [t for t in (user.custom_payment_types or []) if t not in PAYMENT_TYPES]
    if extra and extra not in names:
        names.append(extra)
    return [(n, _(n)) for n in names]


def doc_type_choices(user):
    names = DOCUMENT_TYPES + [t for t in (user.custom_document_types or []) if t not in DOCUMENT_TYPES]
    return [(n, _(n)) for n in names]


class AmountField(forms.CharField):
    """Accepts 2,352,700 / 2352700.00 / Arabic digits."""
    def to_python(self, value):
        from .utils import parse_amount
        value = super().to_python(value)
        if value in ("", None):
            return None
        v = parse_amount(value)
        if v is None:
            raise forms.ValidationError(_("Enter an amount, e.g. 298,775"))
        return v


class PlanRowForm(StyledMixin, forms.ModelForm):
    paid = forms.BooleanField(required=False, label=_("Paid"))
    amount_due = AmountField(label=_("Amount (E£)"), widget=forms.TextInput(attrs={"inputmode": "decimal"}))

    class Meta:
        model = Payment
        fields = ["due_date", "payment_type", "label", "amount_due", "paid_date"]
        widgets = {"due_date": DATE, "paid_date": DATE}

    def __init__(self, *a, user=None, **k):
        super().__init__(*a, **k)
        self.fields["payment_type"] = forms.ChoiceField(label=_("type"), choices=type_choices(user, self.instance.payment_type),
                                                        widget=forms.Select(attrs={"class": "inp"}))
        self.fields["paid"].initial = self.instance.pk and self.instance.status == "paid"
        if self.instance.pk and self.instance.amount_due is not None:
            self.initial["amount_due"] = f"{self.instance.amount_due:,.2f}".rstrip("0").rstrip(".")

    def save(self, commit=True):
        obj = super().save(commit=False)
        if self.cleaned_data.get("paid"):
            if obj.status != "paid":
                obj.mark_paid()
        elif self.has_changed() and "paid" in self.changed_data:
            obj.amount_paid, obj.paid_date, obj.gbp_paid = None, None, None
        elif obj.paid_date and not obj.amount_paid:
            obj.amount_paid = obj.amount_due
        if commit:
            obj.save()
        return obj


PlanFormSet = inlineformset_factory(Property, Payment, form=PlanRowForm, extra=0, can_delete=True)


class PaymentForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Payment
        fields = ["property", "payment_type", "label", "due_date", "amount_due", "paid_date", "amount_paid", "gbp_paid",
                  "method", "account", "via", "reference", "notes"]
        widgets = {"due_date": DATE, "paid_date": DATE, "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *a, user=None, **k):
        super().__init__(*a, **k)
        self.fields["property"].queryset = Property.objects.filter(owner=user)
        self.fields["account"].queryset = BankAccount.objects.filter(owner=user)
        self.fields["payment_type"] = forms.ChoiceField(label=_("type"), choices=type_choices(user, self.instance.payment_type),
                                                        widget=forms.Select(attrs={"class": "inp"}))
        self.user = user
        cur = (self.instance.paid_currency if self.instance.gbp_paid else "") or user.home_currency
        if user.home_currency == "EGP" and not self.instance.gbp_paid:
            del self.fields["gbp_paid"]
        else:
            from apps.core.rates import SYMBOLS
            self.fields["gbp_paid"].label = _("Actual cost in %(c)s (what left your account)") % {"c": SYMBOLS.get(cur, cur).strip()}
        self._cur = cur

    def save(self, commit=True):
        obj = super().save(commit=False)
        if "gbp_paid" in self.changed_data:
            obj.paid_currency = self.user.home_currency if obj.gbp_paid else ""
        if commit:
            obj.save()
        return obj


FREQ = [("1", _("Monthly")), ("3", _("Quarterly")), ("6", _("Every 6 months")), ("12", _("Yearly")), ("0", _("One-off (single payment)"))]


class GenerateForm(StyledMixin, forms.Form):
    payment_type = forms.ChoiceField(label=_("Type"))
    frequency = forms.ChoiceField(label=_("Frequency"), choices=FREQ, initial="3")
    first_due = forms.DateField(label=_("First due date"), widget=DATE)
    count = forms.IntegerField(label=_("Number of payments"), min_value=1, max_value=360, initial=1)
    amount = forms.DecimalField(label=_("Amount each (E£)"), min_value=0, max_digits=14, decimal_places=2)
    mark_past_paid = forms.BooleanField(label=_("Mark dates up to today as paid"), required=False, initial=True)

    def __init__(self, *a, user=None, **k):
        super().__init__(*a, **k)
        self.fields["payment_type"].choices = type_choices(user)


IMPORT_MODES = [("all", _("Replace the whole current plan")), ("unpaid", _("Replace only unpaid payments")), ("append", _("Add to the current plan"))]


class ImportPlanForm(StyledMixin, forms.Form):
    file = forms.FileField(label=_("File (.xlsx, .csv)"), required=False)
    pasted = forms.CharField(label=_("…or paste rows from Excel"), required=False, widget=forms.Textarea(attrs={"rows": 4, "placeholder": "01/01/2027\t298,775\tQ1 2027"}))
    mode = forms.ChoiceField(label=_("When applied"), choices=IMPORT_MODES, initial="all")


class UploadForm(StyledMixin, forms.Form):
    doc_type = forms.ChoiceField(label=_("Document type"))
    new_type = forms.CharField(label=_("…or a new document type"), required=False, max_length=80)
    unit = forms.ModelChoiceField(label=_("Unit"), queryset=Unit.objects.none(), required=False, empty_label=_("Whole property"))

    def __init__(self, *a, user=None, prop=None, **k):
        super().__init__(*a, **k)
        self.fields["doc_type"].choices = doc_type_choices(user)
        self.fields["unit"].queryset = prop.units.all() if prop else Unit.objects.none()


class CopyForm(forms.Form):
    SECTIONS = [("devsite", _("Developer & website")), ("finishing", _("Finishing")), ("construction", _("Construction & delivery date")),
                ("options", _("Included options (club, parking, features)")), ("location", _("Location")), ("contacts", _("Contacts")),
                ("purchase", _("Purchase type & broker")), ("ownership", _("Current ownership")), ("notes", _("Notes")),
                ("unitspec", _("Unit specs (type, bedrooms, bathrooms, size, garden, levels)")),
                ("photos", _("Photos — with their descriptions and the main picture")),
                ("docs", _("Documents — contracts, plans, brochures, videos (not payment receipts)")),
                ("plan", _("Payment plan — replaces the target's whole plan (copied as unpaid)"))]
    targets = forms.ModelMultipleChoiceField(queryset=Property.objects.none(), widget=forms.CheckboxSelectMultiple, label=_("Copy to"))
    sections = forms.MultipleChoiceField(choices=SECTIONS, widget=forms.CheckboxSelectMultiple, label=_("What to copy"),
                                         initial=["devsite", "finishing", "construction", "options", "location", "contacts", "photos"])
    targets_required = False

    def __init__(self, *a, user=None, source=None, **k):
        super().__init__(*a, **k)
        self.fields["targets"].queryset = Property.objects.filter(owner=user).exclude(pk=source.pk)
        self.fields["targets"].required = False
        self.fields["new_name"] = forms.CharField(label=_("…or make a new property as a copy, named"), required=False, max_length=150,
                                                  widget=forms.TextInput(attrs={"class": "inp", "placeholder": _("e.g. %(n)s (copy)") % {"n": source.name}}))

    def clean(self):
        c = super().clean()
        if not c.get("targets") and not (c.get("new_name") or "").strip():
            raise forms.ValidationError(_("Choose at least one property to copy to, or type a name for a new one."))
        return c


# ---------------------------------------------------------------- "Add a property": the questions follow the kind of property
KINDS = [("Apartment", _("Apartment")), ("Duplex", _("Duplex")), ("Penthouse", _("Penthouse")), ("Studio", _("Studio")),
         ("Chalet", _("Chalet")), ("Villa", _("Villa")), ("Twin house", _("Twin house")), ("Townhouse", _("Townhouse")),
         ("Office", _("Office")), ("Shop", _("Shop")), ("Clinic", _("Clinic")), ("Land", _("Land")), ("Other", _("Other"))]


class NewUnitForm(StyledMixin, forms.ModelForm):
    """The first unit, asked together with the property — only the questions that fit the chosen kind are shown."""
    unit_type = forms.ChoiceField(label=_("What kind of property is it?"), choices=KINDS, widget=forms.RadioSelect, initial="Apartment")
    levels = forms.MultipleChoiceField(label=_("floors / levels"), required=False, choices=[(x, _(x)) for x in LEVELS],
                                       widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = Unit
        fields = ["unit_type", "villa_kind", "building", "floor", "flat", "plot", "land_area", "levels", "bedrooms", "bathrooms",
                  "size", "garden_area", "roof_area", "private_pool"]
        labels = {"size": _("size / built-up area (m²)"), "floor": _("floor number"), "land_area": _("plot / land area (m²)")}

    def clean(self):
        c = super().clean()
        from .models import APARTMENT_TYPES, COMMERCIAL_TYPES, HOUSE_TYPES
        k = c.get("unit_type")
        # forget answers to questions that don't apply to this kind (e.g. a floor number for a villa)
        drop = set()
        if k in HOUSE_TYPES:
            drop |= {"building", "floor", "flat"}
        if k not in HOUSE_TYPES:
            drop |= {"villa_kind", "plot", "levels", "private_pool"}
        if k in COMMERCIAL_TYPES:
            drop |= {"bedrooms", "garden_area", "roof_area"}
        if k == "Land":
            drop |= {"bedrooms", "bathrooms", "size", "garden_area", "roof_area", "building", "floor", "flat"}
        if k not in APARTMENT_TYPES and k not in HOUSE_TYPES:
            drop |= {"roof_area"} if k != "Other" else set()
        for f in drop:
            c[f] = [] if f == "levels" else (False if f == "private_pool" else (None if f in ("bedrooms", "bathrooms", "size", "land_area", "garden_area", "roof_area") else ""))
        return c


class NewPropertyForm(StyledMixin, forms.ModelForm):
    class Meta:
        model = Property
        fields = ["name", "development", "developer", "contract_value", "contract_date", "construction", "delivery_date", "finishing",
                  "view", "building_floors", "lifts"]
        widgets = {"delivery_date": DATE, "contract_date": DATE}
        labels = {"building_floors": _("floors in the building"), "lifts": _("lifts in the building")}
