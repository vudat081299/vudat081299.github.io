import json
import os
from urllib.parse import urlparse

from sqlalchemy import event
from sqlalchemy.engine import Engine

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{os.environ['SUPERSET_DB_USER']}:"
    f"{os.environ['SUPERSET_DB_PASS']}@postgres:5432/superset_db"
)

# Keep local BI lightweight and read-focused
LOAD_EXAMPLES = False
ENABLE_PROXY_FIX = True
SQLLAB_CTAS_NO_LIMIT = False
DEFAULT_SQLLAB_LIMIT = 5000
SQL_MAX_ROW = 50000
WTF_CSRF_ENABLED = True


# Serving isolation: every in-memory DuckDB connection Superset opens is attached to Polaris
# as `svc_bi` (read grants on gold/ops only), so datasets address tables as `ops.<table>` / `gold.<table>`.
# Then local files and every other URL are locked out, so SQL cannot read mounted files or the environment.
@event.listens_for(Engine, "connect")
def attach_polaris_as_svc_bi(dbapi_connection, _connection_record):
    if not type(dbapi_connection).__module__.startswith("duckdb") or "POLARIS_CREDS_FILE" not in os.environ:
        return
    cur = dbapi_connection.cursor()
    cur.execute("SELECT current_database()")
    if cur.fetchone()[0] != "memory":
        return
    with open(os.environ["POLARIS_CREDS_FILE"], encoding="utf-8") as fh:
        creds = json.load(fh)["svc_bi"]
    s3 = urlparse(os.environ.get("MINIO_ENDPOINT", "http://minio:9000"))
    polaris_url = os.environ.get("POLARIS_URL", "http://polaris:8181").rstrip("/")
    catalog_uri = polaris_url + "/api/catalog"
    cur.execute("LOAD httpfs; LOAD avro; LOAD iceberg;")
    cur.execute(
        f"CREATE SECRET s3_bi (TYPE S3, KEY_ID '{os.environ['MINIO_BI_KEY']}', "
        f"SECRET '{os.environ['MINIO_BI_SECRET']}', ENDPOINT '{s3.netloc}', "
        f"USE_SSL {'true' if s3.scheme == 'https' else 'false'}, URL_STYLE 'path', "
        f"REGION '{os.environ.get('MINIO_REGION', 'us-east-1')}')"
    )
    cur.execute(
        f"ATTACH '{os.environ.get('POLARIS_CATALOG', 'epl_lakehouse')}' AS lake (TYPE ICEBERG, "
        f"URI '{catalog_uri}', OAUTH2_SERVER_URI '{catalog_uri}/v1/oauth/tokens', "
        f"CLIENT_ID '{creds['clientId']}', CLIENT_SECRET '{creds['clientSecret']}')"
    )
    cur.execute("USE lake.ops")
    cur.execute(f"SET allowed_directories = ['{polaris_url}/', 's3://{os.environ.get('MINIO_BUCKET', 'epl-warehouse')}/']")
    cur.execute("SET enable_external_access = false")
    cur.execute("SET lock_configuration = true")
    cur.close()
