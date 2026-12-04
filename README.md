# Diyar.market

Property platform for Egypt: homes for sale from verified owners, plus a tracker for owners' instalments, receipts and documents.

| Folder | What | Version |
|---|---|---|
| `web/` | Django 5.2 website + JSON API (`/api/v1/`), Docker deployment | 3.32.0 |
| `android/` | Native Android app (Kotlin, Jetpack Compose), uses the website's API | 2.0.0 |

## Website
See `web/README.md`, `web/INSTALL-LOCAL.md` and `web/INSTALL-PRODUCTION.md`.

```bash
cd web
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate && python manage.py runserver
python manage.py test apps          # 112 tests
```

## Android app
Open `android/` in Android Studio, or:

```bash
cd android
./gradlew assembleDebug                      # test build
./gradlew bundleRelease                      # Play Store bundle (needs keystore.properties)
```

- Website address: `diyar.baseUrl` in `android/gradle.properties` (default `https://pm.wf1.com`).
- Release signing: put `keystore.properties` and the upload key next to `settings.gradle.kts` (kept out of Git).
- Google Play steps: `android/PLAY-STORE-GUIDE.md`.

## Not in this repository
`.env`, the database, uploaded media, the Android upload key and the server deploy key.
