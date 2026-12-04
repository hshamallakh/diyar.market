#!/bin/sh
# Nightly backup: database dump + uploaded files. Run from the project folder via cron, e.g.
#   15 2 * * * cd /opt/pms && sh scripts/backup.sh >> backup.log 2>&1
set -e
STAMP=$(date +%Y%m%d-%H%M)
mkdir -p backups
docker compose exec -T db pg_dump -U "${POSTGRES_USER:-pms}" "${POSTGRES_DB:-pms}" | gzip > "backups/db-$STAMP.sql.gz"
docker run --rm -v pms_media:/m -v "$(pwd)/backups":/b alpine tar czf "/b/media-$STAMP.tgz" -C /m .
find backups -type f -mtime +30 -delete
echo "backup $STAMP done"
