"""DS-02 Bronze ingestor: football-data.co.uk EPL results & odds -> bronze.football_data_odds_raw."""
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
    parse_float,
    parse_int,
    parse_str,
    read_csv_rows,
)

SOURCE_ID = "DS-02"
TABLE_NAME = "football_data_odds_raw"
SCHEMA_FILE = "football_data_odds.schema.json"
SCHEMA_VERSION = "0.1.0"

INT_COLS = {
    "FTHG", "FTAG", "HTHG", "HTAG",
    "HS", "AS", "HST", "AST", "HF", "AF", "HC", "AC", "HY", "AY", "HR", "AR",
}
FLOAT_COLS = {"B365H", "B365D", "B365A", "PSH", "PSD", "PSA"}
STR_COLS = {"Div", "Date", "Time", "HomeTeam", "AwayTeam", "FTR", "HTR", "Referee"}
CORE_COLS = {"season_code"} | INT_COLS | FLOAT_COLS | STR_COLS

ARROW_SCHEMA = pa.schema([
    pa.field("season_code", pa.string(), nullable=False),
    pa.field("Div", pa.string(), nullable=False),
    pa.field("Date", pa.string(), nullable=False),
    pa.field("Time", pa.string(), nullable=True),
    pa.field("HomeTeam", pa.string(), nullable=False),
    pa.field("AwayTeam", pa.string(), nullable=False),
    pa.field("FTHG", pa.int64(), nullable=False),
    pa.field("FTAG", pa.int64(), nullable=False),
    pa.field("FTR", pa.string(), nullable=False),
    pa.field("HTHG", pa.int64(), nullable=True),
    pa.field("HTAG", pa.int64(), nullable=True),
    pa.field("HTR", pa.string(), nullable=True),
    pa.field("Referee", pa.string(), nullable=True),
    pa.field("HS", pa.int64(), nullable=True),
    pa.field("AS", pa.int64(), nullable=True),
    pa.field("HST", pa.int64(), nullable=True),
    pa.field("AST", pa.int64(), nullable=True),
    pa.field("HF", pa.int64(), nullable=True),
    pa.field("AF", pa.int64(), nullable=True),
    pa.field("HC", pa.int64(), nullable=True),
    pa.field("AC", pa.int64(), nullable=True),
    pa.field("HY", pa.int64(), nullable=True),
    pa.field("AY", pa.int64(), nullable=True),
    pa.field("HR", pa.int64(), nullable=True),
    pa.field("AR", pa.int64(), nullable=True),
    pa.field("B365H", pa.float64(), nullable=True),
    pa.field("B365D", pa.float64(), nullable=True),
    pa.field("B365A", pa.float64(), nullable=True),
    pa.field("PSH", pa.float64(), nullable=True),
    pa.field("PSD", pa.float64(), nullable=True),
    pa.field("PSA", pa.float64(), nullable=True),
    pa.field("extra_json", pa.string(), nullable=True),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
    pa.field("_source_row_num", pa.int64(), nullable=False),
])

PROVENANCE_KEYS = {"_source_id", "_ingested_at", "_run_id", "_schema_version", "_source_row_num"}


def parse_football_data_row(
    raw: dict[str, str],
    row_num: int,
    *,
    season_code: str,
    ingested_at: str,
    run_id: str,
) -> dict[str, Any]:
    rec: dict[str, Any] = {"season_code": season_code}
    for col in STR_COLS:
        rec[col] = parse_str(raw.get(col))
    for col in INT_COLS:
        rec[col] = parse_int(raw.get(col))
    for col in FLOAT_COLS:
        rec[col] = parse_float(raw.get(col))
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


def build_football_data_arrow(records: list[dict[str, Any]]) -> pa.Table:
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
    folder = source_dir or (cfg.data_dir / "DS-02")
    files = sorted(folder.glob("*_E0.csv"))
    if not files:
        raise FileNotFoundError(f"No DS-02 *_E0.csv files found in {folder}; run `make fetch-data` first")

    existing_seasons = set() if force_append else existing_column_values(con, "bronze", TABLE_NAME, "season_code")
    ingested_at = utc_now_iso()

    records: list[dict[str, Any]] = []
    for path in files:
        season_code = path.stem.split("_")[0]
        if season_code in existing_seasons:
            continue
        _, rows = read_csv_rows(path)
        for row_num, raw in rows:
            records.append(
                parse_football_data_row(
                    raw, row_num, season_code=season_code, ingested_at=ingested_at, run_id=run_id
                )
            )

    skipped = f"all {len(existing_seasons)} seasons already loaded" if (not records and existing_seasons) else None
    summary = execute_bronze_dataset(
        con=con,
        cfg=cfg,
        run_id=run_id,
        job="ingest_football_data",
        source_id=SOURCE_ID,
        table_name=TABLE_NAME,
        schema_filename=SCHEMA_FILE,
        records=records,
        build_arrow=build_football_data_arrow,
        skipped_reason=skipped,
    )
    return [summary]
