"""Superset settings for the EPL stack (copied to /app/pythonpath/superset_config.py in the image).

Full stack (`make up`): the database "EPL lakehouse (svc_bi)" has the URI  duckdb:///:memory:  (register.py creates
it). Every new DuckDB connection runs attach_polaris() below: it logs in to Polaris as svc_bi, attaches the catalog
READ_ONLY as `lake`, and exposes each gold.* / ops.* table as a view gold.<table> / ops.<table> so Superset's
table picker sees them. svc_bi has read grants on gold and ops only, and the database has DML off, so a
chart or SQL Lab query can never write.
Lite (`make up-lite`, EPL_MODE=lite): the database "EPL local (read-only DuckDB)" opens data/epl_local.duckdb with
access_mode=read_only; there is no Polaris, so attach_polaris() does nothing.
Superset's own metadata (users, charts, dashboards): Postgres database `superset` when SUPERSET_DB_HOST is set (full
stack, user and password from infra/.env), otherwise SQLite on the superset_home volume (lite).
"""
import json
import os
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine, URL

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
if os.environ.get("SUPERSET_DB_HOST"):
    SQLALCHEMY_DATABASE_URI = URL.create(
        "postgresql+psycopg2", username=os.environ["SUPERSET_DB_USER"], password=os.environ["SUPERSET_DB_PASSWORD"],
        host=os.environ["SUPERSET_DB_HOST"], port=5432, database=os.environ["SUPERSET_DB_NAME"],
    ).render_as_string(hide_password=False)
else:
    SQLALCHEMY_DATABASE_URI = "sqlite:////app/superset_home/superset.db?check_same_thread=false"
WTF_CSRF_ENABLED = True
FEATURE_FLAGS = {"ENABLE_TEMPLATE_PROCESSING": False}

POLARIS_URI = os.environ.get("POLARIS_URI", "http://polaris:8181/api/catalog")
POLARIS_CATALOG = os.environ.get("POLARIS_CATALOG", "epl_lakehouse")
SVC_BI_CREDENTIALS = Path("/run/epl/svc_bi/credentials.json")
DUCKDB_EXTENSIONS = "/app/duckdb_extensions"      # baked into the image (Dockerfile)
SERVED_LAYERS = ("gold", "ops")


@event.listens_for(Engine, "connect")
def attach_polaris(dbapi_connection, _record):
    if not type(dbapi_connection).__module__.startswith("duckdb_engine"):
        return                                     # Superset's metadata DB, nothing to do
    if os.environ.get("EPL_MODE") == "lite":
        return                                     # lite: a local read-only DuckDB file, no Polaris
    cred = json.loads(SVC_BI_CREDENTIALS.read_text())
    cur = dbapi_connection.cursor()
    for sql in (
        f"SET extension_directory = '{DUCKDB_EXTENSIONS}'",
        "LOAD iceberg", "LOAD httpfs", "SET TimeZone = 'UTC'",
        f"""CREATE OR REPLACE SECRET polaris_svc_bi (TYPE iceberg, CLIENT_ID '{cred["client_id"]}',
            CLIENT_SECRET '{cred["client_secret"]}', OAUTH2_SERVER_URI '{POLARIS_URI}/v1/oauth/tokens',
            OAUTH2_SCOPE 'PRINCIPAL_ROLE:ALL')""",
        f"ATTACH IF NOT EXISTS '{POLARIS_CATALOG}' AS lake (TYPE iceberg, SECRET polaris_svc_bi, "
        f"ENDPOINT '{POLARIS_URI}', READ_ONLY)",
    ):
        cur.execute(sql)
    for layer in SERVED_LAYERS:
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS memory.{layer}")
        # SHOW TABLES asks Polaris; duckdb_tables() would stay empty until a table is touched
        cur.execute(f"SHOW TABLES FROM lake.{layer}")
        for (name,) in cur.fetchall():
            cur.execute(f'CREATE OR REPLACE VIEW memory.{layer}."{name}" AS SELECT * FROM lake.{layer}."{name}"')
    cur.close()
