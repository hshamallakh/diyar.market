import time
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management import call_command
from django.core.management.base import BaseCommand

from apps.siteadmin.models import SiteSettings


class Command(BaseCommand):
    help = "Runs forever: once a day, at the hour set in Site admin, fetch exchange rates and send reminders."

    def handle(self, *args, **opts):
        tz = ZoneInfo("Europe/London")
        last = None
        self.stdout.write("Scheduler started.")
        while True:
            now = datetime.now(tz)
            try:
                hour = SiteSettings.get().reminder_hour
            except Exception:  # noqa: BLE001
                hour = 7
            if now.hour == hour and last != now.date():
                last = now.date()
                for cmd in ("fetch_rates", "send_reminders"):
                    try:
                        call_command(cmd)
                    except Exception as e:  # noqa: BLE001
                        self.stderr.write(f"{cmd} failed: {e}")
            time.sleep(60)
