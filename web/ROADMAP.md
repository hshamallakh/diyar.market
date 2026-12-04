# Roadmap — module by module

Each module is a separate Django app under `apps/`, switched on in `PMS_MODULES` when ready.

## ✅ Phase 1 (this release, v3.0.0)
Landing page, free registration, email verification, 2FA (authenticator / passkey / email code), profile,
Manage module (everything from the offline app), email reminders, simple public listings, export / import, dark mode, Arabic.

## ✅ v3.1.0
Site admin console (pause site, email/SMS settings, users), SMS codes and reminders via SMSEagle, per-property reminders
(payments, maintenance, tax, custom), currency preferences, dashboard ordering, contact quick actions, demo account.

## ✅ v3.2.0
Phone layout, feedback & feature requests, map with nearby places in the Location tab.

## ✅ v3.5.0 — Sell module, step 1
Listing checklist, seller verification, admin approval, inflation-protected valuation (US$ / £), Over (admin-allowed), discounts, demo listings.

## ✅ v3.6.0
Themes & layouts, Egypt artwork, developers guide, region filters, approved solicitors & reviews, contract review requests, completion score.

## Phase 2 — Sell (full service, 1% commission)
- **Listing preparation:** a checklist per property before it can go live — photos, video tour, floor plan,
  and verified documents. Owners upload; an admin (you) reviews and approves.
- **Egyptian documents:** sale contract, proof of payments / developer clearance (مخالصة), maintenance clearance,
  title registration (شهر عقاري) where available, power of attorney (توكيل) for sellers or buyers abroad.
- **European / US side:** buyer identity checks (KYC) and anti-money-laundering checks, which apply to you
  as an intermediary in the UK — needs proper legal and compliance advice before launch.
- **Online process:** offers, accepted-offer status, document exchange, e-signatures, and the 1% commission invoice.
  Payments between buyer and seller (escrow) are regulated — integrate a licensed provider rather than holding money.
- **Media storage:** move photos and videos to S3-compatible object storage (e.g. IONOS Object Storage).

## Phase 3 — Area insights (in the Location tab and on listings)
- **Nearby places** (schools, nurseries, hospitals, pharmacies, supermarkets, mosques, churches): OpenStreetMap
  data via the Overpass API (free, attribution required) or Google Places API (paid per request).
- **Internet:** list of providers by area (WE, Vodafone, Orange, e&) and typical speeds. Public speed datasets
  often have non-commercial licences — check before using, or collect speed tests from your own users.
- **Utility bills:** no public API exists. Let owners record their monthly electricity, gas and water bills,
  then show anonymous averages per compound once enough owners contribute.

## Phase 4 — Maintain
Maintenance requests with photos, contractors and quotes, service-charge tracking per year,
handover snag lists, and reminders for renewals (insurance, club membership).

## Later
WhatsApp reminders, installable mobile app (PWA), shared access for family members,
multi-currency bank-account tracking, and an admin dashboard for listings and enquiries.
