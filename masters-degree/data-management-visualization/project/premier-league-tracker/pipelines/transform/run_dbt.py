"""Run dbt commands with Polaris svc_transform credentials injected from polaris_creds.json, with ops.* telemetry."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import duckdb
import yaml

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, table_exists
from pipelines.common.logging import RunLogger, utc_now_iso
from pipelines.common.telemetry import (
    dbt_model_results,
    dbt_test_checks,
    record_dq_event,
    record_pipeline_run,
    record_stage_failure,
)

GOLD_TABLES = (
    "bq1_match_outliers",
    "bq2_referee_anom",
    "bq3_team_cusum",
    "bq4_home_advantage_sprt",
    "dataset_meta",
)

TRANSFORM_SOURCE_IDS = "DS-01,DS-02,DS-08"

# records_in of a table = rows of the table it is built from (telemetry-spec.md row flow); other tables: records_out
RECORDS_IN_FROM = {
    "silver.fact_match": "bronze.zenodo_epl_matches_raw",
    "silver.fact_match_odds": "bronze.football_data_odds_raw",
    "silver.fact_team_match": "silver.fact_match",
    "silver.fact_team_season_summary": "silver.fact_team_match",
    "gold_staging.bq1_match_outliers": "silver.fact_match",
    "gold_staging.bq2_referee_anom": "silver.fact_match",
    "gold_staging.bq3_team_cusum": "silver.fact_team_match",
    "gold_staging.bq4_home_advantage_sprt": "silver.fact_match",
}


def build_dbt_env(cfg: LakehouseConfig | None = None) -> dict[str, str]:
    """Return environment dict with Polaris svc_transform and MinIO vars populated for dbt."""
    cfg = cfg or LakehouseConfig.from_env()
    env = os.environ.copy()
    parsed = urlparse(cfg.minio_endpoint)
    env.setdefault("MINIO_ENDPOINT_HOST", parsed.netloc or parsed.path)
    env.setdefault("MINIO_USE_SSL", "true" if parsed.scheme == "https" else "false")
    env.setdefault("POLARIS_URL", cfg.polaris_url)
    env.setdefault("POLARIS_CATALOG", cfg.polaris_catalog)
    env.setdefault("MINIO_REGION", cfg.minio_region)

    if env.get("DBT_TARGET", "dev") == "dev" and cfg.polaris_creds_file.exists():
        client_id, client_secret = cfg.polaris_credentials("svc_transform")
        env["POLARIS_TRANSFORM_CLIENT_ID"] = client_id
        env["POLARIS_TRANSFORM_CLIENT_SECRET"] = client_secret
    return env


def default_dbt_dir() -> Path:
    return Path(os.environ.get("DBT_PROJECT_DIR", "/app/dbt"))


def run_dbt_cli(args: list[str], *, dbt_dir: Path | None = None, cfg: LakehouseConfig | None = None) -> int:
    """Invoke dbt CLI with injected Polaris/MinIO env vars."""
    dbt_path = dbt_dir or default_dbt_dir()
    cmd = ["dbt", *args, "--project-dir", str(dbt_path), "--profiles-dir", str(dbt_path)]
    proc = subprocess.run(cmd, env=build_dbt_env(cfg), check=False)
    return proc.returncode


def read_dbt_artifacts(dbt_dir: Path) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """(run_results, manifest) of the last dbt command, or None when it wrote no results."""
    target = dbt_dir / "target"
    if not (target / "run_results.json").exists() or not (target / "manifest.json").exists():
        return None
    return (
        json.loads((target / "run_results.json").read_text(encoding="utf-8")),
        json.loads((target / "manifest.json").read_text(encoding="utf-8")),
    )


def _count(con: duckdb.DuckDBPyConnection, relation: str) -> int | None:
    try:
        return int(con.execute(f"SELECT COUNT(*) FROM {relation}").fetchall()[0][0])
    except duckdb.Error:
        return None


def record_dbt_run_telemetry(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    dbt_dir: Path,
    alias: str = "lake",
) -> int:
    """One ops.pipeline_runs row per table model of the last `dbt run` (REQ-17); returns failed rows."""
    artifacts = read_dbt_artifacts(dbt_dir)
    if artifacts is None:
        return 0
    failed = 0
    for m in dbt_model_results(*artifacts):
        if m["status"] == "skipped":
            continue
        if m["status"] != "success":
            failed += 1
            record_stage_failure(
                con,
                run_id=run_id,
                job="dbt_run",
                source_id=TRANSFORM_SOURCE_IDS,
                layer=m["layer"],
                dataset=m["dataset"],
                started_at=m["started_at"],
                error_message=str(m["message"]),
                alias=alias,
            )
            continue
        records_out = _count(con, m["relation"]) or 0
        upstream = RECORDS_IN_FROM.get(m["dataset"])
        records_in = _count(con, f'"{m["database"]}".{upstream}') if upstream else records_out
        record_pipeline_run(
            con,
            run_id=run_id,
            job="dbt_run",
            source_id=TRANSFORM_SOURCE_IDS,
            layer=m["layer"],
            dataset=m["dataset"],
            started_at=m["started_at"],
            ended_at=m["ended_at"],
            duration_s=m["duration_s"],
            status="success",
            records_in=records_in or 0,
            records_out=records_out,
            records_rejected=0,
            alias=alias,
        )
    return failed


def record_dbt_test_telemetry(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    dbt_dir: Path,
    contracts_dir: Path,
    alias: str = "lake",
) -> list[dict[str, Any]]:
    """One ops.dq_results row per DQ id (or test without one) of the last `dbt test` (REQ-16)."""
    artifacts = read_dbt_artifacts(dbt_dir)
    if artifacts is None:
        return []
    rules = yaml.safe_load((contracts_dir / "dq-rules.yaml").read_text(encoding="utf-8"))["rules"]
    checks = dbt_test_checks(*artifacts, rule_datasets={r["id"]: r["dataset"] for r in rules})
    for chk in checks:
        record_dq_event(
            con,
            run_id=run_id,
            dataset=chk["dataset"],
            check_id=chk["check_id"],
            severity=chk["severity"],
            status=chk["status"],
            detail=chk["detail"],
            rows_checked=_count(con, chk["relation"]) if chk["relation"] else None,
            rows_failed=chk["rows_failed"],
            alias=alias,
        )
    return checks


def _clear_run_results(dbt_dir: Path) -> None:
    (dbt_dir / "target" / "run_results.json").unlink(missing_ok=True)


def dbt_run_stage(*, run_id: str, cfg: LakehouseConfig | None = None, dbt_dir: Path | None = None) -> int:
    """`dbt run` (silver, gold_staging) with one ops.pipeline_runs row per table; returns the dbt exit code."""
    cfg = cfg or LakehouseConfig.from_env()
    dbt_dir = dbt_dir or default_dbt_dir()
    started_at = utc_now_iso()
    _clear_run_results(dbt_dir)
    rc = run_dbt_cli(["run"], dbt_dir=dbt_dir, cfg=cfg)
    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        failed = record_dbt_run_telemetry(con, run_id=run_id, dbt_dir=dbt_dir)
        if rc != 0 and failed == 0:
            record_stage_failure(
                con,
                run_id=run_id,
                job="dbt_run",
                source_id=TRANSFORM_SOURCE_IDS,
                layer="silver",
                dataset="silver.*",
                started_at=started_at,
                error_message=f"dbt run exited with {rc}",
            )
    finally:
        con.close()
    return rc


def bq3_stage(*, run_id: str, cfg: LakehouseConfig | None = None) -> int:
    """Python CUSUM build -> gold_staging.bq3_team_cusum with its ops.pipeline_runs row."""
    from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging

    cfg = cfg or LakehouseConfig.from_env()
    started_at = utc_now_iso()
    t0 = time.monotonic()
    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        try:
            rows = build_bq3_team_cusum_staging(con, alias="lake")
        except Exception as exc:
            record_stage_failure(
                con,
                run_id=run_id,
                job="bq3_cusum",
                source_id=TRANSFORM_SOURCE_IDS,
                layer="gold_staging",
                dataset="gold_staging.bq3_team_cusum",
                started_at=started_at,
                error_message=f"{type(exc).__name__}: {exc}",
            )
            raise
        record_pipeline_run(
            con,
            run_id=run_id,
            job="bq3_cusum",
            source_id=TRANSFORM_SOURCE_IDS,
            layer="gold_staging",
            dataset="gold_staging.bq3_team_cusum",
            started_at=started_at,
            ended_at=utc_now_iso(),
            duration_s=time.monotonic() - t0,
            status="success",
            records_in=_count(con, "lake.silver.fact_team_match") or 0,
            records_out=rows,
            records_rejected=0,
        )
        return rows
    finally:
        con.close()


def dbt_test_stage(*, run_id: str, cfg: LakehouseConfig | None = None, dbt_dir: Path | None = None) -> int:
    """WAP gate: `dbt test` with one ops.dq_results row per DQ id; a failing gate also writes WAP_GATE fail
    and a `failed` ops.pipeline_runs row. Returns the dbt exit code."""
    cfg = cfg or LakehouseConfig.from_env()
    dbt_dir = dbt_dir or default_dbt_dir()
    started_at = utc_now_iso()
    _clear_run_results(dbt_dir)
    rc = run_dbt_cli(["test"], dbt_dir=dbt_dir, cfg=cfg)
    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        checks = record_dbt_test_telemetry(con, run_id=run_id, dbt_dir=dbt_dir, contracts_dir=cfg.contracts_dir)
        if rc != 0:
            failing = sorted({c["check_id"] for c in checks if c["status"] == "fail" and c["severity"] == "error"})
            detail = f"dbt test exited with {rc}; failing: {', '.join(failing) or 'see dbt log'}; gold promotion halted"
            record_dq_event(
                con,
                run_id=run_id,
                dataset="gold_staging.*",
                check_id="WAP_GATE",
                severity="error",
                status="fail",
                detail=detail,
            )
            record_stage_failure(
                con,
                run_id=run_id,
                job="dbt_test",
                source_id=TRANSFORM_SOURCE_IDS,
                layer="gold_staging",
                dataset="gold_staging.*",
                started_at=started_at,
                error_message=detail,
            )
    finally:
        con.close()
    return rc


def promote_gold_staging_to_gold(
    *,
    run_id: str,
    job: str = "transform_promote",
    cfg: LakehouseConfig | None = None,
    tables: tuple[str, ...] = GOLD_TABLES,
) -> dict[str, int]:
    """Replace each gold.<table> from gold_staging.<table> via svc_transform; one ops.pipeline_runs row per table."""
    cfg = cfg or LakehouseConfig.from_env()
    log = RunLogger(run_id=run_id, job=job)
    counts: dict[str, int] = {}

    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        for tbl in tables:
            started_at = utc_now_iso()
            t0 = time.monotonic()
            try:
                if not table_exists(con, "gold_staging", tbl, alias="lake"):
                    raise RuntimeError(f"Missing gold_staging.{tbl}; cannot promote to gold.{tbl}")
                staged = int(con.execute(f"SELECT COUNT(*) FROM lake.gold_staging.{tbl}").fetchall()[0][0])
                con.execute(f"DROP TABLE IF EXISTS lake.gold.{tbl}")
                con.execute(f"CREATE TABLE lake.gold.{tbl} AS SELECT * FROM lake.gold_staging.{tbl}")
                cnt = int(con.execute(f"SELECT COUNT(*) FROM lake.gold.{tbl}").fetchall()[0][0])
            except Exception as exc:
                record_stage_failure(
                    con,
                    run_id=run_id,
                    job=job,
                    source_id=TRANSFORM_SOURCE_IDS,
                    layer="gold",
                    dataset=f"gold.{tbl}",
                    started_at=started_at,
                    error_message=f"{type(exc).__name__}: {exc}",
                )
                raise
            counts[tbl] = cnt
            record_pipeline_run(
                con,
                run_id=run_id,
                job=job,
                source_id=TRANSFORM_SOURCE_IDS,
                layer="gold",
                dataset=f"gold.{tbl}",
                started_at=started_at,
                ended_at=utc_now_iso(),
                duration_s=time.monotonic() - t0,
                status="success",
                records_in=staged,
                records_out=cnt,
                records_rejected=0,
            )
            log.info("Promoted gold table", layer="gold", dataset=f"gold.{tbl}", records_out=cnt)

        record_dq_event(
            con,
            run_id=run_id,
            dataset="gold.*",
            check_id="WAP_GATE",
            severity="error",
            status="pass",
            detail=f"Promoted tables: {counts}",
        )
        log.flush_to_s3(principal="svc_transform", cfg=cfg)
        return counts
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: runs `dbt run`, Python CUSUM, `dbt test` (WAP gate), and promotes Gold."""
    args = argv if argv is not None else sys.argv[1:]
    if args:
        return run_dbt_cli(args)

    cfg = LakehouseConfig.from_env()
    run_id = f"cli-{int(time.time())}"

    rc = dbt_run_stage(run_id=run_id, cfg=cfg)
    if rc != 0:
        return rc
    bq3_stage(run_id=run_id, cfg=cfg)
    rc = dbt_test_stage(run_id=run_id, cfg=cfg)
    if rc != 0:
        return rc
    promote_gold_staging_to_gold(run_id=run_id, cfg=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
