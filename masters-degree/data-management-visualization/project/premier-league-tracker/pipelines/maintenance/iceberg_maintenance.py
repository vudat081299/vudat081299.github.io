"""Weekly Iceberg catalog housekeeping & ops telemetry."""
from __future__ import annotations

import time

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, table_exists
from pipelines.common.logging import RunLogger, utc_now_iso
from pipelines.common.telemetry import record_pipeline_run

MANAGED_TABLES = [
    ("bronze", "zenodo_epl_matches_raw"),
    ("bronze", "football_data_odds_raw"),
    ("silver", "fact_match"),
    ("silver", "fact_match_odds"),
    ("silver", "fact_team_match"),
    ("silver", "fact_team_season_summary"),
    ("gold", "bq1_match_outliers"),
    ("gold", "bq2_referee_anom"),
    ("gold", "bq3_team_cusum"),
    ("gold", "bq4_home_advantage_sprt"),
    ("gold", "dataset_meta"),
]


def run_iceberg_maintenance(*, run_id: str, cfg: LakehouseConfig | None = None) -> dict[str, int]:
    """Audit Iceberg table row counts and record maintenance run in ops.pipeline_runs."""
    cfg = cfg or LakehouseConfig.from_env()
    log = RunLogger(run_id=run_id, job="weekly_iceberg_maintenance")
    started_at = utc_now_iso()
    t0 = time.monotonic()
    summary: dict[str, int] = {}

    con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
    try:
        for ns, tbl in MANAGED_TABLES:
            if table_exists(con, ns, tbl, alias="lake"):
                cnt = con.execute(f"SELECT COUNT(*) FROM lake.{ns}.{tbl}").fetchone()[0]
                summary[f"{ns}.{tbl}"] = int(cnt)
                log.info("Audited Iceberg table", layer=ns, dataset=f"{ns}.{tbl}", records_out=int(cnt))

        record_pipeline_run(
            con,
            run_id=run_id,
            job="weekly_iceberg_maintenance",
            source_id="MAINT",
            layer="ops",
            dataset="epl_lakehouse.*",
            started_at=started_at,
            ended_at=utc_now_iso(),
            duration_s=time.monotonic() - t0,
            status="success",
            records_in=len(summary),
            records_out=sum(summary.values()),
            records_rejected=0,
        )
        log.flush_to_s3(principal="svc_transform", cfg=cfg)
        return summary
    finally:
        con.close()
