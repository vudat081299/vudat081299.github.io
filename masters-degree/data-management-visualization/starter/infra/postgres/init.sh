#!/bin/sh
# One database and one login per service in the stack's Postgres. Safe to rerun (`make up` runs it every time):
#   polaris   owner $POSTGRES_USER (created with the container)  Polaris catalog, realm POLARIS
#   dagster   owner dagster                                      Dagster runs, event log, schedules
#   superset  owner superset                                     Superset users, charts, dashboards
# Passwords come from infra/.env and are set again on every run, so changing them there is enough.
# No database is open to PUBLIC: a service can connect to its own database only.
set -eu
db() {   # db <name> <owner> <password>
  psql -v ON_ERROR_STOP=1 -q -v name="$1" -v owner="$2" -v pw="$3" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN', :'owner') WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'owner') \gexec
SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', :'owner', :'pw') \gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'name', :'owner')
 WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = :'name') \gexec
SELECT format('REVOKE ALL ON DATABASE %I FROM PUBLIC', :'name') \gexec
SELECT format('GRANT ALL ON DATABASE %I TO %I', :'name', :'owner') \gexec
SQL
  echo "postgres-init: database $1, owner $2"
}
psql -v ON_ERROR_STOP=1 -q -c 'REVOKE ALL ON DATABASE polaris FROM PUBLIC' -c 'REVOKE ALL ON DATABASE postgres FROM PUBLIC'
db dagster dagster "$DAGSTER_PG_PASSWORD"
db superset superset "$SUPERSET_PG_PASSWORD"
