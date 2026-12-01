"""Dagster asset graph for the EPL batch. Same graph in both modes (orchestration/lakehouse.py):

    EPL_MODE=lake   Iceberg in Polaris on MinIO, silver built by dbt   (make up && make run)
    EPL_MODE=lite   Parquet in data/ + data/epl_local.duckdb, silver built by silver.py   (make up-lite)

    bronze_zenodo_matches ─┐
                           ├─ silver_matches ─ silver_manager_events ─ dq_gate ─┬─ gold_bq1 ─┐
    bronze_wiki_managers ──┘                                                     ├─ gold_bq2 ─┤
                                                     one asset per BQS entry  ──>├─ gold_bq3 ─┼─ gold_audit ─ promote_gold ─ serving ─ iceberg_maintenance
                                                                                 └─ gold_bq4 ─┘
Every asset wraps the starter's pure functions and appends one row to ops.pipeline_runs (Dagster run_id).
Write-audit-publish: analytics write gold_staging.*; gold_audit checks them; only promote_gold touches gold.*.
If any step fails, promote_gold does not run and gold keeps serving the previous snapshot.
iceberg_maintenance (lake only) compacts, expires snapshots and deletes orphan files in silver, gold_staging, gold,
ops; one row per table in ops.iceberg_maintenance. Bronze and quarantine are append-only lineage, kept whole.
Adding a BQ that reads existing silver tables (SILVER_INPUTS in pipelines/analytics/__init__.py): a module in
pipelines/analytics + a line in BQS (+ its dbt model in gold_staging/, found by name); this file does not change.
Its dashboard panel is one line in CHARTS of infra/superset/register.py.
Adding a BQ that needs a new source changes this file too: a bronze asset and a silver asset (both in Definitions
below), the silver asset in the deps of dq_gate; a dbt silver model also goes into DBT_SILVER and DBT_SELECT; the
same steps in pipelines/run_local.py; the new silver table in SILVER_INPUTS (tests/infra/test_registry.py checks it).
"""
import os
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dagster import (AssetExecutionContext, DagsterRunStatus, Definitions, Failure, MetadataValue, RunsFilter,
                     ScheduleDefinition, asset, define_asset_job, in_process_executor)

from orchestration.lakehouse import mode, store
from pipelines.analytics import BQS
from pipelines.common import io, paths
from pipelines.ingestion import landing, wiki_managers, zenodo_matches
from pipelines.transform import managers, quality, silver

STARTER = Path(__file__).resolve().parents[1]
DBT_SILVER = [("silver", t) for t in ("fact_match", "fact_team_match", "dim_team", "dim_season", "dim_referee",
                                      "team_name_map")]
# The SQL half of each BQ, found by name: dbt/models/gold_staging/<BQ id>_*.sql (a BQ without one has no file).
DBT_GOLD_STAGING = [("gold_staging", p.stem) for p in sorted((STARTER / "dbt/models/gold_staging").glob("bq*.sql"))]
DBT_SELECT = " ".join("+" + n for n in ["fact_team_match", "dim_team", "dim_season", "dim_referee"]
                      + [t for _, t in DBT_GOLD_STAGING])


def record(context: AssetExecutionContext, t0: float, rows: dict, principal: str = "svc_transform") -> None:
    """ops.pipeline_runs: one row per asset per run; run_id links Dagster, bronze._run_id and ops.*."""
    row = {"run_id": context.run_id, "asset": context.asset_key.to_user_string(), "mode": mode(),
           "finished_at": datetime.now(timezone.utc).replace(tzinfo=None), "seconds": round(time.time() - t0, 3),
           "rows_out": int(sum(rows.values())), "tables": "; ".join(f"{k}={v}" for k, v in rows.items())}
    store(principal).write("ops", "pipeline_runs", pd.DataFrame([row]), mode="append")
    context.add_output_metadata({"rows": MetadataValue.json(rows), "seconds": row["seconds"]})


# ---------------------------------------------------------------- bronze (svc_ingest)
@asset(group_name="bronze", description="DS-01 Zenodo CSV, SHA-256 checked, landed, rows checked against the contract; "
                                         "every raw column + provenance; rejected rows to quarantine")
def bronze_zenodo_matches(context: AssetExecutionContext) -> None:
    t0 = time.time()
    raw_dir = paths.layer("bronze") / "raw"
    from_file = os.environ.get("EPL_ZENODO_FILE")          # `make run ZENODO=...` avoids a download
    row = zenodo_matches.download(raw_dir, context.run_id, from_file=Path(from_file) if from_file else None)
    s = store("svc_ingest")
    if mode() == "lake" and row["action"] == "verified" and "zenodo_matches_raw" in s.tables("bronze"):
        context.log.info("raw file unchanged since the last load: bronze not appended")
        return record(context, t0, {"bronze.zenodo_matches_raw": 0}, "svc_ingest")
    landed = landing.land(raw_dir / zenodo_matches.FILE_NAME, zenodo_matches.SOURCE_ID, context.run_id, row["sha256"])
    raw = zenodo_matches.load_bronze(raw_dir / zenodo_matches.FILE_NAME, context.run_id)
    df, rejected = landing.split_rows(raw, landing.load_schema("zenodo_matches"), context.run_id)
    how = "append" if mode() == "lake" else "replace"
    n = s.write("bronze", "zenodo_matches_raw", df, mode=how)
    if len(rejected):
        s.write("quarantine", "zenodo_matches_rejected", rejected, mode=how)
    s.write("ops", "ingest_checks", pd.DataFrame([{
        "run_id": context.run_id, "source_id": zenodo_matches.SOURCE_ID, "file": row["file"], "sha256": row["sha256"],
        "landing": landed["action"], "rows_in": len(raw), "rows_bronze": len(df), "rows_rejected": len(rejected),
        "checked_at": datetime.now(timezone.utc).replace(tzinfo=None)}]), mode="append")
    record(context, t0, {"bronze.zenodo_matches_raw": len(df), "quarantine.zenodo_matches_rejected": len(rejected)},
           "svc_ingest")
    context.log.info(f"{row['action']} sha256={row['sha256'][:12]}..., landing {landed['action']}, "
                     f"{len(rejected)} rows rejected, {n} rows in table")


@asset(group_name="bronze", description="DS-02 Wikipedia managerial changes (cached pages, 1 request / 2 s); "
                                         "revision id of every page in coverage and data/bronze/manifest_wiki.csv")
def bronze_wiki_managers(context: AssetExecutionContext) -> None:
    t0 = time.time()
    cache = paths.layer("cache") / "wikipedia"
    years = range(wiki_managers.FIRST, wiki_managers.LAST + 1)
    fetched = wiki_managers.fetch_pages(cache, years)       # only missing pages hit the network
    wiki_managers.write_manifest(fetched, paths.layer("bronze") / "manifest_wiki.csv")   # url + revision per page
    changes, cov = wiki_managers.parse_cache(cache, years)  # cov.revision_id: the text this run parsed
    stamp = {"_ingested_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "_run_id": context.run_id}
    s = store("svc_ingest")
    how = "append" if mode() == "lake" else "replace"
    s.write("bronze", "wiki_manager_changes", changes.assign(**stamp), mode=how)
    s.write("bronze", "wiki_manager_coverage", cov.assign(**stamp), mode=how)
    record(context, t0, {"bronze.wiki_manager_changes": len(changes)}, "svc_ingest")


# ---------------------------------------------------------------- silver (svc_transform)
def run_dbt(context: AssetExecutionContext, select: str) -> str:
    """dbt build (models + tests) into a scratch DuckDB file; returns its path. A failing error test
    (DQ-0xx) makes dbt exit 1 and the asset fail before anything is published."""
    work = Path(tempfile.mkdtemp(prefix=f"epl_dbt_{context.run_id[:8]}_"))
    target = "dev" if mode() == "lake" else "lite"
    env = {**os.environ, "DBT_TARGET": target, "DBT_DUCKDB_PATH": str(work / "build.duckdb"),
           "DBT_TARGET_PATH": str(work / "target"), "DBT_LOG_PATH": str(work / "logs")}
    if target == "dev":
        import json
        cred = json.loads((Path(os.environ["POLARIS_CREDENTIALS_DIR"]) / "svc_transform" / "credentials.json")
                          .read_text())
        env.update(POLARIS_CLIENT_ID=cred["client_id"], POLARIS_CLIENT_SECRET=cred["client_secret"])
    cmd = ["dbt", "--no-use-colors", "build", "--project-dir", "dbt", "--profiles-dir", "dbt", "--select", select]
    p = subprocess.run(cmd, cwd=STARTER, env=env, capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if any(k in line for k in ("WARN", "ERROR", "FAIL", "Done.")):
            context.log.info(line)
    if p.returncode:
        raise Failure(f"dbt build failed (exit {p.returncode}); nothing published", metadata={
            "dbt_log_tail": MetadataValue.text(p.stdout[-4000:])})
    return str(work / "build.duckdb")


@asset(group_name="silver", deps=[bronze_zenodo_matches],
       description="lake: dbt stg_zenodo_matches -> silver.fact_match, fact_team_match, dim_* (+ DQ tests); "
                   "lite: pipelines/transform/silver.py")
def silver_matches(context: AssetExecutionContext) -> None:
    t0 = time.time()
    s = store()
    if mode() == "lake":
        build = run_dbt(context, DBT_SELECT)
        rows = s.publish_build(build, DBT_SILVER + DBT_GOLD_STAGING)
    else:
        fact = silver.build_fact_match(s.read("bronze", "zenodo_matches_raw"))
        tm = silver.build_team_match(fact)
        rows = {"silver.fact_match": s.write("silver", "fact_match", fact),
                "silver.fact_team_match": s.write("silver", "fact_team_match", tm)}
    record(context, t0, rows)


@asset(group_name="silver", deps=[silver_matches, bronze_wiki_managers],
       description="pipelines/transform/managers.py (Python: a loop over each team's match timeline)")
def silver_manager_events(context: AssetExecutionContext) -> None:
    t0 = time.time()
    s = store()
    changes = s.read("bronze", "wiki_manager_changes", latest_batch=True).drop(columns=["_ingested_at", "_run_id"])
    tm = s.read("silver", "fact_team_match")
    events = managers.build_manager_events(changes, tm)
    z = managers.zenodo_manager_changes(tm)
    _, per_season = managers.cross_check(events, z, tm)
    rows = {"silver.manager_events": s.write("silver", "manager_events", events),
            "silver.zenodo_manager_changes": s.write("silver", "zenodo_manager_changes", z),
            "gold_staging.dq_manager_crosscheck": s.write("gold_staging", "dq_manager_crosscheck", per_season)}
    record(context, t0, rows)


@asset(group_name="silver", deps=[silver_manager_events],
       description="pipelines/transform/quality.py: DQ-0xx block (no gold), DQ-1xx/2xx flag, "
                   "DQ-301 quarantines xG per season (the BQ methods skip those seasons)")
def dq_gate(context: AssetExecutionContext) -> None:
    t0 = time.time()
    s = store()
    fact = s.read("silver", "fact_match")
    summary, rows = quality.run_rules(fact)
    per_season = s.read("gold_staging", "dq_manager_crosscheck")
    summary = pd.concat([summary, pd.DataFrame([quality.manager_rule(per_season), quality.referee_rule(fact)])],
                        ignore_index=True)
    xg = quality.xg_season_check(fact)                     # DQ-301 per season (gold.dq_xg_seasons)
    s.write("gold_staging", "dq_results", summary)
    s.write("gold_staging", "dq_rows", rows)
    s.write("gold_staging", "dq_xg_seasons", xg)
    s.write("ops", "dq_results", summary.assign(run_id=context.run_id), mode="append")
    record(context, t0, {"gold_staging.dq_results": len(summary), "gold_staging.dq_xg_seasons": len(xg)})
    context.add_output_metadata({
        "violations": MetadataValue.md(summary[["rule_id", "severity", "violations"]].to_markdown(index=False)),
        "xg_usable_seasons": MetadataValue.json(quality.xg_usable_seasons(xg))})
    blocked = quality.blocking(summary)
    if len(blocked):
        raise Failure(f"blocking DQ rules failed: {list(blocked.rule_id)}; gold not built")


# ---------------------------------------------------------------- gold_staging, one asset per BQ
def bq_asset(bq):
    @asset(name=f"gold_{bq.id}", group_name="questions", deps=[dq_gate],
           description=f"{bq.label}: {bq.module}.run -> gold_staging.{', '.join(bq.outputs)}")
    def _bq(context: AssetExecutionContext) -> None:
        t0 = time.time()
        s = store()
        result = bq.load().run(*[s.read("silver", t) for t in bq.inputs])
        result = result if isinstance(result, tuple) else (result,)
        if len(result) != len(bq.outputs):
            raise Failure(f"{bq.module}.run returned {len(result)} tables, BQS lists {len(bq.outputs)}")
        rows = {f"gold_staging.{n}": s.write("gold_staging", n, df) for n, df in zip(bq.outputs, result)}
        record(context, t0, rows)
    return _bq


BQ_ASSETS = [bq_asset(bq) for bq in BQS]


# ---------------------------------------------------------------- audit + publish
def staged_tables() -> list[str]:
    names = ["dq_results", "dq_rows", "dq_manager_crosscheck", "dq_xg_seasons"] + [n for bq in BQS for n in bq.outputs]
    return names + ([n for _, n in DBT_GOLD_STAGING] if mode() == "lake" else [])


@asset(group_name="publish", deps=BQ_ASSETS,
       description="Audit of write-audit-publish: every staged table exists; no BQ comes out with nothing")
def gold_audit(context: AssetExecutionContext) -> None:
    t0 = time.time()
    s = store()
    have = set(s.tables("gold_staging"))
    missing = [n for n in staged_tables() if n not in have]
    if missing:
        raise Failure(f"gold_staging tables missing: {missing}; gold keeps serving the previous run")
    rows = {n: len(s.read("gold_staging", n)) for n in staged_tables()}
    # One empty table can be a correct answer (BQ-1 variant B when DQ-301 quarantines every xG season);
    # a BQ whose tables are all empty, or an empty DQ summary, is a broken run.
    empty_bq = [bq.id for bq in BQS if all(rows[n] == 0 for n in bq.outputs)]
    if empty_bq or rows["dq_results"] == 0:
        raise Failure(f"nothing produced for {empty_bq or ['dq_results']}; gold keeps serving the previous run")
    context.log.info(f"empty but allowed: {[n for n, r in rows.items() if r == 0]}")
    record(context, t0, {f"gold_staging.{k}": v for k, v in rows.items()})


@asset(group_name="publish", deps=[gold_audit],
       description="Publish: gold_staging.* -> gold.*, one Iceberg commit per table (old gold serves until then)")
def promote_gold(context: AssetExecutionContext) -> None:
    t0 = time.time()
    rows = store().promote(staged_tables())
    record(context, t0, {f"gold.{k}": v for k, v in rows.items()})


@asset(group_name="publish", deps=[promote_gold],
       description="lite: PNG figures + data/epl_local.duckdb (read-only cache for Superset); "
                   "lake: Superset reads gold through Polaris as svc_bi, nothing to do")
def serving(context: AssetExecutionContext) -> None:
    t0 = time.time()
    if mode() == "lite":
        from pipelines.reporting import figures
        figs = figures.main([])
        db = io.export_duckdb()
        return record(context, t0, {"figures": len(figs), str(db.name): 1})
    record(context, t0, {})


@asset(group_name="publish", deps=[serving],
       description="lake: per table of silver, gold_staging, gold, ops: compaction (iceberg_rewrite_data_files), "
                   "expire snapshots (keep EPL_KEEP_SNAPSHOTS), delete orphan files; one row per table in "
                   "ops.iceberg_maintenance. bronze, quarantine: append-only lineage, kept whole. lite: nothing to do")
def iceberg_maintenance(context: AssetExecutionContext) -> None:
    t0 = time.time()
    if mode() != "lake":
        return record(context, t0, {})
    keep = int(os.environ.get("EPL_KEEP_SNAPSHOTS", "4"))
    min_age = float(os.environ.get("EPL_ORPHAN_MIN_AGE_MINUTES", "0"))
    # A file another run has written but not committed yet looks like an orphan: delete none while one is running.
    busy = [r.run_id for r in context.instance.get_runs(filters=RunsFilter(statuses=[
        DagsterRunStatus.STARTING, DagsterRunStatus.STARTED, DagsterRunStatus.CANCELING])) if r.run_id != context.run_id]
    if busy:
        context.log.warning(f"runs in progress {busy}: orphan files counted, not deleted")
    rows = store().maintain(keep=keep, min_age_minutes=min_age, delete_orphans=not busy)
    df = pd.DataFrame(rows).assign(run_id=context.run_id,
                                   finished_at=datetime.now(timezone.utc).replace(tzinfo=None))
    store().write("ops", "iceberg_maintenance", df, mode="append")
    totals = {k: int(df[k].sum()) for k in ("snapshots_before", "snapshots_after", "files_before", "files_after",
                                            "orphan_files", "orphan_bytes")}
    context.log.info(f"{len(df)} tables, keep {keep}: " + ", ".join(f"{k} {v}" for k, v in totals.items()))
    context.add_output_metadata({"totals": MetadataValue.json(totals)})
    record(context, t0, {"ops.iceberg_maintenance": len(df)})


# One process, assets one after another: Iceberg commits never race, and a laptop has RAM for one BQ at a time.
epl_batch = define_asset_job("epl_batch", selection="*", executor_def=in_process_executor)
daily = ScheduleDefinition(job=epl_batch, cron_schedule="0 4 * * *", execution_timezone="UTC")

defs = Definitions(
    assets=[bronze_zenodo_matches, bronze_wiki_managers, silver_matches, silver_manager_events, dq_gate,
            *BQ_ASSETS, gold_audit, promote_gold, serving, iceberg_maintenance],
    jobs=[epl_batch],
    schedules=[daily],
)
