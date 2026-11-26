#!/bin/sh
# Runs inside the backup container: one gzip dump a day into /backups, dumps older than 14 days removed.
set -u
while true; do
  file="/backups/free_english-$(date -u +%Y%m%dT%H%MZ).sql.gz"
  if pg_dump --no-owner | gzip > "$file.part"; then
    mv "$file.part" "$file"
    echo "backup written: $file"
  else
    echo "backup FAILED" >&2
  fi
  find /backups -maxdepth 1 -name 'free_english-*.sql.gz' -mtime +14 -exec rm -f {} +
  sleep 86400
done
