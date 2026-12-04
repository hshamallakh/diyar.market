# Security notes

No website can be guaranteed attack-proof. This file records what the application does to resist common attacks,
what was reviewed in v3.14.0, and what must be looked after on the server, because the app cannot do those parts itself.

## Reviewed and fixed in v3.14.0
| Area | Problem found | Now |
|---|---|---|
| Sign-in limits behind the proxy | Every visitor appeared to come from the proxy's address, so limits were shared: a handful of wrong passwords from anyone could block sign-in for everyone, and no single attacker was really limited | The visitor's real address is used (`PMS_PROXY_COUNT`), and limits are shared by all web workers |
| Uploaded files | Any file type was accepted and served back with the type the uploader claimed, so a web page or SVG uploaded as a "photo" or "contract" could run script on the site when opened | Only pictures, PDFs and office files are accepted and pictures/PDFs are verified. Files are served with the type taken from the extension, everything else downloads, and files are sandboxed |
| Redirects | Language, currency and SMS-code pages followed any `next=` address, which lets a crafted link bounce people to a look-alike site | Only addresses on this site are followed |
| Browser policy | No Content-Security-Policy | Strict policy with per-page nonces; inline event handlers removed; framing, plugins and foreign form targets blocked |
| Messages and texts | Enquiry form, feedback, solicitor requests and text-message codes had no limits (spam, mail-bombing an owner, running up SMS costs) | Per-visitor and per-account limits |
| Admin | `/admin/` had its own password-only sign-in; an admin could switch every second step off | `/admin/` uses the normal two-step sign-in; admin pages need a second step on the account |
| Start-up | A production site could start with the placeholder secret key | It refuses to start |
| Containers | Default privileges | `no-new-privileges`, all Linux capabilities dropped |

## Already in place before
HTTPS only with HSTS; secure, HTTP-only session cookies; CSRF protection on every form; every property, payment, document and
contact is looked up through its owner (other accounts get "not found"); private files are never web-accessible directly;
passwords need 10+ characters and are checked against common-password lists; two-step sign-in (email code, text, authenticator, passkey);
no account enumeration on sign-up or reset; secrets typed in the admin are encrypted at rest; the database is not reachable from outside Docker;
no raw SQL; templates escape all output.

## Your part (the server)
1. Keep `.env` private (`chmod 600 /opt/pms/.env`) and never share the secret key.
2. Forward only ports 80 and 443 from the router to this server. SSH should not be reachable from the internet, or should be key-only.
3. n8n, Ollama and Open WebUI publish ports on every address: keep them off the public IP (see INSTALL-PRODUCTION.md).
4. Install operating-system and Docker updates regularly; update the app with `pms-update`.
5. Copy `/opt/pms/backups/` to another machine. A backup on the same disk does not survive theft, fire or ransomware.
6. Use an authenticator app or passkey on admin accounts, not only email codes. Suspend the demo account when you don't need it.
7. Restrict the Google and Pexels API keys as described in the admin pages, and set a spending cap in Google Cloud.
8. Have someone independent test the site before you rely on it for other people's documents and identity papers.
