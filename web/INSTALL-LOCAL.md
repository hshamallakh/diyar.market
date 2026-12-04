# Install on a local test server (step by step)

For a Linux server on your network (Ubuntu 22.04/24.04 or Debian 12), with 2 GB RAM or more.
The site runs over plain http on port 8080, so no domain or certificate is needed.
In the examples the server's address is `192.168.1.50`; use your own.

## 1. Find the server's IP address
```bash
hostname -I
```

## 2. Install Docker (skip if `docker --version` already works)
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER      # then log out and back in
docker --version && docker compose version
```

## 3. Copy the project to the server
From your PC (PowerShell or terminal), in the folder with the ZIP:
```bash
scp "Properties Management System web v3.0.1.zip" user@192.168.1.50:/tmp/
```
(Or use WinSCP.) Then on the server:
```bash
sudo apt-get install -y unzip
sudo mkdir -p /opt && cd /opt
sudo unzip "/tmp/Properties Management System web v3.0.1.zip"
sudo mv pms-web pms && sudo chown -R $USER:$USER /opt/pms
cd /opt/pms
```

## 4. Create the settings file
```bash
cp .env.local.example .env
python3 -c "import secrets;print(secrets.token_urlsafe(50))"     # copy the output
nano .env
```
Change the lines marked `CHANGE`:
- `SITE_URL=http://192.168.1.50:8080`
- `DJANGO_SECRET_KEY=` the long string you just generated
- `DJANGO_CSRF_TRUSTED_ORIGINS=http://192.168.1.50:8080`

Save with Ctrl+O, Enter, Ctrl+X. Port 8080 already in use? Change `HTTP_PORT` and the port in both URLs.

## 5. Build and start
```bash
docker compose -f docker-compose.local.yml up -d --build
```
The first build takes a few minutes. Then check that all four containers are running:
```bash
docker compose -f docker-compose.local.yml ps
docker compose -f docker-compose.local.yml logs -f web     # Ctrl+C to stop watching
```
You should see `Listening at: http://0.0.0.0:8000` in the web log.

## 6. Create your admin account
```bash
docker compose -f docker-compose.local.yml exec web python manage.py createsuperuser
```
This is for the admin panel at `http://192.168.1.50:8080/admin/`.

## 7. Open the site and register
1. Open `http://192.168.1.50:8080` from any device on your network and click **Create free account**.
2. A verification code is "emailed". With `EMAIL_HOST` empty, emails are printed in the log instead:
   ```bash
   docker compose -f docker-compose.local.yml logs web | grep -B2 -A12 "Subject:" | tail -30
   ```
   The code looks like `ABCD-EFGH`. Every sign-in also asks for a new code (that is the email two-factor step).
3. To receive real emails, put your IONOS mailbox details in `.env` (`EMAIL_HOST=smtp.ionos.co.uk`, user and password),
   then run `docker compose -f docker-compose.local.yml up -d`.

## 8. Import your existing data
1. Open **Properties Management System v2.8.0.html**, unlock it, choose **⋯ Data → Export for the web platform (.json)**.
2. On the website: **your name (top right) → Your data → Import**, choose the file, click **Import**.
3. Delete the exported .json afterwards (it is not encrypted).

## 9. Try the rest
- **Authenticator app:** Your account → Security → Set up (scan the QR code with Google or Microsoft Authenticator).
  Passkeys need https, so test them later on the real domain.
- **Reminder emails:** `docker compose -f docker-compose.local.yml exec web python manage.py send_reminders --dry-run`
- **Arabic / dark mode / currency:** buttons in the top bar.

## Everyday commands (run in /opt/pms)
| What | Command |
|---|---|
| Stop | `docker compose -f docker-compose.local.yml down` |
| Start again | `docker compose -f docker-compose.local.yml up -d` |
| Install a new version | unzip it over /opt/pms (keep `.env`), then `docker compose -f docker-compose.local.yml up -d --build` |
| See errors | `docker compose -f docker-compose.local.yml logs --tail 100 web` |
| Wipe everything and start fresh | `docker compose -f docker-compose.local.yml down -v` (deletes the database and files!) |

## Troubleshooting
- **Page doesn't open:** check the firewall: `sudo ufw allow 8080/tcp`, and that `ps` shows caddy as running.
- **"CSRF verification failed" on sign-up:** `DJANGO_CSRF_TRUSTED_ORIGINS` must match the address in the browser exactly
  (including `:8080`). Fix `.env`, then `docker compose -f docker-compose.local.yml up -d`.
- **"Bad Request (400)":** `DJANGO_ALLOWED_HOSTS` must be `*` for local testing.
- **Web container keeps restarting:** run `docker compose -f docker-compose.local.yml logs web` and send me the last lines.
