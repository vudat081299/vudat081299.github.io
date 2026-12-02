#!/bin/sh
set -eu

# Idempotently provision isolated databases and roles for Polaris, Dagster, and Superset.
create_db_and_role() {
  db="$1"
  user="$2"
  pass="$3"

  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<-EOSQL
    DO \$\$
    BEGIN
      IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${user}') THEN
        CREATE ROLE ${user} LOGIN PASSWORD '${pass}';
      END IF;
    END
    \$\$;
    SELECT 'CREATE DATABASE ${db} OWNER ${user}'
    WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = '${db}')\gexec
    GRANT ALL PRIVILEGES ON DATABASE ${db} TO ${user};
EOSQL
}

create_db_and_role "polaris_db" "${POLARIS_DB_USER}" "${POLARIS_DB_PASS}"
create_db_and_role "dagster_db" "${DAGSTER_DB_USER}" "${DAGSTER_DB_PASS}"
create_db_and_role "superset_db" "${SUPERSET_DB_USER}" "${SUPERSET_DB_PASS}"
echo "[postgres-init] Provisioned polaris_db, dagster_db, superset_db."
