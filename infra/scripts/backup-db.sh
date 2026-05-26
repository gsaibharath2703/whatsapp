#!/usr/bin/env bash
# Daily pg_dump of the IonoraConnect database to a timestamped file.
# Run from cron, e.g.
#   0 3 * * * /opt/ionora/Whatsapp_New_Automation/infra/scripts/backup-db.sh
#
# Variables you may want to override via the environment:
#   PGHOST, PGPORT, PGUSER, PGPASSWORD, PGDATABASE
#   BACKUP_DIR (default: /var/backups/ionora)
#   RETENTION_DAYS (default: 14)
#
set -euo pipefail

: "${PGHOST:=127.0.0.1}"
: "${PGPORT:=5434}"
: "${PGUSER:=whatsapp_new_user}"
: "${PGDATABASE:=whatsapp_new_automation}"
: "${BACKUP_DIR:=/var/backups/ionora}"
: "${RETENTION_DAYS:=14}"

mkdir -p "$BACKUP_DIR"
TS="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="$BACKUP_DIR/ionora-$TS.sql.gz"

echo "[backup] writing $OUT"
PGPASSWORD="${PGPASSWORD:-whatsapp_new_password}" \
  pg_dump --no-owner --no-acl --format=plain \
    --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" --dbname="$PGDATABASE" \
  | gzip -9 > "$OUT"

# Also keep storage/ uploads as a tarball next to the SQL dump.
STORAGE_DIR="${STORAGE_DIR:-/opt/ionora/Whatsapp_New_Automation/backend/storage}"
if [ -d "$STORAGE_DIR" ]; then
  TAR="$BACKUP_DIR/ionora-storage-$TS.tar.gz"
  echo "[backup] archiving $STORAGE_DIR -> $TAR"
  tar -C "$(dirname "$STORAGE_DIR")" -czf "$TAR" "$(basename "$STORAGE_DIR")"
fi

echo "[backup] pruning files older than $RETENTION_DAYS days"
find "$BACKUP_DIR" -type f -name 'ionora-*.sql.gz' -mtime "+$RETENTION_DAYS" -delete
find "$BACKUP_DIR" -type f -name 'ionora-storage-*.tar.gz' -mtime "+$RETENTION_DAYS" -delete

echo "[backup] done"
