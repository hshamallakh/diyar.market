from django.db import migrations


def forwards(apps, schema_editor):
    apps.get_model("properties", "Property").objects.filter(is_listed=True).update(listing_status="approved")


class Migration(migrations.Migration):
    dependencies = [("properties", "0004_property_discount_type_property_discount_value_and_more")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
