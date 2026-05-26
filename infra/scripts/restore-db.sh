#!/usr/bin/env bash
# Restore an IonoraConnect database from a pg_dump .sql.gz produced by backup-db.sh.
#
# Usage:
#   ./restore-db.sh /var/backups/ionora/ionora-20260601T030001Z.sql.gz
#
# DESTRUCTIVE — drops + recreates the target database before loading the dump.
# Use a separate target DB if you need to test a restore without losing live data.
#
set -euo pipefail

DUMP_FILE="${1:-}"
if [ -z "$DUMP_FILE" ] || [ ! -f "$DUMP_FILE" ]; then
  echo "Usage: $0 <path-to-dump.sql.gz>" >&2
  exit 1
fi

: "${PGHOST:=127.0.0.1}"
: "${PGPORT:=5434}"
: "${PGUSER:=whatsapp_new_user}"
: "${PGDATABASE:=whatsapp_new_automation}"
: "${PGADMINUSER:=$PGUSER}"

export PGPASSWORD="${PGPASSWORD:-whatsapp_new_password}"

echo "[restore] dropping & recreating $PGDATABASE"
psql --host="$PGHOST" --port="$PGPORT" --username="$PGADMINUSER" --dbname=postgres \
  -v ON_ERROR_STOP=1 \
  -c "DROP DATABASE IF EXISTS $PGDATABASE;" \
  -c "CREATE DATABASE $PGDATABASE OWNER $PGUSER;"

echo "[restore] loading $DUMP_FILE"
gunzip -c "$DUMP_FILE" | psql --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" --dbname="$PGDATABASE" -v ON_ERROR_STOP=1

echo "[restore] done — verify with: SELECT count(*) FROM users;"
