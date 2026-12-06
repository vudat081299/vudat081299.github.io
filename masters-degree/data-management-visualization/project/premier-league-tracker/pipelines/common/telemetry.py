"""Ops telemetry writers for Polaris Iceberg `ops.pipeline_runs` and `ops.dq_results`."""
from __future__ import annotations

from datetime import datetime, timezone

import duckdb
import pyarrow as pa

from pipelines.common.iceberg import append_arrow_to_iceberg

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
    append_arrow_to_iceberg(con, "ops", "pipeline_runs", tbl)


def record_dq_event(
    con: duckdb.DuckDBPyConnection,
    *,
    run_id: str,
    dataset: str,
    check_id: str,
    severity: str,
    status: str,
    detail: str | None = None,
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
            "detail": [detail],
        },
        schema=DQ_RESULTS_SCHEMA,
    )
    append_arrow_to_iceberg(con, "ops", "dq_results", tbl)
