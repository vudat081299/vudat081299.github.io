"""DS-05 Bronze ingestor: StatsBomb Open Data EPL matches -> bronze.statsbomb_matches_raw."""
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
)

SOURCE_ID = "DS-05"
TABLE_NAME = "statsbomb_matches_raw"
SCHEMA_FILE = "statsbomb_match.schema.json"
SCHEMA_VERSION = "0.1.0"
PROVENANCE_KEYS = {"_source_id", "_ingested_at", "_run_id", "_schema_version"}

ARROW_SCHEMA = pa.schema([
    pa.field("match_id", pa.int64(), nullable=False),
    pa.field("match_date", pa.string(), nullable=False),
    pa.field("kick_off", pa.string(), nullable=True),
    pa.field("competition_id", pa.int64(), nullable=False),
    pa.field("competition_name", pa.string(), nullable=False),
    pa.field("season_id", pa.int64(), nullable=False),
    pa.field("season_name", pa.string(), nullable=False),
    pa.field("home_team_id", pa.int64(), nullable=False),
    pa.field("home_team_name", pa.string(), nullable=False),
    pa.field("away_team_id", pa.int64(), nullable=False),
    pa.field("away_team_name", pa.string(), nullable=False),
    pa.field("home_score", pa.int64(), nullable=False),
    pa.field("away_score", pa.int64(), nullable=False),
    pa.field("match_week", pa.int64(), nullable=False),
    pa.field("match_status", pa.string(), nullable=True),
    pa.field("stadium_name", pa.string(), nullable=True),
    pa.field("referee_name", pa.string(), nullable=True),
    pa.field("raw_json", pa.string(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
])


def build_statsbomb_arrow(records: list[dict[str, Any]]) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in ARROW_SCHEMA}
    for rec in records:
        raw_payload = {k: v for k, v in rec.items() if k not in PROVENANCE_KEYS}
        comp = rec.get("competition") or {}
        season = rec.get("season") or {}
        home = rec.get("home_team") or {}
        away = rec.get("away_team") or {}
        stadium = rec.get("stadium") or {}
        referee = rec.get("referee") or {}

        cols["match_id"].append(rec.get("match_id"))
        cols["match_date"].append(rec.get("match_date"))
        cols["kick_off"].append(rec.get("kick_off"))
        cols["competition_id"].append(comp.get("competition_id"))
        cols["competition_name"].append(comp.get("competition_name"))
        cols["season_id"].append(season.get("season_id"))
        cols["season_name"].append(season.get("season_name"))
        cols["home_team_id"].append(home.get("home_team_id"))
        cols["home_team_name"].append(home.get("home_team_name"))
        cols["away_team_id"].append(away.get("away_team_id"))
        cols["away_team_name"].append(away.get("away_team_name"))
        cols["home_score"].append(rec.get("home_score"))
        cols["away_score"].append(rec.get("away_score"))
        cols["match_week"].append(rec.get("match_week"))
        cols["match_status"].append(rec.get("match_status"))
        cols["stadium_name"].append(stadium.get("name") if isinstance(stadium, dict) else None)
        cols["referee_name"].append(referee.get("name") if isinstance(referee, dict) else None)
        cols["raw_json"].append(compact_json(raw_payload))
        for k in PROVENANCE_KEYS:
            cols[k].append(rec.get(k))
    return pa.table(cols, schema=ARROW_SCHEMA)


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    source_dir: Path | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    folder = source_dir or (cfg.data_dir / "DS-05")
    files = sorted(folder.glob("matches_*.json"))
    if not files:
        raise FileNotFoundError(f"No DS-05 matches_*.json files found in {folder}; run `make fetch-data` first")

    existing_ids = set() if force_append else existing_column_values(con, "bronze", TABLE_NAME, "match_id")
    ingested_at = utc_now_iso()

    records: list[dict[str, Any]] = []
    for path in files:
        matches = json.loads(path.read_text(encoding="utf-8"))
        for m in matches:
            if m.get("match_id") in existing_ids:
                continue
            rec = dict(m)
            rec["_source_id"] = SOURCE_ID
            rec["_ingested_at"] = ingested_at
            rec["_run_id"] = run_id
            rec["_schema_version"] = SCHEMA_VERSION
            records.append(rec)

    skipped = f"all {len(existing_ids)} matches already loaded" if (not records and existing_ids) else None
    summary = execute_bronze_dataset(
        con=con,
        cfg=cfg,
        run_id=run_id,
        job="ingest_statsbomb",
        source_id=SOURCE_ID,
        table_name=TABLE_NAME,
        schema_filename=SCHEMA_FILE,
        records=records,
        build_arrow=build_statsbomb_arrow,
        skipped_reason=skipped,
    )
    return [summary]
