#!/bin/sh
set -eu

superset db upgrade

superset fab create-admin \
  --username "${SUPERSET_ADMIN_USER:-admin}" \
  --firstname "EPL" \
  --lastname "Admin" \
  --email "${SUPERSET_ADMIN_EMAIL:-admin@local.dev}" \
  --password "${SUPERSET_ADMIN_PASS}" || true

superset init

exec gunicorn \
  --bind "0.0.0.0:8088" \
  --workers 2 \
  --threads 4 \
  --timeout 120 \
  "superset.app:create_app()"
