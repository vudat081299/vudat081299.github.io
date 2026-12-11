"""Dagster entrypoint — registers Bronze, dbt Silver/Gold, CUSUM, WAP promotion, and maintenance."""

import json
import os
import urllib.request

from dagster import (
    AssetExecutionContext,
    Definitions,
    RunFailureSensorContext,
    ScheduleDefinition,
    asset,
    define_asset_job,
    run_failure_sensor,
)

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris
from pipelines.common.telemetry import record_dq_event
from pipelines.ingestion import ingest_football_data, ingest_wiki_managers, ingest_zenodo
from pipelines.ingestion.base import IngestSummary
from pipelines.maintenance.iceberg_maintenance import run_iceberg_maintenance
from pipelines.transform.run_dbt import (
    bq3_stage,
    dbt_run_stage,
    dbt_test_stage,
    promote_gold_staging_to_gold,
)


def _bronze_asset_result(context: AssetExecutionContext, summary: IngestSummary) -> dict:
    context.log.info(f"Bronze {summary.source_id} status={summary.status} out={summary.records_out}")
    if summary.status == "failed":
        raise RuntimeError(f"{summary.dataset}: {summary.error_message}")
    return {
        "status": summary.status,
        "records_in": summary.records_in,
        "records_out": summary.records_out,
        "records_rejected": summary.records_rejected,
    }


@asset(group_name="bronze")
def bronze_zenodo_epl_matches(context: AssetExecutionContext) -> dict:
    """Ingest DS-01 Zenodo EPL match CSV into bronze.zenodo_epl_matches_raw."""
    cfg = LakehouseConfig.from_env()
    con = connect_polaris("svc_ingest", cfg=cfg, alias="lake")
    try:
        return _bronze_asset_result(context, ingest_zenodo.ingest(con, cfg, run_id=context.run_id)[0])
    finally:
        con.close()


@asset(group_name="bronze")
def bronze_football_data_odds(context: AssetExecutionContext) -> dict:
    """Ingest DS-02 Football-Data.co.uk historical odds into bronze.football_data_odds_raw."""
    cfg = LakehouseConfig.from_env()
    con = connect_polaris("svc_ingest", cfg=cfg, alias="lake")
    try:
        return _bronze_asset_result(context, ingest_football_data.ingest(con, cfg, run_id=context.run_id)[0])
    finally:
        con.close()


@asset(group_name="bronze")
def bronze_wiki_manager_changes(context: AssetExecutionContext) -> dict:
    """Parse cached DS-08 Wikipedia pages (pinned revisions) into bronze.wiki_manager_changes."""
    cfg = LakehouseConfig.from_env()
    con = connect_polaris("svc_ingest", cfg=cfg, alias="lake")
    try:
        return _bronze_asset_result(context, ingest_wiki_managers.ingest(con, cfg, run_id=context.run_id)[0])
    finally:
        con.close()


@asset(
    group_name="silver_gold_staging",
    deps=[bronze_zenodo_epl_matches, bronze_football_data_odds, bronze_wiki_manager_changes],
)
def dbt_silver_and_gold_staging(context: AssetExecutionContext) -> str:
    """Run dbt models: staging -> silver.* -> gold_staging.* (ops.pipeline_runs row per table)."""
    rc = dbt_run_stage(run_id=context.run_id)
    if rc != 0:
        raise RuntimeError(f"dbt run failed with exit code {rc}")
    context.log.info("dbt run completed for silver and gold_staging")
    return "ok"


@asset(group_name="silver_gold_staging", deps=[dbt_silver_and_gold_staging])
def gold_bq3_team_cusum_staging(context: AssetExecutionContext) -> int:
    """Compute chronological resetting CUSUM in Python/DuckDB -> gold_staging.bq3_team_cusum."""
    rows = bq3_stage(run_id=context.run_id)
    context.log.info(f"Built gold_staging.bq3_team_cusum ({rows} rows)")
    return rows


@asset(
    group_name="gold",
    deps=[dbt_silver_and_gold_staging, gold_bq3_team_cusum_staging],
)
def promote_gold_tables(context: AssetExecutionContext) -> dict[str, int]:
    """WAP gate: run `dbt test` (ops.dq_results row per DQ id), then promote gold_staging.* -> gold.*."""
    rc = dbt_test_stage(run_id=context.run_id)
    if rc != 0:
        raise RuntimeError(f"WAP gate failed: dbt test exited with {rc}")

    counts = promote_gold_staging_to_gold(run_id=context.run_id, job="dagster_promote_gold")
    context.log.info(f"Promoted gold tables: {counts}")
    return counts


@asset(group_name="maintenance")
def iceberg_weekly_maintenance(context: AssetExecutionContext) -> dict[str, int]:
    """Audit Iceberg tables and log maintenance telemetry."""
    return run_iceberg_maintenance(run_id=context.run_id)


season_refresh_job = define_asset_job(
    name="season_refresh_job",
    selection=[
        bronze_zenodo_epl_matches,
        bronze_football_data_odds,
        bronze_wiki_manager_changes,
        dbt_silver_and_gold_staging,
        gold_bq3_team_cusum_staging,
        promote_gold_tables,
    ],
)

weekly_maintenance_job = define_asset_job(
    name="weekly_maintenance_job",
    selection=[iceberg_weekly_maintenance],
)

weekly_iceberg_maintenance_schedule = ScheduleDefinition(
    job=weekly_maintenance_job,
    cron_schedule="0 3 * * 0",
)


@run_failure_sensor
def pipeline_alert_sensor(context: RunFailureSensorContext) -> None:
    """Record run failures in ops.dq_results and notify ALERT_WEBHOOK_URL if configured."""
    cfg = LakehouseConfig.from_env()
    msg = str(context.failure_event.message or "Dagster run failed")
    try:
        con = connect_polaris("svc_transform", cfg=cfg, alias="lake")
        try:
            record_dq_event(
                con,
                run_id=context.dagster_run.run_id,
                dataset="dagster.pipeline",
                check_id="RUN_FAILURE",
                severity="error",
                status="fail",
                detail=msg[:500],
            )
        finally:
            con.close()
    except Exception as exc:
        context.log.warning(f"Failed to log run failure to ops.dq_results: {exc}")

    webhook = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
    if webhook:
        payload = json.dumps({
            "job": context.dagster_run.job_name,
            "run_id": context.dagster_run.run_id,
            "error": msg[:500],
        }).encode("utf-8")
        req = urllib.request.Request(webhook, data=payload, headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5)
        except Exception as exc:
            context.log.warning(f"Webhook alert failed: {exc}")


defs = Definitions(
    assets=[
        bronze_zenodo_epl_matches,
        bronze_football_data_odds,
        bronze_wiki_manager_changes,
        dbt_silver_and_gold_staging,
        gold_bq3_team_cusum_staging,
        promote_gold_tables,
        iceberg_weekly_maintenance,
    ],
    jobs=[season_refresh_job, weekly_maintenance_job],
    schedules=[weekly_iceberg_maintenance_schedule],
    sensors=[pipeline_alert_sensor],
)
