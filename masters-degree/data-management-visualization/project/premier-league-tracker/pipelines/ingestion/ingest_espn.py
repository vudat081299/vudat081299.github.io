"""DS-06 Bronze ingestor: ESPN eng.1 public API -> bronze.espn_teams_raw & bronze.espn_scoreboard_raw."""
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
    utc_today,
)

SOURCE_ID = "DS-06"
TEAMS_TABLE = "espn_teams_raw"
SCOREBOARD_TABLE = "espn_scoreboard_raw"
TEAMS_SCHEMA_FILE = "espn_team.schema.json"
SCOREBOARD_SCHEMA_FILE = "espn_scoreboard_event.schema.json"
SCHEMA_VERSION = "0.1.0"
PROVENANCE_KEYS = {"_source_id", "_ingested_at", "_run_id", "_schema_version"}

TEAMS_ARROW_SCHEMA = pa.schema([
    pa.field("ingest_date", pa.string(), nullable=False),
    pa.field("id", pa.string(), nullable=False),
    pa.field("uid", pa.string(), nullable=True),
    pa.field("abbreviation", pa.string(), nullable=False),
    pa.field("display_name", pa.string(), nullable=False),
    pa.field("short_display_name", pa.string(), nullable=True),
    pa.field("name", pa.string(), nullable=False),
    pa.field("nickname", pa.string(), nullable=True),
    pa.field("location", pa.string(), nullable=True),
    pa.field("slug", pa.string(), nullable=False),
    pa.field("color", pa.string(), nullable=True),
    pa.field("alternate_color", pa.string(), nullable=True),
    pa.field("is_active", pa.bool_(), nullable=True),
    pa.field("raw_json", pa.string(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
])

SCOREBOARD_ARROW_SCHEMA = pa.schema([
    pa.field("ingest_date", pa.string(), nullable=False),
    pa.field("id", pa.string(), nullable=False),
    pa.field("uid", pa.string(), nullable=True),
    pa.field("event_date", pa.string(), nullable=False),
    pa.field("name", pa.string(), nullable=False),
    pa.field("short_name", pa.string(), nullable=False),
    pa.field("season_year", pa.int64(), nullable=True),
    pa.field("status_name", pa.string(), nullable=True),
    pa.field("raw_json", pa.string(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
])


def _extract_espn_teams(payload: dict[str, Any]) -> list[dict[str, Any]]:
    teams: list[dict[str, Any]] = []
    for sport in payload.get("sports", []):
        for league in sport.get("leagues", []):
            for entry in league.get("teams", []):
                team = entry.get("team") if isinstance(entry, dict) else None
                if isinstance(team, dict):
                    teams.append(team)
    return teams


def _attach_provenance(item: dict[str, Any], *, ingested_at: str, run_id: str) -> dict[str, Any]:
    rec = dict(item)
    rec["_source_id"] = SOURCE_ID
    rec["_ingested_at"] = ingested_at
    rec["_run_id"] = run_id
    rec["_schema_version"] = SCHEMA_VERSION
    return rec


def build_teams_arrow(records: list[dict[str, Any]], *, ingest_date: str) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in TEAMS_ARROW_SCHEMA}
    for rec in records:
        raw_payload = {k: v for k, v in rec.items() if k not in PROVENANCE_KEYS}
        cols["ingest_date"].append(ingest_date)
        cols["id"].append(rec.get("id"))
        cols["uid"].append(rec.get("uid"))
        cols["abbreviation"].append(rec.get("abbreviation"))
        cols["display_name"].append(rec.get("displayName"))
        cols["short_display_name"].append(rec.get("shortDisplayName"))
        cols["name"].append(rec.get("name"))
        cols["nickname"].append(rec.get("nickname"))
        cols["location"].append(rec.get("location"))
        cols["slug"].append(rec.get("slug"))
        cols["color"].append(rec.get("color"))
        cols["alternate_color"].append(rec.get("alternateColor"))
        cols["is_active"].append(rec.get("isActive"))
        cols["raw_json"].append(compact_json(raw_payload))
        for k in PROVENANCE_KEYS:
            cols[k].append(rec.get(k))
    return pa.table(cols, schema=TEAMS_ARROW_SCHEMA)


def build_scoreboard_arrow(records: list[dict[str, Any]], *, ingest_date: str) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in SCOREBOARD_ARROW_SCHEMA}
    for rec in records:
        raw_payload = {k: v for k, v in rec.items() if k not in PROVENANCE_KEYS}
        season = rec.get("season") or {}
        status = rec.get("status") or {}
        status_type = status.get("type") if isinstance(status, dict) else {}
        cols["ingest_date"].append(ingest_date)
        cols["id"].append(rec.get("id"))
        cols["uid"].append(rec.get("uid"))
        cols["event_date"].append(rec.get("date"))
        cols["name"].append(rec.get("name"))
        cols["short_name"].append(rec.get("shortName"))
        cols["season_year"].append(season.get("year") if isinstance(season, dict) else None)
        cols["status_name"].append(status_type.get("name") if isinstance(status_type, dict) else None)
        cols["raw_json"].append(compact_json(raw_payload))
        for k in PROVENANCE_KEYS:
            cols[k].append(rec.get(k))
    return pa.table(cols, schema=SCOREBOARD_ARROW_SCHEMA)


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    source_dir: Path | None = None,
    ingest_date: str | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    folder = source_dir or (cfg.data_dir / "DS-06")
    teams_path = folder / "teams.json"
    sb_path = folder / "scoreboard.json"
    if not teams_path.exists() or not sb_path.exists():
        raise FileNotFoundError(f"DS-06 JSON files missing in {folder}; run `make fetch-data` first")

    snap_date = ingest_date or utc_today()
    ingested_at = utc_now_iso()
    summaries: list[IngestSummary] = []

    existing_teams = set() if force_append else existing_column_values(con, "bronze", TEAMS_TABLE, "ingest_date")
    if snap_date in existing_teams:
        team_records: list[dict[str, Any]] = []
        team_skip = f"ingest_date={snap_date} already loaded"
    else:
        payload = json.loads(teams_path.read_text(encoding="utf-8"))
        team_records = [_attach_provenance(t, ingested_at=ingested_at, run_id=run_id) for t in _extract_espn_teams(payload)]
        team_skip = None

    summaries.append(
        execute_bronze_dataset(
            con=con,
            cfg=cfg,
            run_id=run_id,
            job="ingest_espn_teams",
            source_id=SOURCE_ID,
            table_name=TEAMS_TABLE,
            schema_filename=TEAMS_SCHEMA_FILE,
            records=team_records,
            build_arrow=lambda batch: build_teams_arrow(batch, ingest_date=snap_date),
            skipped_reason=team_skip,
        )
    )

    existing_sb = set() if force_append else existing_column_values(con, "bronze", SCOREBOARD_TABLE, "ingest_date")
    if snap_date in existing_sb:
        sb_records: list[dict[str, Any]] = []
        sb_skip = f"ingest_date={snap_date} already loaded"
    else:
        payload = json.loads(sb_path.read_text(encoding="utf-8"))
        sb_records = [_attach_provenance(ev, ingested_at=ingested_at, run_id=run_id) for ev in payload.get("events", [])]
        sb_skip = None

    summaries.append(
        execute_bronze_dataset(
            con=con,
            cfg=cfg,
            run_id=run_id,
            job="ingest_espn_scoreboard",
            source_id=SOURCE_ID,
            table_name=SCOREBOARD_TABLE,
            schema_filename=SCOREBOARD_SCHEMA_FILE,
            records=sb_records,
            build_arrow=lambda batch: build_scoreboard_arrow(batch, ingest_date=snap_date),
            skipped_reason=sb_skip,
        )
    )
    return summaries
