"""DS-03 Bronze ingestor: Vaastav FPL historical gameweeks -> bronze.vaastav_fpl_gw_raw."""
from __future__ import annotations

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
    parse_bool,
    parse_float,
    parse_int,
    parse_str,
    read_csv_rows,
)

SOURCE_ID = "DS-03"
TABLE_NAME = "vaastav_fpl_gw_raw"
SCHEMA_FILE = "vaastav_fpl_gw.schema.json"
SCHEMA_VERSION = "0.1.0"

INT_COLS = {
    "element", "fixture", "GW", "round", "opponent_team", "minutes",
    "goals_scored", "assists", "clean_sheets", "goals_conceded",
    "yellow_cards", "red_cards", "saves", "bonus", "bps", "value",
    "total_points", "team_h_score", "team_a_score",
}
FLOAT_COLS = {
    "influence", "creativity", "threat", "ict_index",
    "expected_goals", "expected_assists", "expected_goal_involvements", "expected_goals_conceded",
}
STR_COLS = {"name", "position", "team", "kickoff_time"}
BOOL_COLS = {"was_home"}
CORE_COLS = {"season_id"} | INT_COLS | FLOAT_COLS | STR_COLS | BOOL_COLS
PROVENANCE_KEYS = {"_source_id", "_ingested_at", "_run_id", "_schema_version", "_source_row_num"}

ARROW_SCHEMA = pa.schema([
    pa.field("season_id", pa.string(), nullable=False),
    pa.field("name", pa.string(), nullable=False),
    pa.field("position", pa.string(), nullable=True),
    pa.field("team", pa.string(), nullable=True),
    pa.field("element", pa.int64(), nullable=False),
    pa.field("fixture", pa.int64(), nullable=False),
    pa.field("GW", pa.int64(), nullable=False),
    pa.field("round", pa.int64(), nullable=True),
    pa.field("kickoff_time", pa.string(), nullable=True),
    pa.field("opponent_team", pa.int64(), nullable=True),
    pa.field("was_home", pa.bool_(), nullable=False),
    pa.field("minutes", pa.int64(), nullable=False),
    pa.field("goals_scored", pa.int64(), nullable=False),
    pa.field("assists", pa.int64(), nullable=False),
    pa.field("clean_sheets", pa.int64(), nullable=True),
    pa.field("goals_conceded", pa.int64(), nullable=True),
    pa.field("yellow_cards", pa.int64(), nullable=True),
    pa.field("red_cards", pa.int64(), nullable=True),
    pa.field("saves", pa.int64(), nullable=True),
    pa.field("bonus", pa.int64(), nullable=True),
    pa.field("bps", pa.int64(), nullable=True),
    pa.field("influence", pa.float64(), nullable=True),
    pa.field("creativity", pa.float64(), nullable=True),
    pa.field("threat", pa.float64(), nullable=True),
    pa.field("ict_index", pa.float64(), nullable=True),
    pa.field("expected_goals", pa.float64(), nullable=True),
    pa.field("expected_assists", pa.float64(), nullable=True),
    pa.field("expected_goal_involvements", pa.float64(), nullable=True),
    pa.field("expected_goals_conceded", pa.float64(), nullable=True),
    pa.field("value", pa.int64(), nullable=True),
    pa.field("total_points", pa.int64(), nullable=False),
    pa.field("team_h_score", pa.int64(), nullable=True),
    pa.field("team_a_score", pa.int64(), nullable=True),
    pa.field("extra_json", pa.string(), nullable=True),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
    pa.field("_source_row_num", pa.int64(), nullable=False),
])


def parse_vaastav_row(
    raw: dict[str, str],
    row_num: int,
    *,
    season_id: str,
    ingested_at: str,
    run_id: str,
) -> dict[str, Any]:
    rec: dict[str, Any] = {"season_id": season_id}
    for col in STR_COLS:
        rec[col] = parse_str(raw.get(col))
    for col in INT_COLS:
        rec[col] = parse_int(raw.get(col))
    if rec.get("GW") is None and rec.get("round") is not None:
        rec["GW"] = rec["round"]
    for col in FLOAT_COLS:
        rec[col] = parse_float(raw.get(col))
    for col in BOOL_COLS:
        rec[col] = parse_bool(raw.get(col))
    for k, v in raw.items():
        if k not in CORE_COLS and k not in PROVENANCE_KEYS:
            parsed = parse_str(v)
            if parsed is not None:
                rec[k] = parsed
    rec["_source_id"] = SOURCE_ID
    rec["_ingested_at"] = ingested_at
    rec["_run_id"] = run_id
    rec["_schema_version"] = SCHEMA_VERSION
    rec["_source_row_num"] = row_num
    return rec


def build_vaastav_arrow(records: list[dict[str, Any]]) -> pa.Table:
    cols: dict[str, list[Any]] = {f.name: [] for f in ARROW_SCHEMA}
    known = CORE_COLS | PROVENANCE_KEYS
    for rec in records:
        extras = {k: v for k, v in rec.items() if k not in known}
        for f in ARROW_SCHEMA:
            if f.name == "extra_json":
                cols["extra_json"].append(compact_json(extras) if extras else None)
            else:
                cols[f.name].append(rec.get(f.name))
    return pa.table(cols, schema=ARROW_SCHEMA)


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    source_dir: Path | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    folder = source_dir or (cfg.data_dir / "DS-03")
    files = sorted(folder.glob("*_merged_gw.csv"))
    if not files:
        raise FileNotFoundError(f"No DS-03 *_merged_gw.csv files found in {folder}; run `make fetch-data` first")

    existing_seasons = set() if force_append else existing_column_values(con, "bronze", TABLE_NAME, "season_id")
    ingested_at = utc_now_iso()

    records: list[dict[str, Any]] = []
    for path in files:
        season_id = path.name.removesuffix("_merged_gw.csv")
        if season_id in existing_seasons:
            continue
        _, rows = read_csv_rows(path)
        for row_num, raw in rows:
            records.append(
                parse_vaastav_row(
                    raw, row_num, season_id=season_id, ingested_at=ingested_at, run_id=run_id
                )
            )

    skipped = f"all {len(existing_seasons)} seasons already loaded" if (not records and existing_seasons) else None
    summary = execute_bronze_dataset(
        con=con,
        cfg=cfg,
        run_id=run_id,
        job="ingest_vaastav",
        source_id=SOURCE_ID,
        table_name=TABLE_NAME,
        schema_filename=SCHEMA_FILE,
        records=records,
        build_arrow=build_vaastav_arrow,
        skipped_reason=skipped,
        chunk_size=100_000,
    )
    return [summary]
