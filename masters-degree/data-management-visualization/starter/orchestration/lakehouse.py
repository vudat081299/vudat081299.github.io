"""Where the Dagster assets read and write tables. Two stores with the same five methods:

    LakeStore(principal)  Iceberg tables in Polaris, through DuckDB's iceberg extension (EPL_MODE=lake)
    LocalStore()          Parquet folders data/<layer>/ + data/epl_local.duckdb (EPL_MODE=lite, `make up-lite`)

    read(layer, name) -> DataFrame         write(layer, name, df, mode="replace" | "append")
    tables(layer) -> [names]               promote(names)   gold_staging -> gold (write-audit-publish)
    publish_build(path, tables)            copy tables built by dbt in a DuckDB file into the store
    maintain(keep, ...) -> [rows]          Iceberg maintenance (LakeStore only; LocalStore has nothing to do)

Iceberg side, decided after trying DuckDB 2.0.1 + iceberg extension against Polaris 1.9.0 (infra/README.md):
- CREATE TABLE AS, INSERT, DELETE, DROP and BEGIN/COMMIT work; CREATE OR REPLACE does not.
- Replace a table = DELETE all rows + INSERT in one transaction: one Iceberg commit, readers see the old
  snapshot until it lands, and the table keeps its history (rollback by snapshot id).
- A new or changed schema = DROP + CREATE (only ever on the first run or after a model change).
- Tables written from pandas get a column _row_order; read() sorts by it, so a BQ sees rows in the same
  order as in run_local (the methods use seeded permutations and tie-breaks that depend on it).
- DELETE writes position-delete files and keeps the old data files live, so every replace adds two snapshots
  and two files. maintain() undoes the growth per table: iceberg_rewrite_data_files (compaction),
  iceberg_expire_snapshots (keep the newest N), then removes orphan files itself, because expiring only edits
  the metadata. Bronze and quarantine are append-only lineage and never maintained.
"""
from __future__ import annotations

import functools
import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa

from pipelines.common import io, paths
from pipelines.streaming.events import STREAM_TABLES

LAYERS = ("bronze", "silver", "gold_staging", "gold", "quarantine", "ops")
# Layers maintain() compacts and trims. bronze and quarantine are append-only lineage (every load, every rejected
# row, their snapshots trace a gold table back to the raw file): kept whole.
MAINTAINED = ("silver", "gold_staging", "gold", "ops")
ROW_COL = "_row_order"
SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def mode() -> str:
    return os.environ.get("EPL_MODE", "lite")


def store(principal: str = "svc_transform"):
    return LakeStore(principal) if mode() == "lake" else LocalStore()


# ---------------------------------------------------------------- dtypes the analytics code expects
@functools.cache
def _reference_dtypes() -> dict[str, pd.Series]:
    """Silver dtypes exactly as the analytics get them in run_local: built by pipelines/transform/silver.py
    from the samples, then written to Parquet and read back (io.write / io.read). A table read from Iceberg
    is cast to these."""
    from pipelines.ingestion.zenodo_matches import load_bronze
    from pipelines.transform import silver

    def roundtrip(df: pd.DataFrame) -> pd.Series:
        buf = BytesIO()
        df.to_parquet(buf, index=False)
        return pd.read_parquet(BytesIO(buf.getvalue())).dtypes
    fact = silver.build_fact_match(load_bronze(SAMPLES / "zenodo_mini.csv", run_id="ref"))
    return {"fact_match": roundtrip(fact), "fact_team_match": roundtrip(silver.build_team_match(fact))}


ROW_ORDER = {"fact_match": ["kickoff_ts", "match_id"],
             "fact_team_match": ["season_id", "team", "kickoff_ts", "match_id"]}


def conform(name: str, df: pd.DataFrame, sql_types: dict[str, str] | None = None) -> pd.DataFrame:
    ref = _reference_dtypes().get(name)
    for c in df.columns:
        if ref is not None and c in ref.index:
            if isinstance(ref[c], pd.DatetimeTZDtype):
                df[c] = pd.to_datetime(df[c], utc=True).dt.tz_convert(ref[c].tz).astype(ref[c])
            else:
                df[c] = df[c].astype(ref[c])
        elif sql_types and sql_types.get(c, "").upper() in ("BIGINT", "INTEGER", "SMALLINT", "TINYINT"):
            df[c] = df[c].astype("Int64")        # NULL-able integers, as pandas wrote them
        elif isinstance(df[c].dtype, pd.DatetimeTZDtype):
            df[c] = df[c].dt.tz_convert("UTC")
    if name in ROW_ORDER:
        df = df.sort_values(ROW_ORDER[name], kind="stable")
    return df.reset_index(drop=True)


def as_frame(x) -> pd.DataFrame:
    return pd.DataFrame([x]) if isinstance(x, dict) else x


# ---------------------------------------------------------------- Iceberg through Polaris
def connect(principal: str) -> duckdb.DuckDBPyConnection:
    """DuckDB :memory: with the Polaris catalog attached as `lake`, logged in as one service principal.
    Polaris checks the principal's grants on every call and vends S3 credentials scoped to one table."""
    cred_file = Path(os.environ.get("POLARIS_CREDENTIALS_DIR", "/run/epl")) / principal / "credentials.json"
    cred = json.loads(cred_file.read_text())
    uri = os.environ.get("POLARIS_URI", "http://polaris:8181/api/catalog")
    con = duckdb.connect()
    con.execute("LOAD iceberg; LOAD httpfs; SET TimeZone = 'UTC'")
    con.execute(f"""CREATE SECRET polaris (TYPE iceberg, CLIENT_ID '{cred["client_id"]}',
                    CLIENT_SECRET '{cred["client_secret"]}', OAUTH2_SERVER_URI '{uri}/v1/oauth/tokens',
                    OAUTH2_SCOPE 'PRINCIPAL_ROLE:ALL')""")
    catalog = os.environ.get("POLARIS_CATALOG", "epl_lakehouse")
    con.execute(f"ATTACH '{catalog}' AS lake (TYPE iceberg, SECRET polaris, ENDPOINT '{uri}')")
    return con


def iceberg_select(con, relation: str) -> str:
    """SELECT list that turns types Iceberg v2 cannot hold into ones it can (ns timestamps, unsigned ints)."""
    cols = []
    for name, typ in _schema(con, relation):
        q = f'"{name}"'
        t = typ.upper()
        if t in ("TIMESTAMP_NS", "TIMESTAMP_S", "TIMESTAMP_MS"):
            q = f"CAST({q} AS TIMESTAMP) AS {q}"
        elif t in ("UTINYINT", "USMALLINT", "UINTEGER", "UBIGINT", "HUGEINT", "UHUGEINT"):
            q = f"CAST({q} AS BIGINT) AS {q}"
        elif t == "NULL" or t == '"NULL"':
            q = f"CAST({q} AS VARCHAR) AS {q}"
        cols.append(q)
    return ", ".join(cols)


def _schema(con, relation: str) -> list[tuple[str, str]]:
    return [(r[0], r[1]) for r in con.execute(f"DESCRIBE SELECT * FROM {relation}").fetchall()]


class LakeStore:
    def __init__(self, principal: str = "svc_transform"):
        self.principal = principal
        self.con = connect(principal)

    def tables(self, layer: str) -> list[str]:
        # duckdb_tables() lists an Iceberg namespace only after something touched it; SHOW TABLES asks Polaris.
        return sorted(r[0] for r in self.con.execute(f"SHOW TABLES FROM lake.{layer}").fetchall())

    def exists(self, layer: str, name: str) -> bool:
        return name in self.tables(layer)

    def read(self, layer: str, name: str, latest_batch: bool = False) -> pd.DataFrame:
        sql = f"SELECT * FROM lake.{layer}.{name}"
        if latest_batch:      # bronze is append-only: the newest load wins
            sql += f" QUALIFY _ingested_at = max(_ingested_at) OVER ()"
        types = dict(_schema(self.con, f"({sql})"))
        if ROW_COL in types:  # a table has no row order; this column brings back the order pandas wrote
            sql += f" ORDER BY {ROW_COL}"
        df = self.con.execute(sql).df()
        return conform(name, df.drop(columns=[ROW_COL], errors="ignore"), types)

    def write(self, layer: str, name: str, df, mode: str = "replace") -> int:
        df = as_frame(df)
        # Iceberg returns rows in file order, which changes after DELETE + INSERT or with several appended
        # batches. The analytics (seeded permutations, tie-breaks) need the order pandas produced.
        df = df.assign(**{ROW_COL: range(len(df))})
        # Through Arrow, the same conversion DataFrame.to_parquet uses in run_local: an object column of
        # ints and <NA> is stored as BIGINT in both (pandas reads the Parquet one back as float64).
        self.con.register("_df", pa.Table.from_pandas(df, preserve_index=False))
        try:
            self._put(f"lake.{layer}.{name}", "_df", append=(mode == "append"))
        finally:
            self.con.unregister("_df")
        return len(df)

    def _put(self, target: str, source: str, append: bool = False) -> None:
        """Write `source` (any DuckDB relation) into the Iceberg table `target` as one commit."""
        layer, name = target.split(".")[1:]
        select = f"SELECT {iceberg_select(self.con, source)} FROM {source}"
        if not self.exists(layer, name):
            self.con.execute(f"CREATE TABLE {target} AS {select}")
        elif append:
            self.con.execute(f"INSERT INTO {target} {select}")
        elif _schema(self.con, target) == _schema(self.con, f"({select})"):
            self.con.execute("BEGIN")
            self.con.execute(f"DELETE FROM {target}")
            self.con.execute(f"INSERT INTO {target} {select}")
            self.con.execute("COMMIT")
        else:
            self.con.execute(f"DROP TABLE {target}")
            self.con.execute(f"CREATE TABLE {target} AS {select}")

    def publish_build(self, build_db: str, tables: list[tuple[str, str]]) -> dict[str, int]:
        """Copy tables built by dbt (DuckDB file) into Iceberg. tables = [(layer, name), ...]."""
        self.con.execute(f"ATTACH '{build_db}' AS build (READ_ONLY)")
        try:
            out = {}
            for layer, name in tables:
                self._put(f"lake.{layer}.{name}", f"build.{layer}.{name}")
                out[f"{layer}.{name}"] = self.con.execute(f"SELECT count(*) FROM lake.{layer}.{name}").fetchone()[0]
            return out
        finally:
            self.con.execute("DETACH build")

    def promote(self, names: list[str]) -> dict[str, int]:
        """WAP publish: gold_staging.<name> -> gold.<name>. Each table swaps in one Iceberg commit; until
        then readers (Superset as svc_bi) keep the previous gold snapshot."""
        out = {}
        for name in names:
            self._put(f"lake.gold.{name}", f"lake.gold_staging.{name}")
            out[name] = self.con.execute(f"SELECT count(*) FROM lake.gold.{name}").fetchone()[0]
        return out

    def snapshot_id(self, layer: str, name: str):
        rows = self.con.execute(f"SELECT snapshot_id FROM iceberg_snapshots(lake.{layer}.{name}) "
                                "ORDER BY sequence_number DESC LIMIT 1").fetchall()
        return rows[0][0] if rows else None

    # ------------------------------------------------------------ maintenance (asset iceberg_maintenance)
    def maintain(self, keep: int = 4, min_age_minutes: float = 0, delete_orphans: bool = True,
                 layers: tuple[str, ...] = MAINTAINED) -> list[dict]:
        """Per table of `layers`, one row each:
        1. compaction: more than one live file (a replace leaves the old data file plus a position-delete file)
           -> iceberg_rewrite_data_files rewrites them into one data file; a new snapshot, same rows;
        2. iceberg_expire_snapshots keeps the newest `keep` snapshots (time travel and rollback reach that far);
        3. orphan files: objects under the table's location that no kept snapshot, manifest or metadata file
           references and older than `min_age_minutes` are deleted. DuckDB's expiry only edits the metadata.
        Polaris checks each step against the principal: svc_transform may (write grant on these namespaces),
        svc_bi is refused (smoke test), and S3 deletes use the table-scoped credentials Polaris vends."""
        keep = max(1, int(keep))
        rows = []
        for layer in layers:
            for name in self.tables(layer):
                if name == "smoke_canary":               # `make smoke` creates and drops it
                    continue
                if f"{layer}.{name}" in STREAM_TABLES:   # Phase 2: the Spark job writes and expires it, any time
                    continue
                rows.append(self._compact_expire(layer, name, keep))
        con = connect(self.principal)                    # a fresh session sees the metadata after expiry
        for row in rows:
            if row["snapshots_before"]:
                row.update(_orphans(con, row["table"], min_age_minutes, delete_orphans))
        return rows

    def _compact_expire(self, layer: str, name: str, keep: int) -> dict:
        t = f"lake.{layer}.{name}"
        row = {"table": f"{layer}.{name}", "keep": keep, "snapshots_before": _count(self.con, f"iceberg_snapshots({t})"),
               "snapshots_after": 0, "files_before": 0, "files_after": 0, "rewritten_files": 0,
               "removed_delete_files": 0, "expired_snapshots": 0, "orphan_files": 0, "orphan_bytes": 0,
               "orphans_deleted": False}
        if not row["snapshots_before"]:                  # created empty, never written: nothing to maintain
            return row
        row["files_before"] = _live_files(self.con, t)
        # fetchall(): these table functions commit only once their result has been read
        if row["files_before"] > 1:
            r = self.con.execute(f"SELECT rewritten_data_files_count, removed_delete_files_count "
                                 f"FROM iceberg_rewrite_data_files('{t}', rewrite_all := true)").fetchall()[0]
            row.update(rewritten_files=r[0], removed_delete_files=r[1])
        r = self.con.execute(f"SELECT deleted_snapshots FROM iceberg_expire_snapshots('{t}', "
                             f"older_than := now()::TIMESTAMP, retain_last := {keep})").fetchall()[0]
        row["expired_snapshots"] = r[0]
        return row


def _count(con, relation: str) -> int:
    return con.execute(f"SELECT count(*) FROM {relation}").fetchone()[0]


def _live_files(con, table: str, snapshot_id=None) -> int:
    at = f", snapshot_from_id := {snapshot_id}" if snapshot_id else ""
    return _count(con, f"iceberg_metadata({table}{at}) WHERE status <> 'DELETED'")


def _orphans(con, table: str, min_age_minutes: float, delete: bool) -> dict:
    """Delete the objects under the table's location that nothing kept references (see LakeStore.maintain)."""
    t = f"lake.{table}"
    meta_loc, meta, creds, cfg = con.execute(
        f"SELECT metadata_location, metadata, storage_credentials, config FROM iceberg_load_table_response({t})"
    ).fetchone()
    meta = json.loads(meta) if isinstance(meta, str) else meta
    keep = {meta_loc} | {m["metadata-file"] for m in meta.get("metadata-log", [])}
    keep |= {f["statistics-path"] for f in meta.get("statistics", [])}
    keep |= {f["statistics-path"] for f in meta.get("partition-statistics", [])}
    snaps = con.execute(f"SELECT snapshot_id, manifest_list FROM iceberg_snapshots({t})").fetchall()
    for sid, manifest_list in snaps:
        keep.add(manifest_list)
        keep |= {r[0] for r in con.execute(f"SELECT path FROM iceberg_manifests({t}, snapshot_from_id := {sid})").fetchall()}
        keep |= {r[0] for r in con.execute(f"SELECT file_path FROM iceberg_metadata({t}, snapshot_from_id := {sid}) "
                                           "WHERE status <> 'DELETED'").fetchall()}
    out = {"snapshots_after": len(snaps), "files_after": _live_files(con, t), "orphan_files": 0, "orphan_bytes": 0}
    location = meta["location"].removeprefix("s3://").rstrip("/")
    cred = next((c["config"] for c in creds or [] if meta["location"].startswith(c["prefix"])), None)
    if cred is None or meta_loc is None:
        raise RuntimeError(f"{table}: Polaris vended no storage credentials for {location}; orphan files not checked")
    from pyarrow import fs
    endpoint = cfg.get("s3.endpoint", "")
    s3 = fs.S3FileSystem(access_key=cred["s3.access-key-id"], secret_key=cred["s3.secret-access-key"],
                         session_token=cred.get("s3.session-token"), region=cfg.get("client.region", "us-east-1"),
                         endpoint_override=endpoint.split("://")[-1] or None,
                         scheme=endpoint.split("://")[0] if "://" in endpoint else "https")
    keep = {k.removeprefix("s3://") for k in keep if k}
    cutoff = datetime.now(timezone.utc) - timedelta(minutes=min_age_minutes)
    for f in s3.get_file_info(fs.FileSelector(location, recursive=True)):
        if f.type != fs.FileType.File or f.path in keep or not f.path.startswith(location + "/"):
            continue
        if f.mtime is not None and f.mtime > cutoff:
            continue                                    # younger than the grace period: maybe an unfinished write
        if delete:
            s3.delete_file(f.path)
        out["orphan_files"] += 1
        out["orphan_bytes"] += f.size or 0
    out["orphans_deleted"] = delete
    return out


# ---------------------------------------------------------------- local folders (up-lite)
class LocalStore:
    """data/<layer>/<name>.parquet, the starter's own layout, plus data/gold_staging for WAP."""

    def tables(self, layer: str) -> list[str]:
        d = paths.data_dir() / layer
        return sorted(p.stem for p in d.glob("*.parquet")) if d.exists() else []

    def read(self, layer: str, name: str, latest_batch: bool = False) -> pd.DataFrame:
        df = io.read(layer, name)
        return conform(name, df) if name in ROW_ORDER else df

    def write(self, layer: str, name: str, df, mode: str = "replace") -> int:
        df = as_frame(df)
        if mode == "append" and (paths.data_dir() / layer / f"{name}.parquet").exists():
            df = pd.concat([io.read(layer, name), df], ignore_index=True)
        io.write(df, layer, name)
        return len(df)

    def publish_build(self, build_db: str, tables: list[tuple[str, str]]) -> dict[str, int]:
        con = duckdb.connect(build_db, read_only=True)
        try:
            return {f"{la}.{n}": self.write(la, n, con.execute(f"SELECT * FROM {la}.{n}").df()) for la, n in tables}
        finally:
            con.close()

    def promote(self, names: list[str]) -> dict[str, int]:
        out = {}
        for name in names:
            src = paths.layer("gold_staging") / f"{name}.parquet"
            dst = paths.layer("gold") / f"{name}.parquet"
            tmp = dst.with_suffix(".tmp")
            shutil.copyfile(src, tmp)
            tmp.replace(dst)                 # atomic per file: a reader never sees half a table
            out[name] = len(pd.read_parquet(dst))
        return out

    def snapshot_id(self, layer: str, name: str):
        return None

    def maintain(self, *args, **kwargs) -> list[dict]:
        return []                        # Parquet files replaced in place: no snapshots, no orphans
