from django.core.cache import cache
from django.db import models
from django.utils.translation import gettext_lazy as _

from .secret import decrypt, encrypt

CACHE_KEY = "pms-site-settings"


class SiteSettings(models.Model):
    """One row of site-wide settings, edited in the Site admin console. Overrides the .env defaults."""
    # general
    site_name = models.CharField(_("site name"), max_length=100, default="Diyar.market")
    support_email = models.EmailField(_("support email shown to users"), blank=True)
    registration_open = models.BooleanField(_("allow new users to register"), default=True)
    site_paused = models.BooleanField(_("pause the website (only admins can use it)"), default=False)
    pause_message = models.TextField(_("message shown while paused"), blank=True,
                                     default="We are carrying out maintenance. Please try again later.")
    # reminders
    reminder_hour = models.PositiveSmallIntegerField(_("send reminders at (hour, UK time)"), default=7)
    # email
    EMAIL_MODES = [("env", _("Use server settings (.env)")), ("smtp", _("SMTP server")),
                   ("graph", _("Microsoft 365 (Graph API, modern sign-in)")), ("off", _("Don't send (write to log)"))]
    email_mode = models.CharField(_("how to send email"), max_length=10, choices=EMAIL_MODES, default="env")
    email_from = models.CharField(_("send from"), max_length=200, blank=True,
                                  help_text=_("e.g. Diyar.market <no-reply@diyar.market>"))
    smtp_host = models.CharField(_("SMTP server"), max_length=200, blank=True)
    smtp_port = models.PositiveIntegerField(_("port"), default=587)
    smtp_security = models.CharField(_("security"), max_length=8, default="starttls",
                                     choices=[("starttls", "STARTTLS (587)"), ("ssl", "SSL/TLS (465)"), ("none", _("None"))])
    smtp_user = models.CharField(_("username"), max_length=200, blank=True)
    smtp_password_enc = models.TextField(blank=True)
    graph_tenant = models.CharField(_("tenant ID"), max_length=100, blank=True)
    graph_client_id = models.CharField(_("application (client) ID"), max_length=100, blank=True)
    graph_secret_enc = models.TextField(blank=True)
    graph_sender = models.EmailField(_("mailbox to send from"), blank=True)
    # SMS
    sms_enabled = models.BooleanField(_("SMS enabled"), default=False)
    sms_url = models.CharField(_("SMSEagle address"), max_length=250, blank=True, help_text=_("e.g. https://10.10.10.60"))
    sms_api = models.CharField(_("API version"), max_length=3, default="v2", choices=[("v2", "API v2 (recommended)"), ("v1", "API v1 (older firmware)")])
    sms_token_enc = models.TextField(blank=True)
    sms_verify_tls = models.BooleanField(_("check the SMSEagle certificate"), default=False,
                                         help_text=_("Leave off if the device uses its built-in self-signed certificate."))
    sms_sender_note = models.CharField(_("text added to every SMS"), max_length=40, blank=True, default="Diyar")
    # sell module
    listing_min_completion = models.PositiveSmallIntegerField(_("minimum property completion to request a listing (%)"), default=80)
    # appearance
    SKINS = [("nile", _("Nile blue")), ("sand", _("Desert sand")), ("emerald", _("Emerald")), ("sunset", _("Red Sea sunset")),
             ("midnight", _("Midnight")), ("graphite", _("Graphite")), ("prestige", _("Night & gold")),
             ("aqar", _("Sahel — sand, deep teal & copper"))]
    LAYOUTS = [("top", _("Menu across the top")), ("side", _("Menu down the side")), ("wide", _("Full width, top menu")),
               ("showcase", _("Showcase — big home page, dark header"))]
    FONTS = [("jakarta", "Plus Jakarta Sans"), ("inter", "Inter"), ("system", _("Device font"))]
    skin = models.CharField(_("colour theme"), max_length=10, choices=SKINS, default="nile")
    layout = models.CharField(_("layout"), max_length=10, choices=LAYOUTS, default="top")
    font = models.CharField(_("font"), max_length=8, choices=FONTS, default="jakarta")
    corners = models.CharField(_("corners"), max_length=6, default="soft",
                               choices=[("soft", _("Soft")), ("round", _("Very round")), ("sharp", _("Sharp"))])
    HOME_SECTIONS = [("stats", _("Figures strip (homes, developers, projects, regions)")), ("gallery", _("Photo strip")),
                     ("featured", _("Featured home")), ("listings", _("Latest homes for sale")), ("steps", _("How it works — three steps")),
                     ("destinations", _("Regions of Egypt")), ("map", _("Interactive map of Egypt with city zones")), ("offer", _("Best discount")), ("calculator", _("Installment calculator")),
                     ("modules", _("What the platform does (boxes)")), ("trust", _("Trust & security (and your certificates)")), ("guides", _("Guides & trusted help")), ("cta", _("Closing invitation to register"))]
    home_hidden = models.JSONField(_("home page sections that are switched off"), default=list, blank=True)
    hero_title = models.CharField(_("home page headline"), max_length=150, blank=True,
                                  help_text=_("Leave empty for the default."))
    # maps
    overpass_url = models.CharField(_("nearby places server (Overpass API)"), max_length=250,
                                    default="https://overpass-api.de/api/interpreter",
                                    help_text=_("OpenStreetMap data for “Show nearby”. Alternative: https://overpass.kumi.systems/api/interpreter"))
    nearby_provider = models.CharField(_("nearby places come from"), max_length=10, default="osm",
                                       choices=[("osm", _("OpenStreetMap (free)")), ("google", _("Google Places (needs an API key)"))])
    google_key_enc = models.TextField(blank=True)
    google_browser_key_enc = models.TextField(blank=True)
    pexels_key_enc = models.TextField(blank=True)
    nearby_radius = models.PositiveIntegerField(_("nearby search radius (metres)"), default=3000)
    map_provider = models.CharField(_("maps are drawn by"), max_length=10, default="osm",
                                    choices=[("osm", _("OpenStreetMap (free, no key)")), ("google", _("Google Maps (needs a key below)"))],
                                    help_text=_("Every map on the site: the map of Egypt, the Location tab and the listing pages."))
    FONT_SIZES = [("normal", _("Normal")), ("large", _("Large")), ("xl", _("Larger")), ("xxl", _("Largest"))]
    font_size = models.CharField(_("text size"), max_length=6, choices=FONT_SIZES, default="large")
    facts_style = models.CharField(_("property details on the cards"), max_length=6, default="text",
                                   choices=[("text", _("Words, e.g. “3 bedrooms”, “353 m²”")), ("icons", _("Icons with numbers"))])
    NAV_ITEMS = [("dashboard", _("Dashboard")), ("for_sale", _("For sale")), ("tax", _("Property tax calculator")),
                 ("guide", _("Guides")), ("solicitors", _("Solicitors")), ("inbox", _("Inbox")), ("payments", _("Payments")),
                 ("map", _("Map of homes")), ("requests", _("Buyers looking"))]
    NAV_DEFAULT = ["dashboard", "for_sale", "tax", "guide", "solicitors", "inbox", "payments"]
    nav_order = models.JSONField(_("top menu (signed-in members)"), default=list, blank=True)
    pexels_query = models.CharField(_("Pexels search for the site photos"), max_length=200, default="egyptian real estate", blank=True,
                                    help_text=_("Words, or paste a pexels.com search link such as https://www.pexels.com/search/egyptian%20real%20estate/"))
    pexels_members = models.BooleanField(_("let members add Pexels photos to their own properties"), default=True,
                                         help_text=_("Uses the Pexels key above. Stock photos are always labelled “illustrative” on listings."))
    show_version = models.BooleanField(_("show the version number to visitors"), default=False,
                                       help_text=_("Admins always see it."))
    featured_days = models.PositiveSmallIntegerField(_("how long “Feature” lasts (days)"), default=14)
    compare_max = models.PositiveSmallIntegerField(_("how many homes buyers can compare at once"), default=4)
    login_code_digits = models.BooleanField(_("sign-in codes are 6 digits"), default=True,
                                            help_text=_("Phones (Android, iPhone and the app) offer digit codes from SMS automatically. "
                                                        "Off: 8 letters, e.g. BCDF-GHJK."))
    # ---- Android app ----
    app_package = models.CharField(_("Android app package name"), max_length=120, default="market.diyar.app", blank=True)
    app_cert_sha256 = models.TextField(_("app signing certificate SHA-256 fingerprints"), blank=True,
                                       help_text=_("One per line, from Play Console → Test and release → App integrity → App signing. "
                                                   "Lets links to this site open in the app."))
    app_sms_hash = models.CharField(_("app SMS hash (11 characters)"), max_length=11, blank=True,
                                    help_text=_("Shown in the app under Menu → About this app. When set, sign-in codes are read by the "
                                                "app with no tap at all; without it the app still offers the code with one tap."))
    app_session_days = models.PositiveSmallIntegerField(_("keep members signed in to the app for (days)"), default=365,
                                                        help_text=_("Members sign in once on the phone; signing out ends it."))
    app_play_url = models.URLField(_("Google Play link"), blank=True)
    privacy_policy = models.TextField(_("privacy policy (leave empty to use the standard one)"), blank=True)
    app_review_email = models.EmailField(_("Google Play reviewer account (email)"), blank=True,
                                         help_text=_("Google's reviewers can't receive sign-in codes. Give them this account and the fixed code "
                                                     "below. Use a demo account only, and clear both after the review."))
    app_review_code = models.CharField(_("fixed sign-in code for that account (6 digits)"), max_length=6, blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "site settings"

    def __str__(self):
        return "Site settings"

    # secrets
    smtp_password = property(lambda s: decrypt(s.smtp_password_enc), lambda s, v: setattr(s, "smtp_password_enc", encrypt(v)))
    graph_secret = property(lambda s: decrypt(s.graph_secret_enc), lambda s, v: setattr(s, "graph_secret_enc", encrypt(v)))
    google_key = property(lambda s: decrypt(s.google_key_enc), lambda s, v: setattr(s, "google_key_enc", encrypt(v)))
    pexels_key = property(lambda s: decrypt(s.pexels_key_enc), lambda s, v: setattr(s, "pexels_key_enc", encrypt(v)))
    google_browser_key = property(lambda s: decrypt(s.google_browser_key_enc), lambda s, v: setattr(s, "google_browser_key_enc", encrypt(v)))

    @property
    def use_google(self):
        return self.nearby_provider == "google" and bool(self.google_key_enc)

    def nav(self):
        """The signed-in top menu as [key, …] in the admin's order (only the ones switched on)."""
        known = {k for k, _l in self.NAV_ITEMS}
        order = [k for k in (self.nav_order or self.NAV_DEFAULT) if k in known]
        return order or list(self.NAV_DEFAULT)

    @property
    def google_map_key(self):
        """Key the visitor's browser uses to draw Google's map (the separate browser key, else the main key).
        Empty when the admin chose OpenStreetMap for maps, or no key is saved."""
        if self.map_provider != "google":
            return ""
        return self.google_browser_key or self.google_key or ""

    sms_token = property(lambda s: decrypt(s.sms_token_enc), lambda s, v: setattr(s, "sms_token_enc", encrypt(v)))

    @property
    def sms_ready(self):
        return bool(self.sms_enabled and self.sms_url and self.sms_token_enc)

    def save(self, *a, **k):
        self.pk = 1
        super().save(*a, **k)
        cache.delete(CACHE_KEY)
        from django.contrib.sites.models import Site
        Site.objects.filter(pk=1).exclude(name=self.site_name).update(name=self.site_name)

    @classmethod
    def get(cls):
        s = cache.get(CACHE_KEY)
        if s is None:
            try:
                s, _created = cls.objects.get_or_create(pk=1)
            except Exception:  # noqa: BLE001  (table not created yet)
                return cls()
            cache.set(CACHE_KEY, s, 30)
        return s


class SiteImage(models.Model):
    """Photos the admin uploads for the home page and region banners (shown publicly)."""
    SLOTS = [("hero", _("Home page (large photo)")), ("east_cairo", _("East Cairo")), ("new_capital", _("New Capital")),
             ("west_cairo", _("West Cairo")), ("north_coast", _("North Coast")), ("red_sea", _("Red Sea")),
             ("sokhna", _("Ain Sokhna")), ("alexandria", _("Alexandria")), ("sinai", _("South Sinai")),
             ("auth", _("Sign-in & register pages")), ("footer", _("Page footer")), ("luxor", _("Luxor & Upper Egypt")),
             ("villa", _("Villas & pools")), ("apartments", _("Apartments & compounds")), ("interior", _("Interiors"))]
    # suggested shape of each place (width / height) for the crop tool
    ASPECTS = {"hero": 16 / 7, "footer": 3.0, "auth": 4 / 5, "interior": 4 / 3, "villa": 4 / 3, "apartments": 4 / 3}
    DEFAULT_ASPECT = 16 / 10
    slot = models.CharField(max_length=20, choices=SLOTS, default="hero")
    file = models.FileField(upload_to="site/", max_length=300)
    original = models.FileField(upload_to="site/originals/", max_length=300, blank=True)   # kept so the crop can be changed later
    crop = models.JSONField(null=True, blank=True)                                          # {"x","y","w","h"} in original pixels
    caption = models.CharField(max_length=120, blank=True)
    credit = models.CharField(max_length=200, blank=True)       # photographer
    license = models.CharField(max_length=60, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["slot", "-created"]


class Certificate(models.Model):
    """A certification or membership the business really holds (ISO 27001, a chamber of commerce membership, a licence…).
    Shown with its badge on the home page only while it is valid. Never add one you don't hold."""
    name = models.CharField(_("certificate or membership"), max_length=120)
    issuer = models.CharField(_("issued by"), max_length=120, blank=True)
    number = models.CharField(_("certificate / licence number"), max_length=80, blank=True)
    valid_until = models.DateField(_("valid until"), null=True, blank=True)
    link = models.URLField(_("link where people can check it"), blank=True)
    badge = models.ImageField(_("badge image"), upload_to="site/badges/", blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name

    @property
    def valid(self):
        from datetime import date
        return not self.valid_until or self.valid_until >= date.today()
