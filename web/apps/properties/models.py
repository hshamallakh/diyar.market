import builtins
import os
import uuid
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils.translation import gettext_lazy as _

ZERO = Decimal(0)

FINISHING = [("", "—"), ("Fully furnished", _("Fully furnished")), ("Fully finished", _("Fully finished")),
             ("Semi-finished", _("Semi-finished")), ("Core & shell", _("Core & shell"))]
VIEWS = [("", "—")] + [(x, _(x)) for x in ("Garden", "Pool", "Lagoon", "Sea", "Golf", "Park", "Landscape", "Open view", "Street", "Nile", "City")]
FACILITIES = ["Lift", "Garage", "24-hour security", "Close to services", "Clubhouse", "Swimming pool", "Gym", "Kids area", "Mosque",
              "Shops & restaurants", "Medical centre", "School nearby", "Beach access", "Central air conditioning", "Smart home", "Solar power",
              "Storage room", "Maid's room", "Gated compound", "Backup generator"]
CONSTRUCTION = [("", "—"), ("Under construction", _("Under construction")), ("Completed", _("Completed"))]
CLUB = [("", "—"), ("Included", _("Included")), ("Optional", _("Optional (paid separately)")), ("Not included", _("Not included"))]
PURCHASE_TYPES = [("", "—"), ("Direct from developer", _("Direct from developer")), ("Resale", _("Resale"))]
OWNERSHIP = [("", "—"), ("Reservation", _("Reservation")), ("Preliminary contract", _("Preliminary contract")),
             ("Final contract", _("Final contract")), ("Registered (Shahr Aqari)", _("Registered (Shahr Aqari)")),
             ("Under transfer / resale", _("Under transfer / resale")), ("Sold", _("Sold"))]
UNIT_TYPES = ["Apartment", "Studio", "1 bedroom", "2 bedrooms", "3 bedrooms", "4 bedrooms", "5+ bedrooms", "Duplex", "Penthouse",
              "Chalet", "Villa", "Twin house", "Townhouse", "Office", "Shop", "Clinic", "Warehouse", "Land", "Whole building", "Other"]
FURNISHING = [("", "—"), ("unfurnished", _("Unfurnished")), ("semi", _("Semi-furnished")), ("furnished", _("Furnished"))]
FACING = [("", "—")] + [(x, _(x)) for x in ("North", "South", "East", "West", "North-east", "North-west", "South-east", "South-west")]
TITLE_TYPES = [("", "—"), ("registered", _("Registered title (Shahr Aqari)")), ("court", _("Court-validated signature (Sehet Tawqee)")),
               ("final", _("Final contract with the developer")), ("preliminary", _("Preliminary contract with the developer")),
               ("poa", _("Power of attorney")), ("other", _("Other"))]
UTILITIES = ["Water", "Electricity", "Natural gas", "Sewage", "Landline / internet", "Fibre internet"]
HOUSE_TYPES = {"Villa", "Twin house", "Townhouse"}
LEVELS = ["Basement", "Ground", "First", "Second", "Third", "Roof"]
VILLA_KINDS = [("", "—"), ("standalone", _("Standalone villa")), ("twin", _("Twin house (semi-detached)")),
               ("town_corner", _("Townhouse — corner")), ("town_middle", _("Townhouse — middle")),
               ("quarter", _("Quarter villa")), ("other", _("Other"))]
# which details make sense for each kind of property (used to show and hide fields)
APARTMENT_TYPES = ["Apartment", "Studio", "1 bedroom", "2 bedrooms", "3 bedrooms", "4 bedrooms", "5+ bedrooms", "Duplex", "Penthouse", "Chalet"]
COMMERCIAL_TYPES = ["Office", "Shop", "Clinic", "Warehouse"]
PAYMENT_TYPES = ["Installment", "Yearly payment", "Deposit", "Down payment", "Maintenance & Services", "Club / Parking",
                 "Fees / Commission", "Property tax", "Other"]
METHODS = [("", "—"), ("Bank transfer", _("Bank transfer")), ("P2B transfer", _("P2B transfer")), ("Cash", _("Cash")),
           ("Cheque", _("Cheque")), ("Other", _("Other"))]
DOCUMENT_TYPES = ["Contract", "Reservation form", "Master plan", "Layout plan", "Floor plan", "Payment receipts",
                  "Handover documents", "Title deed / registration", "Utility documents", "Maintenance documents",
                  "Correspondence", "ID / ownership papers", "Other"]


REGIONS = [("", "—"), ("east_cairo", _("East Cairo (New Cairo, Mostakbal City, Madinaty, Shorouk)")),
           ("new_capital", _("New Administrative Capital")), ("west_cairo", _("West Cairo (Sheikh Zayed, 6th of October)")),
           ("central_cairo", _("Central Cairo & Giza")), ("north_coast", _("North Coast (Sahel, Ras El Hekma, New Alamein)")),
           ("alexandria", _("Alexandria")), ("sokhna", _("Ain Sokhna & Galala")), ("red_sea", _("Red Sea (Hurghada, El Gouna, Sahl Hasheesh)")),
           ("sinai", _("South Sinai (Sharm El Sheikh, Dahab)")), ("delta", _("Delta & Canal (Mansoura, Ismailia, Port Said)")),
           ("upper_egypt", _("Upper Egypt (Luxor, Aswan)"))]


REGION_SHORT = {"east_cairo": _("East Cairo"), "new_capital": _("New Capital"), "west_cairo": _("West Cairo"),
                "central_cairo": _("Central Cairo & Giza"), "north_coast": _("North Coast"), "alexandria": _("Alexandria"),
                "sokhna": _("Ain Sokhna"), "red_sea": _("Red Sea"), "sinai": _("South Sinai"), "delta": _("Delta & Canal"),
                "upper_egypt": _("Upper Egypt")}


class Property(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="properties")
    name = models.CharField(_("name"), max_length=150)
    development = models.CharField(_("development / compound"), max_length=150, blank=True)
    developer = models.CharField(_("developer"), max_length=150, blank=True)
    developer_website = models.CharField(_("developer website"), max_length=250, blank=True)
    contract_value = models.DecimalField(_("full price — contract value (E£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    finishing = models.CharField(_("finishing"), max_length=30, choices=FINISHING, blank=True)
    construction = models.CharField(_("construction status"), max_length=30, choices=CONSTRUCTION, blank=True, default="Under construction")
    delivery_date = models.DateField(_("delivery date"), null=True, blank=True)
    delivery_note = models.CharField(_("delivery note (e.g. Summer 2027)"), max_length=80, blank=True)
    club = models.CharField(_("club membership"), max_length=20, choices=CLUB, blank=True)
    club_notes = models.CharField(_("club details"), max_length=200, blank=True)
    parking = models.PositiveSmallIntegerField(_("allocated parking spaces"), null=True, blank=True)
    parking_notes = models.CharField(_("parking details"), max_length=200, blank=True)
    amenities = models.CharField(_("other features (comma separated)"), max_length=400, blank=True)
    facilities = models.JSONField(_("what the building or compound offers"), default=list, blank=True)
    lifts = models.PositiveSmallIntegerField(_("number of lifts in the building"), null=True, blank=True)
    building_floors = models.PositiveSmallIntegerField(_("number of floors in the building"), null=True, blank=True)
    view = models.CharField(_("view"), max_length=20, choices=VIEWS, blank=True)
    contract_date = models.DateField(_("contract date"), null=True, blank=True)
    year_built = models.PositiveSmallIntegerField(_("year built (or expected)"), null=True, blank=True)
    furnishing = models.CharField(_("furniture"), max_length=12, choices=FURNISHING, blank=True)
    facing = models.CharField(_("the home faces"), max_length=12, choices=FACING, blank=True)
    street_width = models.DecimalField(_("street width (m)"), max_digits=5, decimal_places=1, null=True, blank=True)
    utilities = models.JSONField(_("connected services"), default=list, blank=True)
    title_type = models.CharField(_("ownership papers"), max_length=12, choices=TITLE_TYPES, blank=True)
    mortgaged = models.BooleanField(_("there is a mortgage or loan on it"), default=False)
    mortgage_note = models.CharField(_("mortgage details (e.g. bank and amount)"), max_length=200, blank=True)
    disputes = models.BooleanField(_("there is a court case or dispute about it"), default=False)
    legal_notes = models.TextField(_("other rights and obligations buyers should know"), blank=True)
    bound_north = models.CharField(_("north side"), max_length=80, blank=True)
    bound_east = models.CharField(_("east side"), max_length=80, blank=True)
    bound_south = models.CharField(_("south side"), max_length=80, blank=True)
    bound_west = models.CharField(_("west side"), max_length=80, blank=True)
    listing_notes = models.TextField(_("notes for buyers (e.g. who pays which fees)"), blank=True)
    featured_until = models.DateField(null=True, blank=True)
    address = models.CharField(_("address / area"), max_length=300, blank=True)
    region = models.CharField(_("region"), max_length=20, choices=REGIONS, blank=True, db_index=True)
    city = models.CharField(_("city / area"), max_length=80, blank=True, db_index=True,
                            help_text=_("Filled in from the map when left empty."))
    maps = models.CharField(_("Google Maps link or coordinates"), max_length=600, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    # ownership
    owner_name = models.CharField(_("current owner(s)"), max_length=200, blank=True)
    owner_status = models.CharField(_("ownership status"), max_length=40, choices=OWNERSHIP, blank=True)
    owner_notes = models.CharField(_("ownership notes"), max_length=300, blank=True)
    # purchase
    purchase_type = models.CharField(_("purchase type"), max_length=30, choices=PURCHASE_TYPES, blank=True)
    original_price = models.DecimalField(_("original property price (E£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    over_amount = models.DecimalField(_("over amount (E£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    buyer_name = models.CharField(_("original buyer"), max_length=150, blank=True)
    buyer_phones = models.CharField(_("original buyer phone(s)"), max_length=150, blank=True)
    buyer_email = models.EmailField(_("original buyer email"), blank=True)
    buyer_notes = models.CharField(_("original buyer notes"), max_length=300, blank=True)
    broker_used = models.BooleanField(_("a broker was used"), default=False)
    broker_name = models.CharField(_("broker name"), max_length=150, blank=True)
    broker_company = models.CharField(_("broker company"), max_length=150, blank=True)
    broker_phones = models.CharField(_("broker phone(s)"), max_length=150, blank=True)
    broker_email = models.EmailField(_("broker email"), blank=True)
    broker_pct = models.DecimalField(_("broker commission (%)"), max_digits=6, decimal_places=3, null=True, blank=True)
    broker_amount = models.DecimalField(_("broker commission (E£) — leave empty to calculate"), max_digits=14, decimal_places=2, null=True, blank=True)
    broker_notes = models.CharField(_("broker notes"), max_length=300, blank=True)
    notes = models.TextField(_("notes"), blank=True)
    color = models.PositiveSmallIntegerField(default=1)
    position = models.PositiveIntegerField(default=0, db_index=True)
    # reminders
    remind_payments = models.BooleanField(_("installments and other payments"), default=True)
    remind_maintenance = models.BooleanField(_("maintenance & service fees"), default=True)
    remind_tax = models.BooleanField(_("property tax (end of June and end of December)"), default=True)
    remind_days = models.PositiveSmallIntegerField(_("days before (empty = my default)"), null=True, blank=True)
    tax_reminded = models.DateField(null=True, blank=True)
    # Sell module: public listing
    is_listed = models.BooleanField(_("list this property for sale on the public site"), default=False)
    asking_price = models.DecimalField(_("asking price"), max_digits=14, decimal_places=2, null=True, blank=True)
    asking_currency = models.CharField(_("asking price currency"), max_length=3, default="EGP",
                                       choices=[("EGP", "E£"), ("GBP", "£"), ("USD", "$"), ("EUR", "€")])
    listing_title = models.CharField(_("listing title"), max_length=150, blank=True)
    listing_description = models.TextField(_("listing description"), blank=True)
    listed_at = models.DateTimeField(null=True, blank=True)
    LISTING_STATUS = [("draft", _("Not requested")), ("requested", _("Waiting for approval")), ("approved", _("Approved")),
                      ("rejected", _("Changes needed"))]
    listing_status = models.CharField(_("listing status"), max_length=10, choices=LISTING_STATUS, default="draft")
    listing_note = models.TextField(_("message from the admin"), blank=True)
    listing_requested_at = models.DateTimeField(null=True, blank=True)
    listing_base = models.CharField(_("value my payments in"), max_length=3, default="USD",
                                    choices=[("USD", _("US dollars ($)")), ("GBP", _("British pounds (£)"))])
    over_allowed = models.BooleanField(_("an “Over” amount is allowed (admin)"), default=False)
    listing_over = models.DecimalField(_("“Over” — amount on top of my costs (E£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    DISCOUNT = [("", _("No discount")), ("amount", _("Amount (E£)")), ("percent", _("Percentage (%)"))]
    discount_type = models.CharField(_("discount"), max_length=8, choices=DISCOUNT, blank=True, default="")
    discount_value = models.DecimalField(_("discount value"), max_digits=14, decimal_places=2, null=True, blank=True)
    brochure_token = models.CharField(max_length=48, blank=True, default="", db_index=True)
    brochure_plan = models.BooleanField(_("show the payment plan in the brochure"), default=True)
    brochure_contact = models.BooleanField(_("show my name and phone in the brochure"), default=True)
    negotiable = models.BooleanField(_("the price is negotiable"), default=False)
    developer_price_now = models.DecimalField(_("today's price of the same unit from the developer (E£), if you know it"),
                                              max_digits=14, decimal_places=2, null=True, blank=True)
    listing_views = models.PositiveIntegerField(default=0)
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "development", "name", "id"]
        verbose_name_plural = "properties"

    def __str__(self):
        return self.display_name

    @builtins.property
    def display_name(self):
        return f"{self.development} · {self.name}" if self.development else self.name

    # ---- money helpers ----
    def totals(self):
        agg = self.payments.aggregate(due=Sum("amount_due"), paid=Sum("amount_paid"))
        due, paid = agg["due"] or ZERO, agg["paid"] or ZERO
        return {"due": due, "paid": min(paid, due) if due else paid, "outstanding": max(ZERO, due - paid)}

    @builtins.property
    def broker_commission(self):
        if not self.broker_used:
            return None
        if self.broker_amount is not None:
            return self.broker_amount
        base = self.original_price if self.purchase_type == "Resale" and self.original_price else self.contract_value
        if base and self.broker_pct:
            return base * self.broker_pct / 100
        return None

    @builtins.property
    def broker_base_is_original(self):
        return self.purchase_type == "Resale" and bool(self.original_price)

    def cover_photo(self):
        pub = [d for d in self.documents.all() if d.is_photo and d.public]
        return next((d for d in pub if d.is_cover), pub[0] if pub else None)

    @property
    def is_featured(self):
        return bool(self.featured_until and self.featured_until >= date.today())

    @property
    def age(self):
        return max(0, date.today().year - self.year_built) if self.year_built and self.year_built <= date.today().year else None

    def boundaries(self):
        return [(lbl, v) for lbl, v in ((_("North"), self.bound_north), (_("East"), self.bound_east), (_("South"), self.bound_south),
                                        (_("West"), self.bound_west)) if v]

    def amenity_list(self):
        return [x.strip() for x in (self.amenities or "").split(",") if x.strip()]

    @property
    def ref(self):
        """Short public reference shown on listings, e.g. U-00042."""
        return f"U-{self.pk:05d}"

    def listing_facts(self):
        """Figures shown on the public listing that are worked out from the details and the payment plan."""
        from decimal import Decimal
        us = list(self.units.all())
        size = sum((u.size or 0) for u in us)
        pays = [p for p in self.payments.all() if p.payment_type != "Property tax"]
        open_ = sorted([p for p in pays if p.due_date and p.status != "paid" and p.payment_type in ("Installment", "Yearly payment")],
                       key=lambda p: p.due_date)
        freq = inst = years = None
        if open_:
            inst = open_[0].remaining
            if len(open_) > 1:
                gap = (open_[1].due_date - open_[0].due_date).days
                freq = "monthly" if gap <= 45 else "quarterly" if gap <= 135 else "twice a year" if gap <= 270 else "yearly"
            years = max(0, round((open_[-1].due_date - date.today()).days / 365.25, 1))
        price = self.contract_value or self.original_price
        return {"size": size, "baths": sum((u.bathrooms or 0) for u in us), "floor": next((u.floor for u in us if u.floor), ""),
                "garden_area": sum((u.garden_area or 0) for u in us), "roof_area": sum((u.roof_area or 0) for u in us),
                "per_m2": (Decimal(price) / Decimal(size)) if price and size else None, "installment": inst, "frequency": freq,
                "years_left": years, "last_due": open_[-1].due_date if open_ else None}

    def art_slot(self):
        """Which stock photo suits this property when it has none of its own: a modern villa or modern apartments."""
        types = " ".join(u.unit_type or "" for u in self.units.all()).lower()
        return "villa" if any(t in types for t in ("villa", "twin", "town", "chalet")) else "apartments"

    def photos_sorted(self):
        """This property's photos, main picture first."""
        return sorted([d for d in self.documents.all() if d.is_photo], key=lambda d: (not d.is_cover, d.created))

    def any_photo(self):
        ph = [d for d in self.documents.all() if d.is_photo]
        return next((d for d in ph if d.is_cover), ph[0] if ph else None)

    def unit_summary(self):
        us = list(self.units.all())
        beds = sum(u.bedrooms or 0 for u in us)
        size = sum(u.size or 0 for u in us)
        return {"count": len(us), "beds": beds, "size": size, "garden": any(u.garden for u in us),
                "types": ", ".join(sorted({u.unit_type for u in us if u.unit_type}))}

    def osm_bbox(self):
        """A small box around the home for the OpenStreetMap embed (about 1 km)."""
        lat, lon, d = float(self.latitude), float(self.longitude), 0.006
        return f"{lon - d:.5f}%2C{lat - d:.5f}%2C{lon + d:.5f}%2C{lat + d:.5f}"

    def map_query(self):
        if self.latitude is not None and self.longitude is not None:
            return f"{self.latitude},{self.longitude}"
        return self.address.strip()


class Unit(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="units")
    label = models.CharField(_("label"), max_length=80, blank=True)
    unit_type = models.CharField(_("type"), max_length=30, blank=True, choices=[("", "—")] + [(x, _(x)) for x in UNIT_TYPES])
    building = models.CharField(_("building"), max_length=40, blank=True)
    floor = models.CharField(_("floor"), max_length=40, blank=True)
    flat = models.CharField(_("flat number"), max_length=40, blank=True)
    plot = models.CharField(_("plot / villa number"), max_length=40, blank=True)
    levels = models.JSONField(_("levels"), default=list, blank=True)
    land_area = models.DecimalField(_("land area (m²)"), max_digits=10, decimal_places=2, null=True, blank=True)
    bedrooms = models.PositiveSmallIntegerField(_("bedrooms"), null=True, blank=True)
    bathrooms = models.PositiveSmallIntegerField(_("bathrooms"), null=True, blank=True)
    size = models.DecimalField(_("size / built-up area (m²)"), max_digits=10, decimal_places=2, null=True, blank=True)
    villa_kind = models.CharField(_("kind of villa"), max_length=12, choices=VILLA_KINDS, blank=True)
    private_pool = models.BooleanField(_("private swimming pool"), default=False)
    garden = models.BooleanField(_("private garden"), default=False)
    garden_area = models.DecimalField(_("garden area (m²)"), max_digits=8, decimal_places=2, null=True, blank=True)
    roof_area = models.DecimalField(_("roof / terrace area (m²)"), max_digits=8, decimal_places=2, null=True, blank=True)
    market_value = models.DecimalField(_("market value for tax (E£)"), max_digits=14, decimal_places=2, null=True, blank=True)
    residential = models.BooleanField(_("residential use"), default=True)
    primary_residence = models.BooleanField(_("primary residence"), default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.flat or self.plot or self.label or "Unit"

    @builtins.property
    def is_house(self):
        return self.unit_type in HOUSE_TYPES

    def location_line(self):
        if self.is_house:
            parts = [self.unit_type, self.plot and f"Plot {self.plot}", self.levels and ", ".join(self.levels)]
        else:
            parts = [self.building and f"Bldg {self.building}", self.floor and f"Floor {self.floor}", self.flat and f"Flat {self.flat}"]
        return " · ".join(p for p in parts if p)


class Contact(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(_("name"), max_length=150)
    job = models.CharField(_("job title / role"), max_length=150, blank=True)
    company = models.CharField(_("company"), max_length=150, blank=True)
    phones = models.CharField(_("phone(s)"), max_length=200, blank=True)
    whatsapp = models.CharField(_("WhatsApp number (if different)"), max_length=40, blank=True)
    email = models.EmailField(_("email"), blank=True)
    notes = models.CharField(_("notes"), max_length=300, blank=True)
    is_main = models.BooleanField(_("main contact (shown on the dashboard)"), default=False)

    class Meta:
        ordering = ["-is_main", "id"]

    def phone_list(self):
        return [p.strip() for p in self.phones.replace(";", ",").replace("/", ",").split(",") if p.strip()]

    @builtins.property
    def tel(self):
        ps = self.phone_list()
        return "".join(ch for ch in ps[0] if ch.isdigit() or ch == "+") if ps else ""

    @builtins.property
    def wa(self):
        """Number in the international format WhatsApp links need (digits only; Egyptian 01… becomes 201…)."""
        src = self.whatsapp or (self.phone_list() or [""])[0]
        return wa_number(src)


def wa_number(src):
    d = "".join(ch for ch in (src or "") if ch.isdigit())
    if (src or "").strip().startswith("00"):
        d = d[2:]
    elif d.startswith("0") and len(d) == 11 and d[1] == "1":
        d = "20" + d[1:]
    return d if len(d) >= 8 else ""


class Reminder(models.Model):
    """A reminder the owner adds themselves (insurance, club renewal, gas check…)."""
    REPEAT = [("once", _("Once")), ("monthly", _("Every month")), ("quarterly", _("Every 3 months")),
              ("yearly", _("Every year"))]
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="reminders")
    title = models.CharField(_("what"), max_length=150)
    due_date = models.DateField(_("next date"))
    repeat = models.CharField(_("repeat"), max_length=10, choices=REPEAT, default="yearly")
    amount = models.DecimalField(_("amount (E£, optional)"), max_digits=14, decimal_places=2, null=True, blank=True)
    days_before = models.PositiveSmallIntegerField(_("remind days before"), default=7)
    notes = models.CharField(_("notes"), max_length=300, blank=True)
    active = models.BooleanField(_("on"), default=True)
    last_sent = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return self.title

    def roll_forward(self, today):
        """Move a repeating reminder past `today`."""
        from .utils import add_months
        step = {"monthly": 1, "quarterly": 3, "yearly": 12}.get(self.repeat)
        if not step:
            return False
        moved = False
        while self.due_date < today:
            self.due_date = add_months(self.due_date, step)
            moved = True
        return moved


class BankAccount(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bank_accounts")
    name = models.CharField(_("nickname (e.g. HSBC Current ••1234)"), max_length=80)

    def __str__(self):
        return self.name


class PropertyShare(models.Model):
    """Read-only access to one property for another person, identified by email address."""
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="shares")
    email = models.EmailField(_("their email address"), max_length=254)
    name = models.CharField(_("name (optional)"), max_length=80, blank=True)
    show_documents = models.BooleanField(_("also show documents and photos"), default=False)
    notify = models.BooleanField(_("also email them the payment reminders"), default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = [("property", "email")]
        ordering = ["created"]

    def __str__(self):
        return f"{self.property} → {self.email}"


class Payment(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="payments")
    payment_type = models.CharField(_("type"), max_length=60, default="Installment")
    label = models.CharField(_("description"), max_length=200, blank=True)
    due_date = models.DateField(_("due date"), null=True, blank=True, db_index=True)
    amount_due = models.DecimalField(_("amount due (E£)"), max_digits=14, decimal_places=2, default=0)
    amount_paid = models.DecimalField(_("E£ paid"), max_digits=14, decimal_places=2, null=True, blank=True)
    paid_date = models.DateField(_("date paid"), null=True, blank=True)
    gbp_paid = models.DecimalField(_("actual cost in my main currency"), max_digits=12, decimal_places=2, null=True, blank=True)
    paid_currency = models.CharField(max_length=3, blank=True, default="",
                                     help_text="Currency of the actual cost (empty = GBP, for data from before v3.1).")
    method = models.CharField(_("payment method"), max_length=20, choices=METHODS, blank=True)
    account = models.ForeignKey(BankAccount, null=True, blank=True, on_delete=models.SET_NULL, verbose_name=_("source account"))
    via = models.CharField(_("P2B via (person / service)"), max_length=150, blank=True)
    reference = models.CharField(_("reference"), max_length=150, blank=True)
    notes = models.TextField(_("notes"), blank=True)
    last_reminded = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return f"{self.property} · {self.label}"

    @builtins.property
    def remaining(self):
        return max(ZERO, (self.amount_due or ZERO) - (self.amount_paid or ZERO))

    @builtins.property
    def status(self):
        due, paid = self.amount_due or ZERO, self.amount_paid or ZERO
        if due > 0 and paid >= due - Decimal("0.5"):
            return "paid"
        if paid > 0:
            return "partial"
        if not self.due_date:
            return "tbc"
        days = (self.due_date - date.today()).days
        return "overdue" if days < 0 else "soon" if days <= 30 else "upcoming"

    @builtins.property
    def days_to_due(self):
        return (self.due_date - date.today()).days if self.due_date else None

    def mark_paid(self):
        self.amount_paid = self.amount_due
        if not self.paid_date:
            self.paid_date = self.due_date if self.due_date and self.due_date <= date.today() else date.today()


def upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()[:10]
    return f"u{instance.property.owner_id}/p{instance.property_id}/{uuid.uuid4().hex}{ext}"


class Document(models.Model):
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="documents")
    unit = models.ForeignKey(Unit, null=True, blank=True, on_delete=models.SET_NULL, related_name="documents")
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.CASCADE, related_name="receipts")
    doc_type = models.CharField(_("document type"), max_length=80, default="Other")
    is_photo = models.BooleanField(default=False)
    public = models.BooleanField(_("show on public listing"), default=False)
    is_cover = models.BooleanField(_("main picture"), default=False)
    caption = models.CharField(_("what the photo shows"), max_length=120, blank=True)
    stock = models.CharField(max_length=20, blank=True)            # "pexels" for stock photos (shown as illustrative)
    credit = models.CharField(max_length=200, blank=True)          # photographer
    source_url = models.CharField(max_length=500, blank=True)
    file = models.FileField(upload_to=upload_path, max_length=300)
    name = models.CharField(max_length=255)
    content_type = models.CharField(max_length=120, blank=True)
    size = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created"]

    def __str__(self):
        return self.name

    @builtins.property
    def ext(self):
        return os.path.splitext(self.name)[1].lstrip(".").upper()[:4] or "FILE"

    @builtins.property
    def credit_line(self):
        """Shown with stock photos wherever buyers can see them, so nobody mistakes them for the real home."""
        from django.utils.translation import gettext as _t
        if self.stock == "pexels":
            return _t("Illustrative photo — %(who)s / Pexels") % {"who": self.credit or "Pexels"}
        return ""

    @builtins.property
    def size_label(self):
        return f"{self.size / 1048576:.1f} MB" if self.size >= 1048576 else f"{max(1, round(self.size / 1024))} KB"

    def delete(self, *args, **kwargs):
        storage, path = self.file.storage, self.file.name
        super().delete(*args, **kwargs)
        if path:
            storage.delete(path)
