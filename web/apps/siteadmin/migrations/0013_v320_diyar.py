from django.db import migrations

OLD = "Properties Management System"
NEW = "Diyar.market"


def rename(apps, schema_editor):
    S = apps.get_model("siteadmin", "SiteSettings")
    for s in S.objects.all():
        changed = False
        if s.site_name in ("", OLD):
            s.site_name, changed = NEW, True
        if (s.email_from or "").startswith(OLD + " <"):
            s.email_from, changed = NEW + s.email_from[len(OLD):], True
        if s.sms_sender_note == "PMS":
            s.sms_sender_note, changed = "Diyar", True
        if changed:
            s.save()


class Migration(migrations.Migration):
    dependencies = [("siteadmin", "0012_v318_home")]
    operations = [migrations.RunPython(rename, migrations.RunPython.noop)]
