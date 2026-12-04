import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.core.models import ExchangeRate

from apps.core.fxhistory import GBP_USD, gbp_egp_monthly

# 2022-01..2024-02 were published before; 2019-2021 derived from the US$ tables. The daily series wins where it exists.
MONTHLY_APPROX = {**gbp_egp_monthly(), **{"2022-01": 21.2, "2022-02": 21.2, "2022-03": 22.4, "2022-04": 23.6, "2022-05": 23.1,
                  "2022-06": 23.0, "2022-07": 22.7, "2022-08": 22.8, "2022-09": 21.9, "2022-10": 23.2, "2022-11": 28.8,
                  "2022-12": 30.0, "2023-01": 35.1, "2023-02": 36.9, "2023-03": 37.6, "2023-04": 38.6, "2023-05": 38.6,
                  "2023-06": 38.9, "2023-07": 39.9, "2023-08": 39.2, "2023-09": 38.3, "2023-10": 37.7, "2023-11": 38.3,
                  "2023-12": 39.2, "2024-01": 39.2, "2024-02": 38.9}}


class Command(BaseCommand):
    help = "Load the bundled exchange-rate history: daily £→E£ from March 2024, monthly approximations (£ and $) back to 2019."

    def handle(self, *args, **opts):
        here = Path(__file__).resolve().parents[2]
        daily = json.loads((here / "daily.json").read_text())
        fx = json.loads((here / "fx.json").read_text())
        start = date.fromisoformat(daily["start"])
        objs = [ExchangeRate(date=date.fromisoformat(m + "-01"), egp=Decimal(str(v)), approx=True,
                             usd=Decimal(str(GBP_USD[m])) if m in GBP_USD else None)
                for m, v in sorted(MONTHLY_APPROX.items()) if m < daily["start"][:7]]
        for i, v in enumerate(daily["r"]):
            if v:
                objs.append(ExchangeRate(date=start + timedelta(days=i), egp=Decimal(str(v))))
        last = objs[-1]
        for k in ("usd", "eur", "aed", "sar"):
            setattr(last, k, Decimal(str(fx[k])))
        ExchangeRate.objects.bulk_create(objs, update_conflicts=True, unique_fields=["date"],
                                         update_fields=["egp", "approx", "usd", "eur", "aed", "sar"])
        self.stdout.write(self.style.SUCCESS(f"Loaded {len(objs)} rates."))
