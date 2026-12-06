"""DuckDB <-> Polaris Iceberg connection and MinIO S3 client helpers."""
from __future__ import annotations

from urllib.parse import urlparse

import boto3
import duckdb
import pyarrow as pa
from botocore.client import Config

from pipelines.common.config import LakehouseConfig


def connect_polaris(principal: str, cfg: LakehouseConfig | None = None, alias: str = "lake") -> duckdb.DuckDBPyConnection:
    """Open stateless in-memory DuckDB attached to Polaris Iceberg REST catalog."""
    cfg = cfg or LakehouseConfig.from_env()
    s3_key, s3_secret = cfg.s3_credentials(principal)
    client_id, client_secret = cfg.polaris_credentials(principal)

    parsed = urlparse(cfg.minio_endpoint)
    host_port = parsed.netloc or parsed.path
    use_ssl = "true" if parsed.scheme == "https" else "false"

    con = duckdb.connect(":memory:")
    con.execute("LOAD httpfs; LOAD avro; LOAD iceberg;")
    con.execute(
        f"CREATE SECRET s3_sec (TYPE S3, KEY_ID '{s3_key}', SECRET '{s3_secret}', "
        f"ENDPOINT '{host_port}', USE_SSL {use_ssl}, URL_STYLE 'path', REGION '{cfg.minio_region}')"
    )
    cat_uri = f"{cfg.polaris_url}/api/catalog"
    tok_uri = f"{cat_uri}/v1/oauth/tokens"
    con.execute(
        f"ATTACH '{cfg.polaris_catalog}' AS {alias} (TYPE ICEBERG, URI '{cat_uri}', "
        f"OAUTH2_SERVER_URI '{tok_uri}', CLIENT_ID '{client_id}', CLIENT_SECRET '{client_secret}')"
    )
    return con


def s3_client(principal: str, cfg: LakehouseConfig | None = None):
    cfg = cfg or LakehouseConfig.from_env()
    s3_key, s3_secret = cfg.s3_credentials(principal)
    return boto3.client(
        "s3",
        endpoint_url=cfg.minio_endpoint,
        aws_access_key_id=s3_key,
        aws_secret_access_key=s3_secret,
        region_name=cfg.minio_region,
        config=Config(signature_version="s3v4"),
    )


def table_exists(con: duckdb.DuckDBPyConnection, namespace: str, table: str, alias: str = "lake") -> bool:
    rows = con.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_catalog = ? AND table_schema = ? AND table_name = ?",
        [alias, namespace, table],
    ).fetchall()
    return bool(rows)


def append_arrow_to_iceberg(
    con: duckdb.DuckDBPyConnection,
    namespace: str,
    table: str,
    arrow_table: pa.Table,
    alias: str = "lake",
) -> int:
    """Create Iceberg table if missing, else append PyArrow rows into Polaris-managed table."""
    if arrow_table.num_rows == 0:
        return 0
    fqn = f"{alias}.{namespace}.{table}"
    con.register("_incoming_arrow", arrow_table)
    try:
        if not table_exists(con, namespace, table, alias=alias):
            con.execute(f"CREATE TABLE {fqn} AS SELECT * FROM _incoming_arrow")
        else:
            cols = ", ".join(f'"{c}"' for c in arrow_table.column_names)
            con.execute(f"INSERT INTO {fqn} ({cols}) SELECT {cols} FROM _incoming_arrow")
    finally:
        con.unregister("_incoming_arrow")
    return arrow_table.num_rows
