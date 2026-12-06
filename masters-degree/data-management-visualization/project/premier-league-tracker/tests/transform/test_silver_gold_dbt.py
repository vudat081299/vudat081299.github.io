"""Offline dbt Silver/Gold build, deduplication, and idempotency tests using golden sample."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import duckdb

from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging
from pipelines.ingestion import ingest_zenodo
from pipelines.ingestion.base import read_csv_rows

DBT_DIR = Path("/app/dbt") if Path("/app/dbt").exists() else Path("dbt")
SAMPLES_DIR = Path("/app/samples") if Path("/app/samples").exists() else Path("samples")


def test_dbt_silver_gold_dedup_and_idempotency(tmp_path: Path):
    db_path = tmp_path / "epl_test.duckdb"
    headers, rows = read_csv_rows(SAMPLES_DIR / "zenodo_sample.csv")
    records = [
        ingest_zenodo.parse_zenodo_row(raw, row_num, ingested_at="2026-12-02T10:00:00Z", run_id="r1")
        for row_num, raw in rows
    ]
    # Append a duplicate of row 1 with newer _ingested_at to verify Silver deduplication
    dup = dict(records[0])
    dup["_ingested_at"] = "2026-12-02T11:00:00Z"
    dup["_run_id"] = "r2"
    records.append(dup)

    arrow_tbl = ingest_zenodo.build_zenodo_arrow(headers, records)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
        con.register("_bronze_sample", arrow_tbl)
        con.execute("CREATE TABLE bronze.zenodo_epl_matches_raw AS SELECT * FROM _bronze_sample")
        con.unregister("_bronze_sample")
    finally:
        con.close()

    env = os.environ.copy()
    env["DBT_TARGET"] = "local_test"
    env["DBT_LOCAL_DUCKDB_PATH"] = str(db_path)

    for _ in range(2):
        proc = subprocess.run(
            ["dbt", "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"dbt build failed:\n{proc.stdout}\n{proc.stderr}"

    con = duckdb.connect(str(db_path))
    try:
        assert con.execute("SELECT COUNT(*) FROM silver.fact_match").fetchone()[0] == 25
        assert con.execute("SELECT COUNT(*) FROM silver.fact_team_match").fetchone()[0] == 50
        assert con.execute("SELECT COUNT(*) FROM gold_staging.bq1_match_outliers").fetchone()[0] == 25
        assert con.execute("SELECT COUNT(*) FROM gold_staging.bq4_home_advantage_sprt").fetchone()[0] == 50
        assert con.execute("SELECT COUNT(*) FROM silver.fact_match WHERE season_id < '2018-19' AND (xg_home IS NOT NULL OR xg_away IS NOT NULL)").fetchone()[0] == 0

        bq3_cnt = build_bq3_team_cusum_staging(con, alias=None)
        assert bq3_cnt == 50
    finally:
        con.close()
