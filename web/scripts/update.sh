#!/usr/bin/env bash
# Install a new version of Diyar.market (formerly Properties Management System) in one step.
#
#   diyar-update                 install the newest "Diyar.market web v*.zip" it can find
#   diyar-update /path/file.zip  install that file
#   diyar-update --photos        ...and afterwards fill empty photo places (fetch_photos)
#   diyar-update --rollback      put back the code that was running before the last update
#   diyar-update --check         only say which zip it would install, change nothing
#   sudo bash diyar-update.sh --install   (first time) make "diyar-update" (and the old name "pms-update") available
#
# It keeps your .env, backs up the database and the code first, rebuilds, waits until the site answers,
# shows the version, and moves the installed zip to /opt/pms/backups/zips so it is not offered again.
# Everything is inside main() so the script can safely replace itself while it runs.

main() {
  set -euo pipefail
  APP_DIR="${PMS_DIR:-/opt/pms}"
  ME="$(readlink -f "${BASH_SOURCE[0]}" 2>/dev/null || echo "$0")"
  BIN_DIR=/usr/local/bin
  NAMES=(diyar-update pms-update)
  ZIP="" PHOTOS=0 ROLLBACK=0 CHECK=0 KEEP=5

  say()  { printf '\n\033[1m▶ %s\033[0m\n' "$*"; }
  ok()   { printf '\033[32m✓ %s\033[0m\n' "$*"; }
  warn() { printf '\033[33m! %s\033[0m\n' "$*"; }
  die()  { printf '\033[31m✗ %s\033[0m\n' "$*" >&2; exit 1; }
  version_of() { sed -n 's/^APP_VERSION *= *"\(.*\)"/\1/p' "$1/config/settings.py" 2>/dev/null | head -1; }
  install_cmd() {          # copy a script into /usr/local/bin under both names
    local src="$1" n
    for n in "${NAMES[@]}"; do install -m 755 "$src" "$BIN_DIR/$n" 2>/dev/null || return 1; done
  }

  for a in "$@"; do
    case "$a" in
      --install)  install_cmd "$ME" || die "Run this once with sudo:  sudo bash $ME --install"
                  ok "Installed. From now on just type:  diyar-update   (pms-update still works too)"; exit 0 ;;
      --photos)   PHOTOS=1 ;;
      --rollback) ROLLBACK=1 ;;
      --check)    CHECK=1 ;;
      -h|--help)  sed -n '2,13p' "$ME" | sed 's/^# \{0,1\}//'; exit 0 ;;
      -*)         die "Unknown option $a (try --help)" ;;
      *)          ZIP="$a" ;;
    esac
  done

  # where to look for new versions: here, your home, Downloads, every user's home and Downloads, /tmp
  SEARCH_DIRS=("$PWD" "$HOME" "$HOME/Downloads" "/tmp")
  [ -n "${SUDO_USER:-}" ] && SEARCH_DIRS+=("/home/$SUDO_USER" "/home/$SUDO_USER/Downloads")
  for h in /home/*; do [ -d "$h" ] && SEARCH_DIRS+=("$h" "$h/Downloads"); done

  find_zip() {
    for d in "${SEARCH_DIRS[@]}"; do [ -d "$d" ] && find "$d" -maxdepth 1 -type f \
        \( -name 'Diyar.market web v*.zip' -o -name 'Properties Management System web v*.zip' \) 2>/dev/null; done \
      | sort -u | awk -F' v' '{v=$NF; sub(/\.zip$/,"",v); print v "\t" $0}' | sort -t. -k1,1n -k2,2n -k3,3n | tail -1 | cut -f2-
  }

  newer() {               # true when version $1 is higher than version $2
    [ "$1" != "$2" ] && [ "$(printf '%s\n%s\n' "$1" "$2" | sort -t. -k1,1n -k2,2n -k3,3n | tail -1)" = "$1" ]
  }
  zip_version() { local v="${1##* v}"; echo "${v%.zip}"; }

  [ -d "$APP_DIR" ] || die "$APP_DIR not found. Set PMS_DIR=/your/folder if the app lives elsewhere."
  [ -f "$APP_DIR/.env" ] || die "$APP_DIR/.env is missing — this does not look like an installed copy."
  OLD="$(version_of "$APP_DIR")"

  AUTO=0
  if [ -z "$ZIP" ] && [ "$ROLLBACK" != 1 ]; then
    AUTO=1
    ZIP="$(find_zip || true)"
    # found automatically: only a version newer than the running one counts (older leftovers are ignored)
    if [ -n "$ZIP" ] && [ -n "$OLD" ] && ! newer "$(zip_version "$ZIP")" "$OLD"; then ZIP=""; fi
  fi

  if [ "$CHECK" = 1 ]; then
    echo "Installed now : v${OLD:-?}  ($APP_DIR)"
    if [ -n "$ZIP" ]; then echo "Would install : $ZIP"; else echo "Would install : nothing — already up to date (no newer 'Diyar.market web v*.zip' in: ${SEARCH_DIRS[*]})"; fi
    exit 0
  fi

  command -v docker >/dev/null || die "docker is not installed or not on the PATH."
  docker compose version >/dev/null 2>&1 || die "'docker compose' is not available."
  [ -w "$APP_DIR" ] || die "No permission to write to $APP_DIR — run:  sudo diyar-update"
  cd "$APP_DIR"
  mkdir -p backups/zips

  if [ "$ROLLBACK" = 1 ]; then
    LAST="$(ls -1t backups/code-*.tgz 2>/dev/null | head -1 || true)"
    [ -n "$LAST" ] || die "No saved copy of earlier code in $APP_DIR/backups."
    say "Putting back $(basename "$LAST")"
    tar xzf "$LAST" -C "$APP_DIR"
  else
    # ---- find the zip ----
    if [ -z "$ZIP" ]; then
      ok "Already up to date (v${OLD:-?}). No newer 'Diyar.market web v*.zip' found in: ${SEARCH_DIRS[*]}"
      echo "  To install a particular file:  diyar-update /path/to/file.zip"
      exit 0
    fi
    [ -f "$ZIP" ] || die "File not found: $ZIP"
    command -v unzip >/dev/null || die "unzip is not installed:  sudo apt install unzip"
    TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
    unzip -q "$ZIP" -d "$TMP" || die "Could not unzip $ZIP (is the upload complete?)"
    SRC="$TMP/pms-web"
    [ -f "$SRC/manage.py" ] && [ -f "$SRC/config/settings.py" ] || die "That zip is not a Diyar.market package."
    NEW="$(version_of "$SRC")"
    say "Update v${OLD:-?} → v${NEW:-?}   ($(basename "$ZIP"))"
    if [ "$OLD" = "$NEW" ]; then echo "  Same version number — reinstalling it."; fi
    if [ -n "$OLD" ] && [ -n "$NEW" ] && [ "$OLD" != "$NEW" ] && \
       [ "$(printf '%s\n%s\n' "$OLD" "$NEW" | sort -t. -k1,1n -k2,2n -k3,3n | tail -1)" = "$OLD" ]; then
      warn "This zip (v$NEW) is OLDER than what is running (v$OLD). Continuing in 10 seconds — press Ctrl+C to stop."
      sleep 10
    fi

    # ---- safety copies ----
    say "Backing up the database"
    set -a; . ./.env 2>/dev/null || true; set +a
    STAMP="$(date +%Y%m%d-%H%M%S)"
    if docker compose exec -T db pg_dump -U "${POSTGRES_USER:-pms}" "${POSTGRES_DB:-pms}" 2>/dev/null | gzip > "backups/db-before-v${NEW}-$STAMP.sql.gz" \
       && [ "$(stat -c%s "backups/db-before-v${NEW}-$STAMP.sql.gz")" -gt 200 ]; then
      ok "backups/db-before-v${NEW}-$STAMP.sql.gz"
    else
      rm -f "backups/db-before-v${NEW}-$STAMP.sql.gz"
      echo "  (database is not running yet, so there is nothing to back up — continuing)"
    fi
    tar czf "backups/code-v${OLD:-old}-$STAMP.tgz" --exclude=./backups --exclude=./.env --exclude=./media --exclude=./staticfiles -C "$APP_DIR" . 2>/dev/null || true
    ls -1t backups/code-*.tgz 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f
    ls -1t backups/db-before-*.sql.gz 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f

    # ---- copy the new code (your .env is never in the zip) ----
    say "Copying the new files"
    cp -a "$SRC/." "$APP_DIR/"
    ok "Files copied"
  fi

  # ---- rebuild and start ----
  say "Rebuilding and starting (this takes a minute or two)"
  docker compose up -d --build 2>&1 | tail -n 15
  say "Waiting for the site to start"
  STARTED=0
  for i in $(seq 1 60); do
    if docker compose logs --since 5m web 2>/dev/null | grep -q "Listening at"; then STARTED=1; break; fi
    if [ "$(docker compose ps -q web 2>/dev/null | wc -l)" = 0 ] && [ "$i" -gt 10 ]; then break; fi
    sleep 3
  done
  if [ "$STARTED" != 1 ]; then
    docker compose logs --tail 40 web || true
    die "The site did not start. The lines above say why. To go back:  diyar-update --rollback"
  fi
  ok "Site is running"

  # the installed zip is kept, but moved aside so it is not offered again (last $KEEP kept)
  if [ "$ROLLBACK" != 1 ] && [ -f "$ZIP" ] && [ "$(dirname "$(readlink -f "$ZIP")")" != "$APP_DIR/backups/zips" ]; then
    if mv -f "$ZIP" "backups/zips/" 2>/dev/null; then ok "Moved the zip to $APP_DIR/backups/zips/"; fi
    ls -1t backups/zips/*.zip 2>/dev/null | tail -n +$((KEEP + 1)) | xargs -r rm -f
  fi

  if [ "$PHOTOS" = 1 ]; then
    say "Filling empty photo places"
    docker compose exec -T web python manage.py fetch_photos || echo "  (photos could not be fetched — see the message above)"
  fi

  # the short commands update themselves too (both names)
  for n in "${NAMES[@]}"; do
    if [ ! -f "$BIN_DIR/$n" ] || ! cmp -s "$APP_DIR/scripts/update.sh" "$BIN_DIR/$n"; then
      install_cmd "$APP_DIR/scripts/update.sh" || echo "  (run 'sudo bash $APP_DIR/scripts/update.sh --install' to refresh the diyar-update command)"
      break
    fi
  done

  NOW="$(version_of "$APP_DIR")"
  printf '\n\033[32m\033[1m✓ Done — now running v%s\033[0m\n' "${NOW:-?}"
  NOTES="$(awk -v v="### After upgrading to v$NOW" 'index($0,v)==1{f=1;next} /^### /{f=0} f' INSTALL-PRODUCTION.md 2>/dev/null | sed '/^$/d' | head -12)"
  if [ -n "$NOTES" ]; then printf '\nWhat to do after this update:\n%s\n' "$NOTES"; fi
  SITE="$(sed -n 's/^SITE_URL=//p' .env | head -1)"
  echo; echo "Open ${SITE:-your site}, press Ctrl+F5 and check the header shows v${NOW:-?}."
}

main "$@"
