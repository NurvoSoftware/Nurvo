#!/bin/sh
# Apply the numbered production migrations (mounted at /migrations) in order.
# Runs once, on an empty volume, after the 0x- init files. Each file is idempotent.
set -e
for f in /migrations/*.sql; do
  echo "applying $f"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f "$f"
done
