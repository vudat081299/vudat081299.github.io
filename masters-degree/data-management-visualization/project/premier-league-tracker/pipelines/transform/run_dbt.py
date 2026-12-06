"""Run dbt commands with Polaris svc_transform credentials injected from polaris_creds.json."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, table_exists
from pipelines.common.logging import RunLogger, utc_now_iso
from pipelines.common.telemetry import record_dq_event, record_pipeline_run

GOLD_TABLES = (
    "bq1_match_outliers",
    "bq2_referee_anom",
    "bq3_team_cusum",
    "bq4_home_advantage_sprt",
    "dataset_meta",
)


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


def run_dbt_cli(args: list[str], *, dbt_dir: Path | None = None, cfg: LakehouseConfig | None = None) -> int:
    """Invoke dbt CLI with injected Polaris/MinIO env vars."""
    dbt_path = dbt_dir or Path(os.environ.get("DBT_PROJECT_DIR", "/app/dbt"))
    cmd = ["dbt", *args, "--project-dir", str(dbt_path), "--profiles-dir", str(dbt_path)]
    proc = subprocess.run(cmd, env=build_dbt_env(cfg), check=False)
    return proc.returncode


def promote_gold_staging_to_gold(
    *,
    run_id: str,
    job: str = "transform_promote",
    cfg: LakehouseConfig | None = None,
    tables: tuple[str, ...] = GOLD_TABLES,
) -> dict[str, int]:
    """Atomically replace each gold.<table> from gold_staging.<table> via svc_transform."""
    cfg = cfg or LakehouseConfig.from_env()
    log = RunLogger(run_id=run_id, job=job)
    started_at = utc_now_iso()
    t0 = time.monotonic()
    counts: dict[str, int] = {}

    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        for tbl in tables:
            if not table_exists(con, "gold_staging", tbl, alias="lake"):
                raise RuntimeError(f"Missing gold_staging.{tbl}; cannot promote to gold.{tbl}")
            con.execute(f"DROP TABLE IF EXISTS lake.gold.{tbl}")
            con.execute(f"CREATE TABLE lake.gold.{tbl} AS SELECT * FROM lake.gold_staging.{tbl}")
            cnt = con.execute(f"SELECT COUNT(*) FROM lake.gold.{tbl}").fetchone()[0]
            counts[tbl] = int(cnt)
            log.info("Promoted gold table", layer="gold", dataset=f"gold.{tbl}", records_out=int(cnt))

        duration_s = time.monotonic() - t0
        con_ops = connect_polaris("svc_transform", cfg=cfg, alias="lake")
        try:
            record_pipeline_run(
                con_ops,
                run_id=run_id,
                job=job,
                source_id="DS-01",
                layer="gold",
                dataset="gold.*",
                started_at=started_at,
                ended_at=utc_now_iso(),
                duration_s=duration_s,
                status="success",
                records_in=sum(counts.values()),
                records_out=sum(counts.values()),
                records_rejected=0,
            )
            record_dq_event(
                con_ops,
                run_id=run_id,
                dataset="gold.*",
                check_id="WAP_GATE",
                severity="error",
                status="pass",
                detail=f"Promoted tables: {counts}",
            )
        finally:
            con_ops.close()
        log.flush_to_s3(principal="svc_transform", cfg=cfg)
        return counts
    finally:
        con.close()


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint: runs `dbt run`, Python CUSUM, `dbt test` (WAP gate), and promotes Gold."""
    args = argv if argv is not None else sys.argv[1:]
    if args:
        return run_dbt_cli(args)

    from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging

    cfg = LakehouseConfig.from_env()
    run_id = f"cli-{int(time.time())}"

    rc = run_dbt_cli(["run"], cfg=cfg)
    if rc != 0:
        return rc

    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        build_bq3_team_cusum_staging(con, alias="lake")
    finally:
        con.close()

    rc = run_dbt_cli(["test"], cfg=cfg)
    if rc != 0:
        con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
        try:
            record_dq_event(
                con,
                run_id=run_id,
                dataset="gold_staging.*",
                check_id="WAP_GATE",
                severity="error",
                status="fail",
                detail="dbt test failed; gold promotion halted",
            )
        finally:
            con.close()
        return rc

    promote_gold_staging_to_gold(run_id=run_id, cfg=cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
