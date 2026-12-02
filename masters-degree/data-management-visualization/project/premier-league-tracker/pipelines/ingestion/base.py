"""Shared CSV/JSON parsing, idempotent Iceberg Bronze writing, and telemetry helpers."""
from __future__ import annotations

import csv
import json
import math
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import duckdb
import pyarrow as pa

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import append_arrow_to_iceberg, table_exists
from pipelines.common.logging import RunLogger, utc_now_iso
from pipelines.common.telemetry import record_dq_event, record_pipeline_run
from pipelines.ingestion.validator import SchemaValidator, write_quarantine

_NULL_TOKENS = {"", "nan", "none", "null", "na", "n/a"}


def utc_today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_str(val: Any) -> str | None:
    if val is None:
        return None
    s = str(val).strip()
    if s.lower() in _NULL_TOKENS:
        return None
    return s


def parse_int(val: Any) -> int | str | None:
    if val is None or isinstance(val, bool):
        return val
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        if math.isnan(val) or math.isinf(val):
            return None
        return int(val) if val.is_integer() else str(val)
    s = str(val).strip()
    if s.lower() in _NULL_TOKENS:
        return None
    try:
        return int(s)
    except ValueError:
        try:
            f = float(s)
            if math.isnan(f) or math.isinf(f):
                return None
            return int(f) if f.is_integer() else s
        except ValueError:
            return s


def parse_float(val: Any) -> float | str | None:
    if val is None or isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    s = str(val).strip()
    if s.lower() in _NULL_TOKENS:
        return None
    try:
        f = float(s)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except ValueError:
        return s


def parse_bool(val: Any) -> bool | str | None:
    if val is None or isinstance(val, bool):
        return val
    s = str(val).strip()
    if s.lower() in _NULL_TOKENS:
        return None
    low = s.lower()
    if low in ("true", "1", "yes"):
        return True
    if low in ("false", "0", "no"):
        return False
    return s


def read_csv_rows(path: Path) -> tuple[list[str], list[tuple[int, dict[str, str]]]]:
    """Read CSV with utf-8-sig -> latin-1 fallback, skipping trailing blank lines."""
    raw_bytes = path.read_bytes()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(text.splitlines())
    headers = [h.strip() for h in (reader.fieldnames or []) if h is not None and h.strip() != ""]
    rows: list[tuple[int, dict[str, str]]] = []
    for row_num, raw_row in enumerate(reader, start=1):
        cleaned = {
            k.strip(): (v.strip() if isinstance(v, str) else "")
            for k, v in raw_row.items()
            if k is not None and k.strip() != ""
        }
        if not any(cleaned.values()):
            continue
        rows.append((row_num, cleaned))
    return headers, rows


def existing_column_values(
    con: duckdb.DuckDBPyConnection,
    namespace: str,
    table: str,
    column: str,
    alias: str = "lake",
) -> set[Any]:
    if not table_exists(con, namespace, table, alias=alias):
        return set()
    rows = con.execute(f'SELECT DISTINCT "{column}" FROM {alias}.{namespace}."{table}"').fetchall()
    return {r[0] for r in rows if r[0] is not None}


def compact_json(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), default=str)


@dataclass
class IngestSummary:
    source_id: str
    dataset: str
    status: str
    records_in: int = 0
    records_out: int = 0
    records_rejected: int = 0
    drift_fields: list[str] = field(default_factory=list)
    quarantine_uri: str | None = None
    log_uri: str | None = None
    duration_s: float = 0.0
    error_message: str | None = None


def execute_bronze_dataset(
    *,
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    run_id: str,
    job: str,
    source_id: str,
    table_name: str,
    schema_filename: str,
    records: list[dict[str, Any]],
    build_arrow: Callable[[list[dict[str, Any]]], pa.Table],
    skipped_reason: str | None = None,
    principal: str = "svc_ingest",
    chunk_size: int = 50_000,
) -> IngestSummary:
    """Validate records against Draft 2020-12 schema, quarantine bad rows, append valid rows to Bronze, emit telemetry."""
    dataset = f"bronze.{table_name}"
    log = RunLogger(run_id=run_id, job=job)
    started_at = utc_now_iso()
    t0 = time.monotonic()

    if skipped_reason is not None and not records:
        duration_s = time.monotonic() - t0
        ended_at = utc_now_iso()
        log.info("Skipped Bronze load (already present)", source_id=source_id, dataset=dataset, reason=skipped_reason)
        record_pipeline_run(
            con,
            run_id=run_id,
            job=job,
            source_id=source_id,
            layer="bronze",
            dataset=dataset,
            started_at=started_at,
            ended_at=ended_at,
            duration_s=duration_s,
            status="skipped_already_loaded",
            records_in=0,
            records_out=0,
            records_rejected=0,
        )
        log_uri = log.flush_to_s3(principal=principal, cfg=cfg)
        return IngestSummary(
            source_id=source_id,
            dataset=dataset,
            status="skipped_already_loaded",
            duration_s=round(duration_s, 3),
            log_uri=log_uri,
        )

    schema_path = cfg.contracts_dir / "schemas" / schema_filename
    validator = SchemaValidator(schema_path)
    log.info("Starting Bronze validation", source_id=source_id, dataset=dataset, records_in=len(records), schema=schema_filename)

    val_res = validator.validate_batch(records)
    records_in = len(records)
    records_valid = len(val_res.valid_records)
    records_rejected = len(val_res.rejected_records)
    drift_sorted = sorted(val_res.drift_fields)

    quarantine_uri: str | None = None
    if records_rejected > 0:
        quarantine_uri = write_quarantine(
            source_id=source_id,
            dataset=table_name,
            run_id=run_id,
            rejected_records=val_res.rejected_records,
            cfg=cfg,
            principal=principal,
        )
        log.warn(
            "Quarantined invalid records",
            source_id=source_id,
            dataset=dataset,
            records_rejected=records_rejected,
            quarantine_uri=quarantine_uri,
            sample_error=val_res.rejected_records[0]["error_reason"],
        )

    if drift_sorted:
        log.info(
            "Detected additional schema fields beyond contracted properties",
            source_id=source_id,
            dataset=dataset,
            drift_count=len(drift_sorted),
            sample_fields=drift_sorted[:10],
        )
        record_dq_event(
            con,
            run_id=run_id,
            dataset=dataset,
            check_id="BRONZE_SCHEMA_DRIFT",
            severity="warn",
            status="warn",
            detail=f"{len(drift_sorted)} extra fields: {', '.join(drift_sorted[:15])}",
        )

    records_out = 0
    if records_valid > 0:
        for start in range(0, records_valid, chunk_size):
            chunk = val_res.valid_records[start : start + chunk_size]
            arrow_tbl = build_arrow(chunk)
            records_out += append_arrow_to_iceberg(con, "bronze", table_name, arrow_tbl)

    if records_in == 0:
        status = "success_empty"
        dq_status = "pass"
        dq_severity = "warn"
    elif records_valid == 0 and records_rejected > 0:
        status = "failed"
        dq_status = "fail"
        dq_severity = "error"
    elif records_rejected > 0:
        status = "partial_success"
        dq_status = "warn"
        dq_severity = "warn"
    else:
        status = "success"
        dq_status = "pass"
        dq_severity = "error"

    record_dq_event(
        con,
        run_id=run_id,
        dataset=dataset,
        check_id="BRONZE_SCHEMA_VALIDATION",
        severity=dq_severity,
        status=dq_status,
        detail=f"in={records_in}, valid={records_valid}, rejected={records_rejected}"
        + (f", quarantine={quarantine_uri}" if quarantine_uri else ""),
    )

    duration_s = time.monotonic() - t0
    ended_at = utc_now_iso()
    err_msg = None if status != "failed" else f"All {records_rejected} records failed schema validation"
    record_pipeline_run(
        con,
        run_id=run_id,
        job=job,
        source_id=source_id,
        layer="bronze",
        dataset=dataset,
        started_at=started_at,
        ended_at=ended_at,
        duration_s=duration_s,
        status=status,
        records_in=records_in,
        records_out=records_out,
        records_rejected=records_rejected,
        schema_drift_count=len(drift_sorted),
        error_message=err_msg,
    )
    log.info(
        "Completed Bronze load",
        source_id=source_id,
        dataset=dataset,
        status=status,
        records_in=records_in,
        records_out=records_out,
        records_rejected=records_rejected,
        duration_s=round(duration_s, 3),
    )
    log_uri = log.flush_to_s3(principal=principal, cfg=cfg)
    return IngestSummary(
        source_id=source_id,
        dataset=dataset,
        status=status,
        records_in=records_in,
        records_out=records_out,
        records_rejected=records_rejected,
        drift_fields=drift_sorted,
        quarantine_uri=quarantine_uri,
        log_uri=log_uri,
        duration_s=round(duration_s, 3),
        error_message=err_msg,
    )
