"""Diyar.market — Django settings.

All secrets and environment-specific values come from environment variables
(see .env.example). Defaults are safe for local development only.
"""
import os
from pathlib import Path

from django.utils.translation import gettext_lazy as _

BASE_DIR = Path(__file__).resolve().parent.parent


def env(name, default=None, cast=str):
    v = os.environ.get(name)
    if v is None:
        return default
    if cast is bool:
        return v.strip().lower() in ("1", "true", "yes", "on")
    if cast is list:
        return [x.strip() for x in v.split(",") if x.strip()]
    return cast(v)


APP_NAME = "Diyar.market"
APP_VERSION = "3.32.0"

DEBUG = env("DJANGO_DEBUG", True, bool)
SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"], list)
CSRF_TRUSTED_ORIGINS = env("DJANGO_CSRF_TRUSTED_ORIGINS", [], list)
SITE_URL = env("SITE_URL", "http://localhost:8000")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sites",
    # auth + 2FA
    "allauth",
    "allauth.account",
    "allauth.mfa",
    # platform modules
    "apps.core",
    "apps.accounts",
    "apps.properties",
    "apps.listings",
    "apps.notifications",
    "apps.siteadmin",
    "apps.api",
    "apps.feedback",
    "apps.guide",
    "apps.legal",
    "apps.deals",
    "apps.wanted",
]

# Modules shown in navigation / landing page. Add a module here as it is built.
PMS_MODULES = [
    {"key": "manage", "label": _("Manage"), "url": "properties:dashboard", "live": True,
     "blurb": _("Track payment plans, receipts, documents, photos and property tax for every property you own.")},
    {"key": "sell", "label": _("Sell"), "url": "listings:browse", "live": True,
     "blurb": _("List a property for sale and reach Egyptians living in Europe and the USA.")},
    {"key": "maintain", "label": _("Maintain"), "url": None, "live": False,
     "blurb": _("Maintenance requests, contractors and service charges.")},
    {"key": "insights", "label": _("Area insights"), "url": None, "live": False,
     "blurb": _("Nearby schools, nurseries and hospitals, internet providers and typical utility bills.")},
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.security.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "apps.accounts.middleware.UserLanguageMiddleware",
    "apps.accounts.middleware.SMSSecondFactorMiddleware",
    "apps.core.security.StaffSecondFactorMiddleware",
    "apps.siteadmin.middleware.SitePauseMiddleware",
    "apps.core.middleware.DeviceMiddleware",
    "apps.core.middleware.AppSessionMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.i18n",
                "apps.core.context_processors.platform",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: PostgreSQL in production (DATABASE_URL-style parts), SQLite for quick local dev.
if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER", "pms"),
            "PASSWORD": env("POSTGRES_PASSWORD", ""),
            "HOST": env("POSTGRES_HOST", "db"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "CONN_MAX_AGE": 60,
        }
    }
else:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# ---- django-allauth: email login, verification, 2FA ----
SITE_ID = 1
ACCOUNT_ADAPTER = "apps.accounts.adapter.AccountAdapter"
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*", "password2*"]
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_EMAIL_VERIFICATION_BY_CODE_ENABLED = True
ACCOUNT_LOGIN_BY_CODE_ENABLED = True          # passwordless sign-in by emailed code
ACCOUNT_LOGIN_BY_CODE_SUPPORTS_RESEND = 5     # "send a new code" (max 5 times per sign-in)
ACCOUNT_EMAIL_VERIFICATION_SUPPORTS_RESEND = 5
MFA_TRUST_ENABLED = True                      # "don't ask again on this device for 30 days"
ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION = True
ACCOUNT_RATE_LIMITS = {"login_failed": "10/5m/ip,5/5m/key", "login": "30/m/ip", "signup": "10/h/ip", "reset_password": "10/h/ip,5/h/key",
                       "request_login_code": "10/15m/ip,5/15m/key", "confirm_email": "5/10m/key", "reauthenticate": "10/m/user"}
ACCOUNT_LOGOUT_ON_PASSWORD_CHANGE = True
ACCOUNT_EMAIL_SUBJECT_PREFIX = "[Diyar] "
ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https" if env("USE_HTTPS", not DEBUG, bool) else "http"
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes", "webauthn"]
MFA_PASSKEY_LOGIN_ENABLED = True
MFA_TOTP_ISSUER = APP_NAME
MFA_WEBAUTHN_ALLOW_INSECURE_ORIGIN = DEBUG or not env("USE_HTTPS", not DEBUG, bool)
LOGIN_REDIRECT_URL = "properties:dashboard"
LOGIN_URL = "account_login"
ACCOUNT_LOGOUT_REDIRECT_URL = "core:landing"

# ---- email (IONOS SMTP in production) ----
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", f"{APP_NAME} <no-reply@localhost>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
if env("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = env("EMAIL_HOST")
    EMAIL_PORT = env("EMAIL_PORT", 587, int)
    EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env("EMAIL_USE_TLS", True, bool)
elif env("EMAIL_FILE_PATH"):
    EMAIL_BACKEND = "django.core.mail.backends.filebased.EmailBackend"
    EMAIL_FILE_PATH = env("EMAIL_FILE_PATH")
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
# The backend chosen above is the fallback ("Use server settings"); the Site admin console can switch
# to SMTP or Microsoft 365 at any time without a restart.
PMS_ENV_EMAIL_BACKEND = EMAIL_BACKEND
if not env("PMS_STATIC_EMAIL", False, bool):
    EMAIL_BACKEND = "apps.siteadmin.mail.DynamicBackend"

# ---- i18n ----
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English"), ("ar", "العربية")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = "Europe/London"
USE_I18N = True
USE_TZ = True

# ---- static & media ----
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage" if not DEBUG
                    else "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# Private user files (contracts, receipts) live outside the web root and are only
# served through permission-checked views. Public listing photos are served the same way.
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))
MEDIA_URL = "/media-not-public/"
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 30 * 1024 * 1024
MAX_UPLOAD_MB = env("MAX_UPLOAD_MB", 25, int)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---- security hardening (production) ----
# The site sits behind one proxy (Caddy / nginx / Traefik): use the address the proxy reports, so sign-in limits
# apply per visitor instead of to everybody at once. Set PMS_PROXY_COUNT=0 if the app is reached directly.
ALLAUTH_TRUSTED_PROXY_COUNT = env("PMS_PROXY_COUNT", 0 if DEBUG else 1, int)
# One shared store for sign-in / request limits across all web workers (the default is per worker).
if not DEBUG:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
                          "LOCATION": env("PMS_CACHE_DIR", "/tmp/pms-cache"), "OPTIONS": {"MAX_ENTRIES": 20000}}}
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
CSRF_FAILURE_VIEW = "django.views.csrf.csrf_failure"
FILE_UPLOAD_PERMISSIONS = 0o640
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 12
CSRF_COOKIE_HTTPONLY = False
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
# USE_HTTPS=0 is for testing on a local network over plain http (e.g. http://192.168.1.50).
USE_HTTPS = env("USE_HTTPS", not DEBUG, bool)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if USE_HTTPS:
    SECURE_SSL_REDIRECT = env("SECURE_SSL_REDIRECT", True, bool)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 365
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True

# Refuse to run a public site with a missing or guessable secret key (it protects sessions, codes and saved passwords).
import sys as _sys  # noqa: E402

if not DEBUG and not ({"collectstatic", "makemigrations", "test", "check"} & set(_sys.argv)) and \
        (len(SECRET_KEY) < 40 or SECRET_KEY.startswith(("paste-", "dev-only", "change"))):
    raise SystemExit("DJANGO_SECRET_KEY in .env is missing or too weak. Create one with:\n"
                     "  python3 -c \"import secrets;print(secrets.token_urlsafe(50))\"")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
