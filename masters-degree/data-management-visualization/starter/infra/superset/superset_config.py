"""Superset settings for the EPL stack (copied to /app/pythonpath/superset_config.py in the image).

The database "EPL lakehouse (svc_bi)" has the URI  duckdb:///:memory:  (register.py creates it). Every new
DuckDB connection runs attach_polaris() below: it logs in to Polaris as svc_bi, attaches the catalog
READ_ONLY as `lake`, and exposes each gold.* / ops.* table as a view gold.<table> / ops.<table> so Superset's
table picker sees them. svc_bi has read grants on gold and ops only, and the database has DML off, so a
chart or SQL Lab query can never write. Superset's own metadata stays in SQLite on the superset_home volume.
"""
import json
import os
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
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
        return                                     # Superset's SQLite metadata DB, nothing to do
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
