#!/bin/sh
# Metadata DB (SQLite on the superset_home volume), admin user, roles, then the web server.
set -e
superset db upgrade
superset fab create-admin --username "$SUPERSET_ADMIN_USER" --password "$SUPERSET_ADMIN_PASSWORD" \
  --firstname EPL --lastname Admin --email admin@example.invalid || true
superset init
exec /app/docker/entrypoints/run-server.sh
