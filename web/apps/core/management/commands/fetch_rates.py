import json
import urllib.request
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand

from apps.core.models import ExchangeRate

URLS = ["https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/gbp.min.json",
        "https://latest.currency-api.pages.dev/v1/currencies/gbp.min.json"]


class Command(BaseCommand):
    help = "Fetch today's GBP rates (run daily from cron)."

    def handle(self, *args, **opts):
        for url in URLS:
            try:
                with urllib.request.urlopen(url, timeout=20) as r:
                    j = json.loads(r.read())
                g = j["gbp"]
                d = date.fromisoformat(j.get("date") or date.today().isoformat())
                ExchangeRate.objects.update_or_create(date=d, defaults={
                    "egp": Decimal(str(g["egp"])), "usd": Decimal(str(g["usd"])), "eur": Decimal(str(g["eur"])),
                    "aed": Decimal(str(g["aed"])), "sar": Decimal(str(g["sar"])), "approx": False})
                self.stdout.write(self.style.SUCCESS(f"{d}: £1 = E£{g['egp']}"))
                return
            except Exception as e:  # noqa: BLE001
                self.stderr.write(f"{url}: {e}")
        self.stderr.write("Could not fetch rates.")
