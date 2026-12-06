"""Ops telemetry writers for Polaris Iceberg `ops.pipeline_runs` and `ops.dq_results`, and dbt artifact parsers."""
from __future__ import annotations

import weakref
from datetime import datetime, timezone
from typing import Any

import duckdb
import pyarrow as pa

from pipelines.common.iceberg import append_arrow_to_iceberg, table_exists

PIPELINE_RUNS_SCHEMA = pa.schema([
    pa.field("run_id", pa.string(), nullable=False),
    pa.field("run_date", pa.string(), nullable=False),
    pa.field("job", pa.string(), nullable=False),
    pa.field("source_id", pa.string(), nullable=False),
    pa.field("layer", pa.string(), nullable=False),
    pa.field("dataset", pa.string(), nullable=False),
    pa.field("started_at", pa.string(), nullable=False),
    pa.field("ended_at", pa.string(), nullable=False),
    pa.field("duration_s", pa.float64(), nullable=False),
    pa.field("status", pa.string(), nullable=False),
    pa.field("records_in", pa.int64(), nullable=False),
    pa.field("records_out", pa.int64(), nullable=False),
    pa.field("records_rejected", pa.int64(), nullable=False),
    pa.field("schema_drift_count", pa.int64(), nullable=False),
    pa.field("error_message", pa.string(), nullable=True),
])

DQ_RESULTS_SCHEMA = pa.schema([
    pa.field("run_id", pa.string(), nullable=False),
    pa.field("run_date", pa.string(), nullable=False),
    pa.field("recorded_at", pa.string(), nullable=False),
    pa.field("dataset", pa.string(), nullable=False),
    pa.field("check_id", pa.string(), nullable=False),
    pa.field("severity", pa.string(), nullable=False),
    pa.field("status", pa.string(), nullable=False),
    pa.field("detail", pa.string(), nullable=True),
    pa.field("rows_checked", pa.int64(), nullable=True),
    pa.field("rows_failed", pa.int64(), nullable=True),
])


def record_pipeline_run(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    job: str,
    source_id: str,
    layer: str,
    dataset: str,
    started_at: str,
    ended_at: str,
    duration_s: float,
    status: str,
    records_in: int,
    records_out: int,
    records_rejected: int,
    schema_drift_count: int = 0,
    error_message: str | None = None,
    alias: str = "lake",
) -> None:
    run_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tbl = pa.table(
        {
            "run_id": [run_id],
            "run_date": [run_date],
            "job": [job],
            "source_id": [source_id],
            "layer": [layer],
            "dataset": [dataset],
            "started_at": [started_at],
            "ended_at": [ended_at],
            "duration_s": [round(duration_s, 3)],
            "status": [status],
            "records_in": [int(records_in)],
            "records_out": [int(records_out)],
            "records_rejected": [int(records_rejected)],
            "schema_drift_count": [int(schema_drift_count)],
            "error_message": [error_message],
        },
        schema=PIPELINE_RUNS_SCHEMA,
    )
    append_arrow_to_iceberg(con, "ops", "pipeline_runs", tbl, alias=alias)


def record_stage_failure(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    job: str,
    source_id: str,
    layer: str,
    dataset: str,
    started_at: str,
    error_message: str,
    alias: str = "lake",
) -> None:
    """`failed` row in ops.pipeline_runs for a stage that raised (REQ-17)."""
    now = datetime.now(timezone.utc)
    started = datetime.strptime(started_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    record_pipeline_run(
        con,
        run_id=run_id,
        job=job,
        source_id=source_id,
        layer=layer,
        dataset=dataset,
        started_at=started_at,
        ended_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        duration_s=max((now - started).total_seconds(), 0.0),
        status="failed",
        records_in=0,
        records_out=0,
        records_rejected=0,
        error_message=error_message[:1000],
        alias=alias,
    )


_DQ_COLUMNS_CHECKED = weakref.WeakKeyDictionary()  # connection -> catalog aliases already checked


def ensure_dq_results_columns(con: duckdb.DuckDBPyConnection, alias: str = "lake") -> None:
    """Add `rows_checked` / `rows_failed` to an ops.dq_results created before they existed; once per connection."""
    checked = _DQ_COLUMNS_CHECKED.setdefault(con, set())
    if alias in checked:
        return
    checked.add(alias)
    if not table_exists(con, "ops", "dq_results", alias=alias):
        return
    have = {d[0] for d in con.execute(f"SELECT * FROM {alias}.ops.dq_results LIMIT 0").description}
    for col in ("rows_checked", "rows_failed"):
        if col not in have:
            con.execute(f"ALTER TABLE {alias}.ops.dq_results ADD COLUMN {col} BIGINT")


def record_dq_event(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    dataset: str,
    check_id: str,
    severity: str,
    status: str,
    detail: str | None = None,
    rows_checked: int | None = None,
    rows_failed: int | None = None,
    alias: str = "lake",
) -> None:
    now = datetime.now(timezone.utc)
    tbl = pa.table(
        {
            "run_id": [run_id],
            "run_date": [now.strftime("%Y-%m-%d")],
            "recorded_at": [now.strftime("%Y-%m-%dT%H:%M:%SZ")],
            "dataset": [dataset],
            "check_id": [check_id],
            "severity": [severity],
            "status": [status],
            "detail": [detail[:500] if detail else detail],
            "rows_checked": [rows_checked],
            "rows_failed": [rows_failed],
        },
        schema=DQ_RESULTS_SCHEMA,
    )
    ensure_dq_results_columns(con, alias=alias)
    append_arrow_to_iceberg(con, "ops", "dq_results", tbl, alias=alias)


# --- dbt artifacts (target/run_results.json + target/manifest.json) -> telemetry rows ---

_STATUS_RANK = {"pass": 0, "warn": 1, "fail": 2}
_DBT_TEST_STATUS = {"pass": "pass", "warn": "warn", "fail": "fail", "error": "fail"}


def _iso(ts: str | None) -> str:
    if not ts:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return ts[:19] + "Z"


def _dataset(node: dict[str, Any]) -> str:
    return f"{node['schema']}.{node.get('alias') or node['name']}"


def dq_id(test_node: dict[str, Any]) -> str | None:
    """`meta.dq_id` of a dbt test."""
    meta = (test_node.get("config") or {}).get("meta") or test_node.get("meta") or {}
    return meta.get("dq_id")


def dbt_model_results(run_results: dict[str, Any], manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """One entry per table model of a dbt run: dataset, relation, status (`success`/`error`/`skipped`), timing."""
    nodes = manifest["nodes"]
    out = []
    for res in run_results["results"]:
        node = nodes.get(res["unique_id"])
        if node is None or node["resource_type"] != "model":
            continue
        if node["config"].get("materialized") in ("view", "ephemeral"):
            continue
        timing = res.get("timing") or []
        out.append({
            "dataset": _dataset(node),
            "layer": node["schema"],
            "database": node.get("database"),
            "relation": node.get("relation_name"),
            "status": res["status"],
            "message": res.get("message"),
            "started_at": _iso(timing[0].get("started_at") if timing else None),
            "ended_at": _iso(timing[-1].get("completed_at") if timing else None),
            "duration_s": float(res.get("execution_time") or 0.0),
        })
    return out


def dbt_test_checks(
    run_results: dict[str, Any],
    manifest: dict[str, Any],
    rule_datasets: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """One check per (check_id, dataset) of a `dbt test` run; tests sharing a DQ id are aggregated.

    check_id is the test's `meta.dq_id`, else the dbt test name. dataset is the tested model; for a test reading
    several models, the one named by the rule's dataset in contracts/dq-rules.yaml (rule_datasets), else the first.
    """
    nodes = manifest["nodes"]
    rule_datasets = rule_datasets or {}
    checks: dict[tuple[str, str], dict[str, Any]] = {}
    for res in run_results["results"]:
        node = nodes.get(res["unique_id"])
        status = _DBT_TEST_STATUS.get(res["status"])
        if node is None or node["resource_type"] != "test" or status is None:
            continue
        models = [nodes[u] for u in node.get("depends_on", {}).get("nodes", []) if u in nodes and u.startswith("model.")]
        attached = nodes.get(node.get("attached_node") or "")
        severity = str(node["config"].get("severity") or "error").lower()
        failures = res.get("failures")
        check_id = dq_id(node) or node["name"]
        wanted = rule_datasets.get(check_id, "").rsplit(".", 1)[-1]
        model = attached or next((m for m in models if m["name"] == wanted), models[0] if models else None)
        dataset = _dataset(model) if model else "unknown"
        chk = checks.setdefault((check_id, dataset), {
            "check_id": check_id,
            "dataset": dataset,
            "relation": model.get("relation_name") if model else None,
            "severity": "warn",
            "status": "pass",
            "rows_failed": None,
            "tests": [],
        })
        if severity == "error":
            chk["severity"] = "error"
        if _STATUS_RANK[status] > _STATUS_RANK[chk["status"]]:
            chk["status"] = status
        if failures is not None:
            chk["rows_failed"] = (chk["rows_failed"] or 0) + int(failures)
        chk["tests"].append(node["name"] if status == "pass" else f"{node['name']} ({res['status']}: {res.get('message')})")
    for chk in checks.values():
        chk["detail"] = "; ".join(chk.pop("tests"))
    return list(checks.values())
