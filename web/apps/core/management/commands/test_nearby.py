import json
import urllib.parse
import urllib.request

from django.core.management.base import BaseCommand

from apps.core import nearby
from apps.siteadmin.models import SiteSettings


class Command(BaseCommand):
    help = "Check which OpenStreetMap (Overpass) servers answer from this server."

    def handle(self, *args, **opts):
        conf = SiteSettings.get()
        from apps.core.nearby import build_query, check
        q = build_query(30.0444, 31.2357, "restaurants", 2000)
        for url in nearby.mirrors(conf):
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({"data": q}).encode(), headers=nearby._headers(conf))
                with urllib.request.urlopen(req, timeout=30) as r:
                    j = check(json.loads(r.read()))
                self.stdout.write(self.style.SUCCESS(f"OK   {url}  ({len(j.get('elements', []))} restaurants & cafés within 2 km of central Cairo)"))
            except Exception as e:  # noqa: BLE001
                self.stdout.write(self.style.ERROR(f"FAIL {url}  {getattr(e, 'code', '') or e}"))
