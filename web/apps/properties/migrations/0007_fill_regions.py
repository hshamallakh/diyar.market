from django.db import migrations


def forwards(apps, schema_editor):
    from apps.core.places import nearest
    Property = apps.get_model("properties", "Property")
    for p in Property.objects.filter(latitude__isnull=False):
        city, region = nearest(p.latitude, p.longitude)
        if city and (not p.city or not p.region):
            Property.objects.filter(pk=p.pk).update(city=p.city or city, region=p.region or region)


class Migration(migrations.Migration):
    dependencies = [("properties", "0006_property_city_property_region")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
