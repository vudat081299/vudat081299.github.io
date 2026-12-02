"""DS-01 Bronze ingestor: Zenodo EPL Match Dataset (2000-2026) -> bronze.zenodo_epl_matches_raw."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa

from pipelines.common.config import LakehouseConfig
from pipelines.common.logging import utc_now_iso
from pipelines.ingestion.base import (
    IngestSummary,
    execute_bronze_dataset,
    existing_column_values,
    parse_float,
    parse_int,
    parse_str,
    read_csv_rows,
)

SOURCE_ID = "DS-01"
TABLE_NAME = "zenodo_epl_matches_raw"
SCHEMA_FILE = "zenodo_epl_matches.schema.json"
SCHEMA_VERSION = "0.2.0"

INT_COLS = {"Year", "Month", "Day", "HomeGoal", "AwayGoal"}
FLOAT_COLS = {
    "Round",
    "HomeGoal-HalfTime",
    "AwayGoal-HalfTime",
    "Attendance",
    "HomeShot",
    "AwayShot",
    "HomeOnTargetShot",
    "AwayOnTargetShot",
    "HomeFoul",
    "AwayFoul",
    "HomeCorner",
    "AwayCorner",
    "HomeYellow",
    "AwayYellow",
    "HomeRed",
    "AwayRed",
    "XGHome",
    "XGAway",
}
STR_COLS = {
    "Season",
    "WeekDay",
    "Time",
    "HomeTeam",
    "AwayTeam",
    "Result",
    "Result-HalfTime",
    "Referee",
    "HomeRegion",
    "AwayRegion",
    "IsDerby",
    "HomeStadium",
    "HomeManager",
    "AwayManager",
    "HomeForm",
    "AwayForm",
    "H2HForm",
    "VAR",
}
PROVENANCE_FIELDS = [
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
    pa.field("_source_row_num", pa.int64(), nullable=False),
]


def parse_zenodo_row(
    raw: dict[str, str],
    row_num: int,
    *,
    ingested_at: str,
    run_id: str,
) -> dict[str, Any]:
    rec: dict[str, Any] = {}
    for k, v in raw.items():
        if k in INT_COLS:
            rec[k] = parse_int(v)
        elif k in FLOAT_COLS:
            rec[k] = parse_float(v)
        elif k in STR_COLS:
            rec[k] = parse_str(v)
        else:
            rec[k] = parse_str(v)
    rec["_source_id"] = SOURCE_ID
    rec["_ingested_at"] = ingested_at
    rec["_run_id"] = run_id
    rec["_schema_version"] = SCHEMA_VERSION
    rec["_source_row_num"] = row_num
    return rec


def build_zenodo_arrow(headers: list[str], records: list[dict[str, Any]]) -> pa.Table:
    fields: list[pa.Field] = []
    for col in headers:
        if col in INT_COLS:
            fields.append(pa.field(col, pa.int64(), nullable=True))
        elif col in FLOAT_COLS:
            fields.append(pa.field(col, pa.float64(), nullable=True))
        else:
            fields.append(pa.field(col, pa.string(), nullable=True))
    fields.extend(PROVENANCE_FIELDS)
    schema = pa.schema(fields)
    cols = {f.name: [r.get(f.name) for r in records] for f in fields}
    return pa.table(cols, schema=schema)


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    csv_path: Path | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    path = csv_path or (cfg.data_dir / "DS-01" / "EPL_Match_Data_2000_2026.csv")
    if not path.exists():
        raise FileNotFoundError(f"DS-01 source CSV not found at {path}; run `make fetch-data` first")

    headers, rows = read_csv_rows(path)
    existing_rows = set() if force_append else existing_column_values(con, "bronze", TABLE_NAME, "_source_row_num")
    ingested_at = utc_now_iso()

    records: list[dict[str, Any]] = []
    for row_num, raw in rows:
        if row_num in existing_rows:
            continue
        records.append(parse_zenodo_row(raw, row_num, ingested_at=ingested_at, run_id=run_id))

    skipped = f"all {len(existing_rows)} rows already loaded" if (not records and existing_rows) else None
    summary = execute_bronze_dataset(
        con=con,
        cfg=cfg,
        run_id=run_id,
        job="ingest_zenodo",
        source_id=SOURCE_ID,
        table_name=TABLE_NAME,
        schema_filename=SCHEMA_FILE,
        records=records,
        build_arrow=lambda batch: build_zenodo_arrow(headers, batch),
        skipped_reason=skipped,
    )
    return [summary]
