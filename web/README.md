# Diyar.market (formerly Properties Management System) — web platform (v3.30.1)

> Testing on a local server first? Follow **INSTALL-LOCAL.md**. Going live on pm.wf1.com? Follow **INSTALL-PRODUCTION.md**.

A multi-user web app for people who own (or are buying) property in Egypt and live abroad.
Every user signs up for free and starts with an empty account; they only ever see their own data.

**Stack:** Django 5.2 (Python 3.13) · PostgreSQL · django-allauth (sign-up, email verification, 2FA, passkeys) ·
server-rendered pages with HTMX · Docker Compose + Caddy (automatic HTTPS) on an IONOS VPS.

## What Phase 1 includes

| Area | Included |
|---|---|
| Landing page | Public home page, module overview, latest listings, English / العربية, light / dark |
| Accounts | Free registration, email verification, profile & contact details, preferences (language, display currency, theme, own £ rate), bank-account nicknames |
| Security | Two-factor sign-in: authenticator app (TOTP), passkeys (Face ID / Windows Hello), recovery codes, or a one-time code by email (on by default). Login rate-limiting, HTTPS-only cookies, HSTS |
| Manage module | Properties, units (flats and villas), purchase / resale / broker, ownership, contacts, payment plans (generate, edit every row, upload Excel/CSV/paste), payment schedule with inline editing and bulk "mark paid", receipts per payment, documents with custom types, photo gallery, combined developments, copy details between properties, overdue / due-soon highlighting, Egyptian property-tax calculator, A4 reports |
| Notifications | Daily email digest of payments due soon and overdue (per-user settings) |
| Sell (first step) | "List for sale" switch per property, asking price, description, choose public photos; public listings page and enquiry form that emails the owner |
| Site admin (v3.1) | `/console/` for staff: pause the website, open/close registration, site name, email (SMTP or Microsoft 365 Graph), SMSEagle, users (suspend, reset 2FA, make admin), run reminders / fetch rates. All stored in the database — no restart |
| v3.1 additions | SMS sign-in codes and SMS reminders via SMSEagle; per-property reminders (payments, maintenance, property tax, own reminders); main currency (£ / € / $ / E£) with other currencies and rates hidden unless switched on; drag-to-reorder dashboard; main contact with call / WhatsApp buttons; demo account (`python manage.py seed_demo`) |
| v3.2 additions | Phone layout (detected automatically on iPhone / Android; switch with “Full site” / “Phone view” in the footer) with bottom navigation; feedback & feature requests with voting, answered from Site admin → Feedback; Location tab map with “Show nearby” toggles (OpenStreetMap) |
| Sell module (v3.5) | Listing checklist (details, units, location, contract, master plan, layout, contacts, 3 photos, profile), seller ID verification by an admin, listing request → admin approval → owner shows / hides it. Price = every payment valued in US$ or £ at the rate on the day it was paid, converted back at today's rate (📈), plus an optional “Over” the admin must allow, minus an optional discount (🏷 amount or %). Buyers also see the remaining installments with the developer |
| v3.6 additions | 6 colour themes × 3 layouts, fonts and corners chosen in Site admin → Appearance (bundled Plus Jakarta Sans / Inter / Cairo, OFL); Egyptian illustrations with admin-uploaded photo overrides; developers guide (14 developers, ~85 projects, official links and hotlines, editable); region & city on properties (auto from the map) and listing filters; approved solicitors with verified-client reviews and contract review / authentication requests (solicitor replies through a private link); property completion % with an admin threshold for listings |
| Your data | Export everything (ZIP with JSON, Excel and all files), Excel-only export, import (from this site or from the offline app), delete account |

## Project layout — one Django app per module

```
config/            settings, URLs
apps/core/         landing page, exchange rates, tax rules, template tags (money formatting)
apps/accounts/     user model, profile & security pages, export / import, email-2FA rule
apps/properties/   the Manage module (models, views, forms, plan import, tests)
apps/listings/     the Sell module (public listings, enquiries)
apps/notifications/ reminder emails (management command)
templates/, static/, locale/ar/   pages, CSS/JS, Arabic translations
deploy/            entrypoint, scheduler, Caddyfile
```

To add a module (e.g. *Maintain*): `python manage.py startapp maintain apps/maintain`, add it to
`INSTALLED_APPS` and `PMS_MODULES` in `config/settings.py`, include its URLs in `config/urls.py`.

## Run it locally

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate && python manage.py load_rates
python manage.py createsuperuser          # your admin login
python manage.py runserver                # http://localhost:8000  (emails print to the console)
python manage.py test apps                # 14 tests: isolation between users, 2FA, imports, reminders…
```

## Deploy on an IONOS VPS

1. **Server:** an IONOS VPS / Cloud Server with Ubuntu 24.04, 2 vCPU, 4 GB RAM and 80 GB SSD is plenty to start.
   In the IONOS panel, open ports 22, 80 and 443 in the server's firewall policy.
2. **Domain:** in IONOS → Domains & SSL → DNS, point an `A` record for `@` and `www` to the server's IP.
3. **Mailbox:** create e.g. `no-reply@yourdomain` in IONOS Email. Use the SMTP server, port and login that IONOS shows
   for that mailbox (for IONOS UK this is normally `smtp.ionos.co.uk`, port 587, STARTTLS).
4. **Install Docker** on the server:
   ```bash
   curl -fsSL https://get.docker.com | sh
   ```
5. **Copy the project** to `/opt/pms` (git clone or upload the ZIP), then:
   ```bash
   cd /opt/pms && cp .env.example .env && nano .env      # domain, secret key, DB password, SMTP
   python3 -c "import secrets;print(secrets.token_urlsafe(50))"   # use as DJANGO_SECRET_KEY
   docker compose up -d --build
   docker compose exec web python manage.py createsuperuser
   ```
   Caddy obtains the HTTPS certificate automatically once DNS points at the server.
6. **Backups:** `crontab -e` and add `15 2 * * * cd /opt/pms && sh scripts/backup.sh >> backup.log 2>&1`.
   Copy the `backups/` folder off the server regularly (IONOS backup add-on, or rsync to another machine).
7. **Updates:** upload the new code, then `docker compose up -d --build` (migrations run automatically).

The `scheduler` container fetches exchange rates and sends reminder emails every day at 07:00 (Europe/London).

## Moving your existing data in

1. Open **Properties Management System v2.8.0.html** (the offline app), unlock it, and choose
   **⋯ Data → Export for the web platform (.json)**.
2. Register on the website, then go to **Your account → Your data → Import** and upload that file.
3. Delete the exported `.json` file afterwards — it is not encrypted.

Properties, units, contacts, purchase details, payment plans, receipts, documents, photos, bank-account nicknames,
custom payment / document types and combined developments all come across. Listings are never published by an import.

## Before opening to the public

- Add a **privacy policy and terms of use** (you will hold other people's personal and financial data — UK GDPR applies
  to you as a UK-based controller). Get them reviewed by a lawyer.
- Keep `DJANGO_DEBUG=0`, a long random `DJANGO_SECRET_KEY`, and regular off-server backups.
- Create your own admin account with an authenticator app turned on.
- SMS codes: add later with a provider such as Twilio Verify (paid per message).
