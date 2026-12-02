"""DS-04 Bronze ingestor: Official FPL public API -> bronze.fpl_bootstrap_raw & bronze.fpl_fixtures_raw."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa

from pipelines.common.config import LakehouseConfig
from pipelines.common.logging import utc_now_iso
from pipelines.ingestion.base import (
    IngestSummary,
    compact_json,
    execute_bronze_dataset,
    existing_column_values,
    parse_float,
    utc_today,
)

SOURCE_ID = "DS-04"
BOOTSTRAP_TABLE = "fpl_bootstrap_raw"
FIXTURES_TABLE = "fpl_fixtures_raw"
BOOTSTRAP_SCHEMA_FILE = "fpl_bootstrap_player.schema.json"
FIXTURES_SCHEMA_FILE = "fpl_fixture.schema.json"
SCHEMA_VERSION = "0.1.0"
PROVENANCE_KEYS = {"_source_id", "_ingested_at", "_run_id", "_schema_version"}

BOOTSTRAP_ARROW_SCHEMA = pa.schema([
    pa.field("ingest_date", pa.string(), nullable=False),
    pa.field("id", pa.int64(), nullable=False),
    pa.field("code", pa.int64(), nullable=False),
    pa.field("web_name", pa.string(), nullable=False),
    pa.field("first_name", pa.string(), nullable=True),
    pa.field("second_name", pa.string(), nullable=True),
    pa.field("team", pa.int64(), nullable=False),
    pa.field("team_code", pa.int64(), nullable=False),
    pa.field("element_type", pa.int64(), nullable=False),
    pa.field("minutes", pa.int64(), nullable=False),
    pa.field("goals_scored", pa.int64(), nullable=False),
    pa.field("assists", pa.int64(), nullable=False),
    pa.field("now_cost", pa.int64(), nullable=False),
    pa.field("total_points", pa.int64(), nullable=True),
    pa.field("bps", pa.int64(), nullable=True),
    pa.field("expected_goals", pa.float64(), nullable=True),
    pa.field("expected_assists", pa.float64(), nullable=True),
    pa.field("status", pa.string(), nullable=True),
    pa.field("raw_json", pa.string(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
])

FIXTURES_ARROW_SCHEMA = pa.schema([
    pa.field("ingest_date", pa.string(), nullable=False),
    pa.field("id", pa.int64(), nullable=False),
    pa.field("code", pa.int64(), nullable=False),
    pa.field("event", pa.int64(), nullable=True),
    pa.field("kickoff_time", pa.string(), nullable=True),
    pa.field("team_h", pa.int64(), nullable=False),
    pa.field("team_a", pa.int64(), nullable=False),
    pa.field("team_h_score", pa.int64(), nullable=True),
    pa.field("team_a_score", pa.int64(), nullable=True),
    pa.field("team_h_difficulty", pa.int64(), nullable=True),
    pa.field("team_a_difficulty", pa.int64(), nullable=True),
    pa.field("finished", pa.bool_(), nullable=False),
    pa.field("finished_provisional", pa.bool_(), nullable=True),
    pa.field("started", pa.bool_(), nullable=True),
    pa.field("minutes", pa.int64(), nullable=False),
    pa.field("pulse_id", pa.int64(), nullable=True),
    pa.field("raw_json", pa.string(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
])


def _safe_float(val: Any) -> float | None:
    parsed = parse_float(val)
    return parsed if isinstance(parsed, float) else None


def _attach_provenance(item: dict[str, Any], *, ingested_at: str, run_id: str) -> dict[str, Any]:
    rec = dict(item)
    rec["_source_id"] = SOURCE_ID
    rec["_ingested_at"] = ingested_at
    rec["_run_id"] = run_id
    rec["_schema_version"] = SCHEMA_VERSION
    return rec


def build_bootstrap_arrow(records: list[dict[str, Any]], *, ingest_date: str) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in BOOTSTRAP_ARROW_SCHEMA}
    for rec in records:
        raw_payload = {k: v for k, v in rec.items() if k not in PROVENANCE_KEYS}
        cols["ingest_date"].append(ingest_date)
        cols["id"].append(rec.get("id"))
        cols["code"].append(rec.get("code"))
        cols["web_name"].append(rec.get("web_name"))
        cols["first_name"].append(rec.get("first_name"))
        cols["second_name"].append(rec.get("second_name"))
        cols["team"].append(rec.get("team"))
        cols["team_code"].append(rec.get("team_code"))
        cols["element_type"].append(rec.get("element_type"))
        cols["minutes"].append(rec.get("minutes"))
        cols["goals_scored"].append(rec.get("goals_scored"))
        cols["assists"].append(rec.get("assists"))
        cols["now_cost"].append(rec.get("now_cost"))
        cols["total_points"].append(rec.get("total_points"))
        cols["bps"].append(rec.get("bps"))
        cols["expected_goals"].append(_safe_float(rec.get("expected_goals")))
        cols["expected_assists"].append(_safe_float(rec.get("expected_assists")))
        cols["status"].append(rec.get("status"))
        cols["raw_json"].append(compact_json(raw_payload))
        for k in PROVENANCE_KEYS:
            cols[k].append(rec.get(k))
    return pa.table(cols, schema=BOOTSTRAP_ARROW_SCHEMA)


def build_fixtures_arrow(records: list[dict[str, Any]], *, ingest_date: str) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in FIXTURES_ARROW_SCHEMA}
    for rec in records:
        raw_payload = {k: v for k, v in rec.items() if k not in PROVENANCE_KEYS}
        cols["ingest_date"].append(ingest_date)
        cols["id"].append(rec.get("id"))
        cols["code"].append(rec.get("code"))
        cols["event"].append(rec.get("event"))
        cols["kickoff_time"].append(rec.get("kickoff_time"))
        cols["team_h"].append(rec.get("team_h"))
        cols["team_a"].append(rec.get("team_a"))
        cols["team_h_score"].append(rec.get("team_h_score"))
        cols["team_a_score"].append(rec.get("team_a_score"))
        cols["team_h_difficulty"].append(rec.get("team_h_difficulty"))
        cols["team_a_difficulty"].append(rec.get("team_a_difficulty"))
        cols["finished"].append(rec.get("finished"))
        cols["finished_provisional"].append(rec.get("finished_provisional"))
        cols["started"].append(rec.get("started"))
        cols["minutes"].append(rec.get("minutes"))
        cols["pulse_id"].append(rec.get("pulse_id"))
        cols["raw_json"].append(compact_json(raw_payload))
        for k in PROVENANCE_KEYS:
            cols[k].append(rec.get(k))
    return pa.table(cols, schema=FIXTURES_ARROW_SCHEMA)


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    source_dir: Path | None = None,
    ingest_date: str | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    folder = source_dir or (cfg.data_dir / "DS-04")
    boot_path = folder / "bootstrap_static.json"
    fix_path = folder / "fixtures.json"
    if not boot_path.exists() or not fix_path.exists():
        raise FileNotFoundError(f"DS-04 JSON files missing in {folder}; run `make fetch-data` first")

    snap_date = ingest_date or utc_today()
    ingested_at = utc_now_iso()
    summaries: list[IngestSummary] = []

    existing_boot = set() if force_append else existing_column_values(con, "bronze", BOOTSTRAP_TABLE, "ingest_date")
    if snap_date in existing_boot:
        boot_records: list[dict[str, Any]] = []
        boot_skip = f"ingest_date={snap_date} already loaded"
    else:
        payload = json.loads(boot_path.read_text(encoding="utf-8"))
        boot_records = [_attach_provenance(el, ingested_at=ingested_at, run_id=run_id) for el in payload.get("elements", [])]
        boot_skip = None

    summaries.append(
        execute_bronze_dataset(
            con=con,
            cfg=cfg,
            run_id=run_id,
            job="ingest_fpl_bootstrap",
            source_id=SOURCE_ID,
            table_name=BOOTSTRAP_TABLE,
            schema_filename=BOOTSTRAP_SCHEMA_FILE,
            records=boot_records,
            build_arrow=lambda batch: build_bootstrap_arrow(batch, ingest_date=snap_date),
            skipped_reason=boot_skip,
        )
    )

    existing_fix = set() if force_append else existing_column_values(con, "bronze", FIXTURES_TABLE, "ingest_date")
    if snap_date in existing_fix:
        fix_records: list[dict[str, Any]] = []
        fix_skip = f"ingest_date={snap_date} already loaded"
    else:
        fixtures = json.loads(fix_path.read_text(encoding="utf-8"))
        fix_records = [_attach_provenance(fx, ingested_at=ingested_at, run_id=run_id) for fx in fixtures]
        fix_skip = None

    summaries.append(
        execute_bronze_dataset(
            con=con,
            cfg=cfg,
            run_id=run_id,
            job="ingest_fpl_fixtures",
            source_id=SOURCE_ID,
            table_name=FIXTURES_TABLE,
            schema_filename=FIXTURES_SCHEMA_FILE,
            records=fix_records,
            build_arrow=lambda batch: build_fixtures_arrow(batch, ingest_date=snap_date),
            skipped_reason=fix_skip,
        )
    )
    return summaries
