# Go live on https://pm.wf1.com (step by step)

For your Docker server that already runs n8n and Ollama. The app uses no GPU and needs about 1 GB RAM.
It runs in its own Docker project (`pms`) with its own database, so it never touches n8n or Ollama.

## 1. See what already uses ports 80 and 443
```bash
sudo ss -ltnp | grep -E ':(80|443) '
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
```
Pick **one** mode from what you see:

| What you see on 80/443 | Mode | Compose file |
|---|---|---|
| Nothing | **A** — the app's own Caddy gets the Let's Encrypt certificate | `docker-compose.yml` |
| A `traefik` container (n8n's official setup) | **C** — Traefik routes pm.wf1.com and gets the certificate | `docker-compose.traefik.yml` |
| nginx, Nginx Proxy Manager, Caddy or another proxy | **B** — your proxy forwards to the app on `127.0.0.1:8090` | `docker-compose.proxy.yml` |

In the commands below, replace `<file>` with your compose file.

## 2. Give the app its own static IP and point pm.wf1.com at it (GoDaddy)
Pick one of your static IPs for the app, then set it up **one** of these two ways:
- **On the server** (the server has the public IP directly, e.g. via netplan): add it as an extra address,
  check with `ip -4 addr`, and put that IP in `BIND_IP` in `.env`.
- **On the router/firewall** (server only has a LAN IP like 192.168.x.x): forward TCP 80, TCP 443 and UDP 443
  from that public IP to the server's LAN IP, and put the server's **LAN IP** in `BIND_IP`.

Then:
1. Test what the outside sees later with `curl -4 --interface <BIND_IP> ifconfig.me` (server-side case).
2. GoDaddy → **My Products → wf1.com → DNS → Add New Record**: Type `A`, Name `pm`, Value = the app's static IP, TTL 1 hour.
3. Check (can take a few minutes): `nslookup pm.wf1.com` must show that IP.
4. **If the server is at home/office behind a router:** forward TCP **80** and **443** to the server's local IP.
   Let's Encrypt must reach port 80 or 443 from the internet; without that the certificate cannot be issued.
5. Firewall on the server (if ufw is on): `sudo ufw allow 80/tcp && sudo ufw allow 443/tcp`

## 3. Copy the project to the server
```bash
scp "Properties Management System web v3.0.3.zip" user@SERVER:/tmp/
# on the server:
sudo mkdir -p /opt && cd /opt
sudo unzip "/tmp/Properties Management System web v3.0.3.zip"
sudo mv pms-web pms && sudo chown -R $USER:$USER /opt/pms && cd /opt/pms
```
Already have the local test copy in /opt/pms? Unzip the new version over it; the steps below replace `.env`.

## 4. Settings
```bash
cp .env.production.example .env
python3 -c "import secrets;print(secrets.token_urlsafe(50))"   # secret key
python3 -c "import secrets;print(secrets.token_urlsafe(24))"   # database password
nano .env
```
Fill the lines marked `CHANGE`: `ACME_EMAIL`, `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, and the mailbox
(`EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`). Domain lines are already set to pm.wf1.com.
- Mode C: check the Traefik network and resolver names match yours:
  `docker network ls` (set `TRAEFIK_NETWORK`) and `grep -r certresolver ~/n8n* /opt/n8n* 2>/dev/null` (set `TRAEFIK_CERTRESOLVER`; n8n's default is `mytlschallenge`).
- Mode B: port 8090 taken? Change `APP_PORT`.

Then lock the file: `chmod 600 .env`

## 5. Start
```bash
docker compose -f <file> up -d --build
docker compose -f <file> ps
docker compose -f <file> logs -f web        # wait for "Listening at: http://0.0.0.0:8000", Ctrl+C
```
- **Mode A:** `docker compose logs caddy | grep -i certificate` → should say "certificate obtained successfully".
- **Mode C:** nothing else to do; Traefik picks up the labels and requests the certificate.
- **Mode B (nginx):**
  ```bash
  sudo cp deploy/nginx-pm.wf1.com.conf /etc/nginx/sites-available/pm.wf1.com
  sudo ln -s /etc/nginx/sites-available/pm.wf1.com /etc/nginx/sites-enabled/
  sudo nginx -t && sudo systemctl reload nginx
  sudo certbot --nginx -d pm.wf1.com
  ```
  **Mode B (Nginx Proxy Manager):** Add Proxy Host → domain `pm.wf1.com`, scheme `http`, forward host = server's LAN IP
  (or `host.docker.internal`), port `8090`, Block common exploits on → SSL tab: request a new Let's Encrypt certificate,
  Force SSL, HTTP/2. If NPM can't reach it, set `APP_PORT_BIND=0.0.0.0` in `.env` and block 8090 from outside with ufw.

Open **https://pm.wf1.com** — you should see the landing page with a padlock.

## 6. Your admin account and data
```bash
docker compose -f <file> exec web python manage.py createsuperuser
```
1. Register on the site with the email you want to use day to day (verification code arrives by email).
2. **Your account → Security:** set up an authenticator app and save the recovery codes.
3. Offline app v2.8.0 → **⋯ Data → Export for the web platform (.json)** → on the site **Your data → Import**.
   Delete the .json afterwards.
4. Test email: `docker compose -f <file> exec web python manage.py send_reminders --dry-run`

## 7. Backups (nightly at 02:15)
```bash
crontab -e
15 2 * * * cd /opt/pms && COMPOSE_FILE=<file> sh scripts/backup.sh >> backup.log 2>&1
```
Copy `/opt/pms/backups/` to another machine or cloud storage regularly.

## Everyday commands (in /opt/pms)
| What | Command |
|---|---|
| Update to a new version | unzip over /opt/pms (keep `.env`), then `docker compose -f <file> up -d --build` |
| Restart | `docker compose -f <file> restart` |
| Errors | `docker compose -f <file> logs --tail 100 web` |
| Health check | `curl -s https://pm.wf1.com/healthz` |

## Troubleshooting
- **No certificate / browser warning:** DNS not pointing at the server yet, or port 80/443 not forwarded.
  Mode A: `docker compose logs caddy`. Mode C: `docker logs <traefik container>`.
- **Port 80/443 "address already in use" (Mode A):** something else owns those ports — use Mode B or C.
- **Bad Request (400):** `DJANGO_ALLOWED_HOSTS` must be `pm.wf1.com`.
- **CSRF verification failed:** `DJANGO_CSRF_TRUSTED_ORIGINS` must be `https://pm.wf1.com`.
- **Endless redirect loop (Mode B):** your proxy must send `X-Forwarded-Proto: https` (the nginx file above does).
- **Emails not arriving:** check `EMAIL_*` in `.env`, then `docker compose -f <file> logs web | grep -i smtp`.

## Keep n8n, Ollama and Open WebUI private
They publish ports on `0.0.0.0`, so if a public IP is set directly on this server they are reachable from the internet
on that IP too (Ollama's API has no login). Either bind them to the LAN IP in their own compose files
(e.g. `"192.168.1.20:11434:11434"`), or block them on the public IPs:
```bash
sudo iptables -I DOCKER-USER -d <APP_PUBLIC_IP> -p tcp -m multiport --dports 11434,5678,3000 -j DROP
```
(The DOCKER-USER chain is needed because Docker's published ports bypass ufw.)

## Upgrading to a new version
One command does everything (database backup, copy, rebuild, wait, show the version):
```bash
diyar-update                    # installs the newest "Properties Management System web v*.zip" in your home folder, /home/qe, Downloads or /tmp
diyar-update /path/to/file.zip  # or name the file
diyar-update --photos           # also fill empty photo places afterwards
diyar-update --rollback         # put back the code from before the last update
```
First time only, to create the `diyar-update` command (the old name `pms-update` keeps working): `sudo bash /opt/pms/scripts/update.sh --install`
(if your user cannot write to /opt/pms, run it as `sudo pms-update`).

By hand, if you prefer:
```bash
cd /tmp && rm -rf pmsnew && unzip -q "/home/qe/Properties Management System web vX.Y.Z.zip" -d pmsnew
cp -a /tmp/pmsnew/pms-web/. /opt/pms/        # your .env is not in the zip, so it is kept
cd /opt/pms && docker compose up -d --build   # database changes are applied automatically
docker compose logs --tail 20 web
```

### After upgrading to v3.1.0
1. **Site admin:** sign in with your admin account and click ⚙ (top right), or open https://pm.wf1.com/console/.
2. **Email:** Site admin → Email → choose *Microsoft 365* (recommended for wf1.com) and follow the steps on that page,
   or *SMTP server*. Save, then **Send test**.
3. **SMS:** Site admin → SMS → tick *SMS enabled*, address of your SMSEagle (e.g. `https://10.10.10.60`), API v2 and the
   access token from the SMSEagle web interface (Users → API). Save, then **Send test**.
4. **Your sign-in:** Your account → Security → verify your mobile, then pick *Text me a code*, or set up
   Google / Microsoft Authenticator.
5. **Demo account:** `docker compose exec web python manage.py seed_demo` creates **test@wf1.com** / `$$$Test$$$`
   with four sample properties. Run it again any time to reset it. Suspend it in Site admin → Users when you don't need it.
6. **Reminder time:** Site admin → Site → *send reminders at* (default 07:00 UK time).

### After upgrading to v3.2.0
- Open the site on your phone: the phone layout appears automatically (bottom bar: Home, Payments, ＋, For sale, More).
  “Full site” at the bottom of any page switches back; “Phone view” on a computer switches to it.
- Feedback: users click 💬 (top bar) or More → Feedback & ideas. You answer in Site admin → 💬 Feedback; the reply is emailed.
  New messages are emailed to the support email in Site admin → Site (or to all admins if it is empty).
- Location tab → Show nearby uses OpenStreetMap through the server. The server must be able to reach
  overpass-api.de (change the server in Site admin → Site if needed). Results are cached for 14 days. Test: `docker compose exec web python manage.py test_nearby`

### After upgrading to v3.7.0
- New sign-in and registration pages (photo panel, show-password eye, password strength bar) and a new multi-column footer — nothing to set up.
- **New look:** Site admin → Appearance → colour theme **Night & gold** and layout **Showcase — big home page, dark header**. Pick both for the new style; switch back any time.
- **Your own photos:** Site admin → Appearance → Photos now has extra places: *Sign-in & register pages*, *Page footer*, *Luxor & Upper Egypt*, *Villas & pools*, *Apartments & compounds*, *Interiors*. Until you upload one, a built-in illustration is used.

### After upgrading to v3.8.0 (real photos)
- Fill the site with real photos of Egypt: `docker compose exec web python manage.py fetch_photos`
  (or Site admin → Appearance → Photos → **Fill every empty place with real photos**). The server must be able to reach
  `commons.wikimedia.org` and `upload.wikimedia.org`. Only freely licensed photos are used; photographers are credited at /photo-credits/.
- Not happy with one? Appearance → Photos → **Choose a photo** under that place, or upload your own. `fetch_photos --replace` starts over.

### After upgrading to v3.9.0 (Aqar theme, new emails)
- **Aqar theme:** Site admin → Appearance → colour theme **Aqar — paper, night & gold**. It brings its own fonts, header, home page,
  footer and phone menu; the *Layout* choice is ignored on the home page while it is selected. It looks best with real photos (`fetch_photos`, v3.8.0).
- **Emails:** every email now uses one design automatically. See it in Site admin → Email → *See the email design*.

### After upgrading to v3.10.0
- The theme added in v3.9.0 is now called **Sahel — sand, deep teal & copper** and has its own look (different colours, fonts,
  button shapes and home page sections). If you had already selected it, it stays selected; otherwise choose it in Site admin → Appearance.
- Emails use the same teal and copper colours.

### After upgrading to v3.11.0
- **Nearby places from Google (optional, recommended for Egypt):** Google Cloud Console → create a project → enable **Places API (New)** →
  Credentials → create an API key (restrict it to *Places API (New)* and to this server's public IP). Then Site admin → Site →
  *nearby places come from* = **Google Places**, paste the key, Save. Google gives a monthly free allowance; results are saved for 14 days
  so each property/category/distance is only looked up once in that time. If Google fails, the map falls back to OpenStreetMap and shows why.
- Universities were added to *Show nearby*.

### After upgrading to v3.12.0 (Google Maps only)
- When *nearby places come from* = **Google Places** and a key is saved, the Location tab uses Google Maps only — OpenStreetMap is not loaded.
- In Google Cloud enable **Maps JavaScript API** (the map, in the browser) and **Places API (New)** (nearby places, from the server).
- A key restricted by IP address cannot draw the map. Use a second key restricted to *Maps JavaScript API* and the website
  `https://pm.wf1.com/*`, pasted as the map key — or one key with no IP restriction.
- Site admin → Site → **Test the Google key now** checks the server key.

### After upgrading to v3.13.0 (Pexels photos)
- Get a free API key at https://www.pexels.com/api/ and paste it in Site admin → Appearance → *Pexels API key*, then Save.
- `docker compose exec web python manage.py fetch_photos --source pexels --replace` replaces every site photo with a modern, new-build
  photo from Pexels (or use the button in Appearance → Photos). The server must reach `api.pexels.com` and `images.pexels.com`.
- Listings without their own photos show a matching stock photo labelled "Illustrative photo".

### After upgrading to v3.13.1
- New: `pms-update` installs future versions in one step. Create the command once: `sudo bash /opt/pms/scripts/update.sh --install`

### After upgrading to v3.14.0 (security hardening)
- Nothing to configure if you use the supplied Caddy / nginx / Traefik setup (one proxy in front of the app).
  If the app is ever reached with no proxy, add `PMS_PROXY_COUNT=0` to `.env`; with two proxies in a row, `PMS_PROXY_COUNT=2`.
- The site now refuses to start in production with a missing or placeholder `DJANGO_SECRET_KEY`.
- Admin accounts must have a second sign-in step switched on (Your account → Security) to open the admin pages.
- Uploads accept pictures, PDFs and office documents only. Web pages, SVG and programs are refused.
- See SECURITY.md for what was reviewed and the server-side checklist.

### After upgrading to v3.15.0 (sharing, main picture)
- Share a property: open it → **Sharing** tab → enter the other person's email. They see it under "Shared with me" after signing in with that address.
- Main picture: property → **Photos** → **☆ Set as main** on the photo you want.

### After upgrading to v3.16.0 (more property details)
- Property → **Overview** has new boxes: contract date, view, number of lifts, number of floors, and a tick-list of what the building or compound offers.
- Property → **Units**: garden area and roof / terrace area.
- Property → **Photos**: a description under each photo (with suggestions), and **☆ Set as main**.
- Property → **Sell / listing**: "the price is negotiable" and "today's price of the same unit from the developer".
- To refresh the demo account with the new details: `docker compose exec web python manage.py seed_demo`

### After upgrading to v3.17.0 (sign-in code by text)
- On the "enter the code" step after your password, people with a verified mobile number see **Text the code to +44•••123**.
- It needs SMS switched on (Site admin → SMS) and the person's mobile verified (Your account → Security → verify mobile).

### After upgrading to v3.18.0
- **Shorter home page:** Site admin → Appearance → *Home page* → untick the sections you don't want → Save.
- **Code by text:** the "Text the code to…" button appears on the code page when SMS is switched on (Site admin → SMS) and your account has a
  mobile number (Your account → Profile). It no longer needs the number to be verified first.

### After upgrading to v3.19.0 (messages, brochure)
- **Messages:** buyers press *Message the owner* on a listing (they must be signed in with a confirmed email). Both sides find the
  conversation under **Messages** in the top menu. Offers are accepted with the account password. *Print the record* gives the full
  time-stamped record with its fingerprints. Recorded conversations are never deleted, so a property or account that has them cannot be deleted.
- **Brochure:** property → **📄 Brochure** (in the photo banner). Choose English, Arabic or both, then print / save as PDF, or create a share link.
- **Share with family (view only):** property → **👥 Share** (in the photo banner), or the **Sharing** tab.

### After upgrading to v3.20.0 (new name: Diyar.market)
- The site now calls itself **Diyar.market** everywhere (header, emails, brochure, records). If you had typed your own site name
  in Site admin → Site, it is kept; otherwise it changes automatically.
- New versions are delivered as `Diyar.market web vX.Y.Z.zip`. `pms-update` finds both the old and the new file names
  (after this update has replaced the script; for this one update give the path: `pms-update "/home/qe/Diyar.market web v3.20.0.zip"`).
- **Copy to another property** now also copies photos (with descriptions and main picture) and documents, and can create a new property as a copy.
- **Moving to the diyar.market web address** (optional, when the domain is yours): see "Switching the web address" below.

### Switching the web address to diyar.market
1. At your domain registrar add A records: `diyar.market` and `www.diyar.market` → your public IP (the one pm.wf1.com uses).
2. In `/opt/pms/.env` change these lines (keeping pm.wf1.com means old links keep working):
   ```
   DOMAIN=diyar.market, www.diyar.market, pm.wf1.com
   SITE_URL=https://diyar.market
   DJANGO_ALLOWED_HOSTS=diyar.market,www.diyar.market,pm.wf1.com
   DJANGO_CSRF_TRUSTED_ORIGINS=https://diyar.market,https://www.diyar.market,https://pm.wf1.com
   DEFAULT_FROM_EMAIL=Diyar.market <no-reply@diyar.market>
   ```
3. `cd /opt/pms && docker compose up -d` — Caddy gets certificates for the new names by itself.
4. Passkeys are tied to the web address: people who sign in with a passkey must add a new one once on diyar.market.
5. Sending email from @diyar.market needs that domain set up with your email provider (SPF/DKIM), otherwise keep the wf1.com sender.

### After upgrading to v3.32.0 (API for the native Android app)
- New /api/v1/ used by the Android app 2.x: listings, saved homes, compare, map, my properties, payments, photos and documents, messages, tax calculator, guides, solicitors and requests.
- App sign-in: a 6-digit code by email (and SMS when the member's mobile is verified); members with an authenticator app also enter its code. Each phone gets its own key, which stops working when the member signs out, changes password or is suspended.
- Console → Android app: a Google Play reviewer account with a fixed sign-in code (Google's reviewers can't receive codes). Use a demo account and clear it after the review.
- Run the update as usual (new database tables are created automatically).

### After upgrading to v3.31.0 (Android app support)
- New pages Google Play needs: /privacy/ (privacy policy) and /delete-account/ (how to delete an account). Both are linked in the footer.
- Console → Android app: Google Play link, package name, signing-key fingerprints (served at /.well-known/assetlinks.json so site links open in the app), the app's SMS hash and how long the app keeps members signed in (365 days by default).
- Sign-in codes are now 6 digits (Console → SMS to go back to 8 letters), because phones only auto-fill codes with digits.
- When the app's SMS hash is set, code texts end with two lines: the hash, then "@pm.wf1.com #123456".

### After upgrading to v3.30.0 (version hidden, SMS auto-fill, photo viewer, questions by property kind, trust section)
- The version number is now hidden from visitors and members; admins still see it after signing in (Console → Appearance to show it again).
- Code texts now end with a line like "@pm.wf1.com #123456" so Android and iPhone can offer to fill in the code. The address must match SITE_URL in .env.
- Console → Appearance → Certificates & memberships: add only certificates you really hold; they show in the new home page "Trust & security" section.

### After upgrading to v3.29.0 (fuller sales booklet)
- The booklet now writes a short note about the home, lists its selling points ("Why this home"), shows a reduced-price badge and a "What it costs you" page, and every inside page has a faint Diyar.market watermark.
- The more an owner fills in (finishing, view, garden, papers, developer's price today, "open to offers"), the more selling points appear.

### After upgrading to v3.28.0 (sales booklet PDF)
- This update installs the PDF engine (WeasyPrint and its fonts) inside the app container, so the first rebuild takes a few minutes longer.
- Each property now has "📘 Sales booklet (PDF)" (property page header, and the Brochure page in English or Arabic). The old table report is still there as "Payment statement".
- The booklet's payment-plan page and the contact page follow the two ticks on the Brochure page ("Show the payment plan", "Show my name and phone").

### After upgrading to v3.27.0 (upload your own site photos and crop them)
- Console → Appearance → Photos → "Upload my own photo": pick the place and a file; a crop frame in the right shape opens. Drag/zoom, then "Use this crop".
- Every photo in use (uploaded or picked from Pexels/Wikimedia) now has "✂ Adjust crop". The full original is kept, so you can re-crop any time or go back to the whole photo.

### After upgrading to v3.26.0 (Pexels as a source for the site photos)
- Console → Appearance → Photos: choose Pexels or Wikimedia Commons as the source. Pexels needs the free API key (pexels.com/api) saved in the box above.
- "Pexels search for the site photos" is pre-filled with "egyptian real estate"; you can paste any pexels.com search link there, or paste a search/photo link into the photo picker.

### After upgrading to v3.25.0 (Pexels photos for properties)
- Needs the free Pexels API key in Console → Appearance (same key as for the site photos). Members then see "Find photos on Pexels" on each property's Photos tab.
- Switch it off for members with Console → Appearance → "let members add Pexels photos to their own properties".
- Pexels photos are always shown to buyers as "Illustrative photo — photographer / Pexels".

### After upgrading to v3.24.0 (text size, menu order, bigger property details)
- Text is now one size larger by default. Change it in Console → Appearance → "text size" (Normal, Large, Larger, Largest).
- Console → Appearance → "Top menu": tick which links members see and number their order. Default: Dashboard, For sale, Property tax calculator, Guides, Solicitors, Inbox, Payments.
- Console → Appearance → "property details on the cards": words ("3 bedrooms", "353 m²") or icons with numbers. Percentages are pie charts.

### After upgrading to v3.23.0 (map choice, zone editor, hide version)
- Console → Site → "maps are drawn by": Google Maps or OpenStreetMap, for every map on the site. It is separate from "nearby places come from". If you used Google before, it stays on Google.
- Console → 🗺 Map zones: rename, reshape, hide or reset the governorates and city zones, or draw new ones (e.g. New Capital districts). Changes show on the public map within seconds.
- Console → Appearance → "show the version number to visitors" (admins always see it).
- Console → Site → how long "Feature" lasts, and how many homes buyers can compare.

### After upgrading to v3.22.1 (Google map of Egypt)
- With Console → Site → "nearby places come from" = Google Places and a key saved, the map of Egypt (Map page and home page) is drawn by Google Maps, like the Location tab. Otherwise it stays on OpenStreetMap.
- The browser key must have Maps JavaScript API enabled and allow your website address (https://pm.wf1.com/* — and https://diyar.market/* when you switch).

### After upgrading to v3.22.0 (Arabic SMS, emails in each member's language, interactive map)
- Nothing to change on the SMSEagle device: the app now sends Arabic texts as Unicode itself. Send a test from Console → SMS.
- Emails (reminders, messages, sign-in codes, approvals, solicitor updates) now go out in the language each member chose in their profile.
- The home page has a new "Interactive map of Egypt" section; switch it off in Console → Appearance → home page sections if you don't want it.

### After upgrading to v3.21.0 (features from aqargate / aqaratgate)
- Database changes are applied automatically (new property fields, broker/company profile fields, new Requests table).
- Console → Listings → Approved: "☆ Feature for 14 days" puts a home first in the list with a ★ Featured badge.
- Console → 📣 Requests: buyers' requests and service calls (valuation, finance, tanazul, papers). New ones are also emailed to admins.
- New public pages: /listings/map/, /listings/compare/, /listings/agents/, /requests/.
- Brokers and companies appear in the directory once they tick "show me in the brokers & companies directory" in their profile.

### After upgrading to v3.20.1 (update command)
- The update command is now called `diyar-update`; `pms-update` keeps working. Create the new name once:
  `sudo bash /opt/pms/scripts/update.sh --install`
- `diyar-update --check` shows which zip it would install without changing anything.
- After a successful update the zip is moved to `/opt/pms/backups/zips/` (last 5 kept), so the same file is never offered twice.
- It now also looks in every user's home and Downloads folder, and warns before installing an older version over a newer one.
