from django.db import migrations


def forwards(apps, schema_editor):
    Payment = apps.get_model("properties", "Payment")
    Property = apps.get_model("properties", "Property")
    User = apps.get_model("accounts", "User")
    Payment.objects.filter(gbp_paid__isnull=False, paid_currency="").update(paid_currency="GBP")
    # people who already recorded £ amounts keep seeing them
    for u in User.objects.filter(pk__in=Payment.objects.filter(gbp_paid__isnull=False).values("property__owner")):
        u.home_currency, u.show_fx = "GBP", True
        u.save(update_fields=["home_currency", "show_fx"])
    owner = None
    n = 0
    for p in (Property.objects.order_by("owner_id", "development", "name", "id")):
        if p.owner_id != owner:
            owner, n = p.owner_id, 0
        n += 1
        Property.objects.filter(pk=p.pk).update(position=n * 10)


class Migration(migrations.Migration):
    dependencies = [("properties", "0002_v31"), ("accounts", "0002_currency_sms_reminders")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
