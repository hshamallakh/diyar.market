from django.apps import AppConfig


class GuideConfig(AppConfig):
    name = "apps.guide"
    label = "guide"
    verbose_name = "Buyer's guide"
    default_auto_field = "django.db.models.BigAutoField"
