from django.apps import AppConfig


def _set_site(sender, **kwargs):
    from urllib.parse import urlparse

    from django.conf import settings
    from django.contrib.sites.models import Site
    domain = urlparse(settings.SITE_URL).netloc or "localhost"
    Site.objects.update_or_create(pk=settings.SITE_ID, defaults={"domain": domain, "name": settings.APP_NAME})


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self):
        from django.db.models.signals import post_migrate
        post_migrate.connect(_set_site, sender=self)
