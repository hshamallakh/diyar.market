from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils.translation import gettext_lazy as _

CURRENCIES = [("EGP", "E£ EGP"), ("GBP", "£ GBP"), ("EUR", "€ EUR"), ("USD", "$ USD")]
HOME_CURRENCIES = [("GBP", _("British pound (£)")), ("EUR", _("Euro (€)")), ("USD", _("US dollar ($)")),
                   ("EGP", _("Egyptian pound (E£) — I pay locally"))]
THEMES = [("auto", _("Match my device")), ("light", _("Light")), ("dark", _("Dark"))]


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """A platform member. Signs in with email; username is not used."""
    username = None
    email = models.EmailField(_("email"), unique=True)

    # profile
    full_name = models.CharField(_("full name"), max_length=150, blank=True)
    phone = models.CharField(_("mobile phone"), max_length=40, blank=True)
    whatsapp = models.CharField(_("WhatsApp"), max_length=40, blank=True)
    country = models.CharField(_("country of residence"), max_length=80, blank=True)
    city = models.CharField(_("city"), max_length=80, blank=True)
    address = models.TextField(_("address"), blank=True)
    contact_email = models.EmailField(_("public contact email"), blank=True,
                                      help_text=_("Shown to buyers on your listings. Leave empty to hide."))
    account_type = models.CharField(_("I list as"), max_length=10, default="individual",
                                    choices=[("individual", _("An owner")), ("broker", _("A broker")), ("company", _("A company or developer"))])
    company_name = models.CharField(_("company or office name"), max_length=150, blank=True)
    licence_number = models.CharField(_("licence or commercial register number"), max_length=60, blank=True)
    coverage_areas = models.CharField(_("areas I cover"), max_length=200, blank=True)
    show_in_directory = models.BooleanField(_("show me in the brokers & companies directory"), default=False)
    show_phone_on_listings = models.BooleanField(_("show my phone on my listings"), default=False)

    # preferences
    language = models.CharField(_("language"), max_length=5, default="en", choices=[("en", "English"), ("ar", "العربية")])
    home_currency = models.CharField(_("main currency (the money you pay with)"), max_length=3, default="EGP",
                                     choices=HOME_CURRENCIES)
    currency = models.CharField(_("show amounts in"), max_length=3, default="EGP", choices=CURRENCIES)
    show_fx = models.BooleanField(_("also show other currencies and exchange rates"), default=False)
    gbp_rate = models.DecimalField(_("my own exchange rate (E£ per 1 unit of my main currency)"), max_digits=10, decimal_places=3,
                                   null=True, blank=True, help_text=_("Leave empty to use the daily market rate."))
    theme = models.CharField(_("theme"), max_length=5, default="auto", choices=THEMES)
    custom_payment_types = models.JSONField(default=list, blank=True)
    custom_document_types = models.JSONField(default=list, blank=True)
    combined_developments = models.JSONField(default=list, blank=True)

    # security & notifications
    email_2fa = models.BooleanField(_("ask for an emailed code at every sign-in"), default=True)
    sms_2fa = models.BooleanField(_("text me a code at every sign-in"), default=False)
    phone_verified = models.CharField(max_length=40, blank=True)
    reminders_enabled = models.BooleanField(_("send me reminders"), default=True)
    remind_by_email = models.BooleanField(_("by email"), default=True)
    remind_by_sms = models.BooleanField(_("by SMS (text message)"), default=False)
    reminder_days = models.PositiveSmallIntegerField(_("days before a payment is due"), default=14)
    overdue_reminders = models.BooleanField(_("keep reminding me weekly while a payment is overdue"), default=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []
    objects = UserManager()

    def __str__(self):
        return self.full_name or self.email

    @property
    def display_name(self):
        return self.full_name or self.email.split("@")[0]

    @property
    def phone_is_verified(self):
        from apps.siteadmin.sms import normalise
        a, b = normalise(self.phone).lstrip("+"), (self.phone_verified or "").lstrip("+")
        return bool(a and b) and (a == b or (len(a) >= 9 and len(b) >= 9 and a[-9:] == b[-9:]))

    @property
    def sms_login_possible(self):
        """True when this member chose SMS for the sign-in code and a text can actually be sent now."""
        from apps.siteadmin.models import SiteSettings
        return bool(self.sms_2fa and self.phone_is_verified and SiteSettings.get().sms_ready)

    @property
    def pays_abroad(self):
        return self.home_currency != "EGP"

    @property
    def profile_complete(self):
        return bool(self.full_name and self.phone and self.country)
