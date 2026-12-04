"""Load the official governorates and city zones into the database so admins can edit them."""
import json
from pathlib import Path

from django.conf import settings
from django.db import migrations


def seed(apps, schema_editor):
    MapZone = apps.get_model("listings", "MapZone")
    if MapZone.objects.exists():
        return
    base = Path(settings.BASE_DIR) / "static" / "geo"
    rows = []
    for level, fname in (("gov", "egypt-governorates.json"), ("zone", "egypt-city-zones.json")):
        p = base / fname
        if not p.exists():
            continue
        for f in json.loads(p.read_text(encoding="utf-8"))["features"]:
            pr = f["properties"]
            rows.append(MapZone(level=level, en=pr["en"], ar=pr.get("ar", ""), gov_en=pr.get("gov", pr["en"] if level == "gov" else ""),
                                gov_ar=pr.get("gov_ar", pr.get("ar", "") if level == "gov" else ""), geometry=f["geometry"],
                                original=f["geometry"], source_id=str(pr.get("id", ""))))
    MapZone.objects.bulk_create(rows, batch_size=200)


class Migration(migrations.Migration):
    dependencies = [("listings", "0004_mapzone")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
