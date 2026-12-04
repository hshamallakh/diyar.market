from django.db import migrations


def forwards(apps, schema_editor):
    from apps.guide.data import load
    load(apps.get_model("guide", "Developer"), apps.get_model("guide", "Project"))


class Migration(migrations.Migration):
    dependencies = [("guide", "0001_initial")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
