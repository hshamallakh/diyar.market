#!/bin/sh
# Daily jobs (exchange rates + reminders) at the hour chosen in Site admin → Site (UK time).
exec python manage.py run_scheduler
