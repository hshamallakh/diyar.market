# Diyar.market Android app v2.0.0 (native) — Google Play guide

**Package:** market.diyar.app · **Target SDK:** 36 (Android 16, required for new apps since 31 Aug 2026) · **Min:** Android 7.0
**Files:** `Diyar.market-v2.0.0.aab` (upload to Play) · `Diyar.market-v2.0.0.apk` (install on your own phone to test) · `app-preview/` (screens rendered from test data)

**Needs the website at v3.32.0 or later** (the app talks to its new /api/v1/).

## What the app does (native screens)
- **For sale:** search, filters (region, city, type, price, bedrooms, size, finishing, furniture, reduced price, ready / off-plan, no mortgage), sort, featured first, endless list, save (heart), compare up to 4.
- **Home page:** photo gallery with pinch-zoom, price, how the price is worked out, payment plan, details, units, features, map, papers, seller, similar homes. Buttons: message owner, email owner, share, sales booklet.
- **Map:** every home on OpenStreetMap with price tags.
- **My homes:** totals, overdue and due-soon payments, every property.
  - Each property: overview, payments (mark paid with amount, date, method and reference), photos (upload from the photo picker), documents (upload and open), contacts (call, WhatsApp, email).
  - Properties shared with you.
- **Messages:** conversations with buyers and owners, send messages, make, decline and withdraw offers. Accepting an offer needs your password, so it opens the website page inside the app.
- **More:** saved homes, buyers looking (board, post a request, your requests), brokers & companies, property tax calculator, developers guide, solicitors, language (English / Arabic / phone), notifications, privacy, contact, sign out.
- **Notifications:** new messages and payments falling due (checked about every 15 minutes).
- **Sign in once:** code by email/SMS, filled in automatically from the SMS. An authenticator-app code is also asked when the account uses one. The key is stored encrypted with the Android Keystore and is kept until sign-out.
- A few rarely used things open the website page inside the app, already signed in: editing a property or payment plan, sale settings, profile/security, and accepting an offer.
- **Permissions:** Internet, notifications (asked after sign-in), and storage for downloads on Android 9 and older only. No SMS, contacts, location or camera permission.

## SMS hash
- The hash depends on the signing key. Play re-signs the app with **its** key, so:
  - Test APK (your upload key): `taODZ9wzCA4`
  - Play version: install from Play, open Console → Android app **inside the app**, press "Show this app's SMS hash", copy it into the field and save.

## Step by step
1. **Play Console account** — https://play.google.com/console (US$25 one-off). New *personal* accounts must run a closed test with at least 12 testers for 14 days before production; an *organisation* account (needs a D-U-N-S number) does not.
2. **Create app** → name "Diyar.market", default language English (add Arabic listing), App, Free.
3. **App content** (left menu → Policy → App content):
   - Privacy policy: `https://pm.wf1.com/privacy/`
   - App access: "All or some functionality is restricted". On the site, open Console → Android app and set a **reviewer account** (a demo account) and a **fixed 6-digit code**. Give those two to Google: "Enter the email, press Send me a code, then type the code". Clear both after approval.
   - Ads: No ads.
   - Content rating questionnaire: category "Reference, news, or educational"/"Utility"; answer No to violence, sexuality, gambling, etc. User-to-user messaging: **Yes** (buyers and owners message each other). Result ≈ Everyone/3+.
   - Target audience: 18 and over.
   - News app: No. Government app: No. Financial features: None (it records payments; it doesn't move money). Health: No.
   - **Data safety** (see below).
   - Account deletion URL: `https://pm.wf1.com/delete-account/`
4. **Store listing** (Grow users → Store presence → Main store listing):
   - App icon: `store/icon-512.png` · Feature graphic: `store/feature-graphic-1024x500.png` · Phone screenshots: take 4–8 on your phone once the app runs against the live site (Power + Volume down): For sale, a home, Map, My homes, Messages. `app-preview/` shows the screens from test data (photos don't render there).
   - Short description (≤80): *Homes for sale in Egypt from verified owners, and your instalments tracked.*
   - Arabic short: *بيوت للبيع في مصر من ملاك موثقين وبأسعار عادلة.*
   - Full description: see the end of this file.
   - Category: House & Home. Contact email: your support email. Website: https://pm.wf1.com
5. **Release** → Test and release → Testing → Closed testing (or Internal testing first) → Create release → accept **Play App Signing** → upload `Diyar.market-v2.0.0.aab` → release notes "First release".
6. **After the first upload:**
   - Go to Test and release → App integrity → App signing.
   - Copy **both** SHA-256 fingerprints: the *App signing key* certificate and the *Upload key* certificate (`5E:4A:D0:F4:6D:4A:81:B9:21:CA:E8:0E:B7:08:5B:9F:1B:48:2C:94:4C:86:76:F7:21:3D:F5:4D:38:5D:D7:D8`).
   - Paste them into site Console → Android app, one per line, and save. This makes site links open in the app.
7. Install from the testing link, set the SMS hash (above), and test sign-in by SMS.
8. Promote to Production when the test period is done.

## Data safety answers
- Collects or shares data? **Yes, collects**. Shared with third parties? **No**.
- Encrypted in transit: **Yes**. Users can request deletion: **Yes** (link above).

| Data type | Collected | Optional? | Purpose |
|---|---|---|---|
| Name | Yes | Required | App functionality, Account management |
| Email address | Yes | Required | App functionality, Account management, Security |
| Phone number | Yes | Optional | App functionality (SMS codes), Security |
| User IDs | Yes | Required | Account management |
| Other financial info (payment records the user types in) | Yes | Optional | App functionality |
| Photos | Yes | Optional | App functionality |
| Files and docs | Yes | Optional | App functionality |
| Other in-app messages | Yes | Optional | App functionality |

- Not collected: location, contacts, SMS (the code is only read on the phone and typed into the form), app activity/analytics, advertising or device IDs, health.
- Notifications are created on the phone from the site's data; no push service is used.
- Processing is not ephemeral; data is not used for ads or sold.

## Rebuilding later
Needs Android Studio (or JDK 17+ and the Android SDK).
1. Put `keystore.properties` and `diyar-upload.jks` in the project folder. They are in the separate key zip; keep them private and backed up.
2. Raise `versionCode` and `versionName` in `app/build.gradle.kts`.
3. Run `gradlew bundleRelease`. The output is `app/build/outputs/bundle/release/app-release.aab`.

To change the website, edit `diyar.baseUrl` in `gradle.properties`.

## Full description (English)
Diyar.market — homes for sale in Egypt, listed directly by verified owners.

• Browse apartments, villas, chalets and commercial units across Egypt, on a list or on the map
• Prices that protect what owners really paid: each instalment is valued at the exchange rate on the day it was paid
• Compare homes side by side, see payment plans and download a sales booklet (PDF)
• Owners: keep every property, instalment, receipt and contract in one place, with reminders before payments are due
• Message owners and buyers safely inside the app
• Property tax calculator, buying guides and a directory of solicitors
• Sign in once; codes sent by SMS are filled in for you
• English and Arabic, light and dark mode

## الوصف الكامل (عربي)
ديار ماركت — بيوت للبيع في مصر يعرضها ملاكها الموثقون مباشرة.

• تصفح الشقق والفيلات والشاليهات والوحدات التجارية في كل مصر، كقائمة أو على الخريطة
• أسعار تحمي ما دفعه المالك فعلاً: كل قسط محسوب بسعر الصرف يوم دفعه
• قارن بين البيوت، واطلع على خطط السداد، ونزّل كتيب البيع (PDF)
• للملاك: كل عقاراتك وأقساطك وإيصالاتك وعقودك في مكان واحد مع تذكير قبل مواعيد الدفع
• راسل الملاك والمشترين بأمان داخل التطبيق
• حاسبة الضريبة العقارية وأدلة الشراء ودليل المحامين
• سجّل دخولك مرة واحدة، ورمز الرسالة يُكتب تلقائياً
• عربي وإنجليزي، ووضع فاتح وداكن
