"""DS-08 Bronze ingestor: Wikipedia "Managerial changes" tables at pinned revisions -> bronze.wiki_manager_changes.

Reads the cached season pages `<season_id>.html` (fetched by `make fetch-data`, see fetch_data.py) and parses
them per contracts/sources.yaml DS-08 `parse_rules` and `team_map`. No network access.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import pyarrow as pa
import yaml
from bs4 import BeautifulSoup

from pipelines.common.config import LakehouseConfig
from pipelines.common.logging import utc_now_iso
from pipelines.common.iceberg import table_exists
from pipelines.ingestion.base import IngestSummary, execute_bronze_dataset

SOURCE_ID = "DS-08"
TABLE_NAME = "wiki_manager_changes"
SCHEMA_FILE = "wiki_manager_changes.schema.json"
SCHEMA_VERSION = "0.1.0"

ARROW_SCHEMA = pa.schema([
    pa.field("season_id", pa.string(), nullable=False),
    pa.field("team_wiki", pa.string(), nullable=False),
    pa.field("outgoing", pa.string(), nullable=False),
    pa.field("manner", pa.string(), nullable=False),
    pa.field("vacancy_date", pa.string(), nullable=False),
    pa.field("position", pa.string(), nullable=False),
    pa.field("incoming", pa.string(), nullable=False),
    pa.field("appointment_date", pa.string(), nullable=True),
    pa.field("team", pa.string(), nullable=True),
    pa.field("incoming_interim", pa.bool_(), nullable=False),
    pa.field("outgoing_interim", pa.bool_(), nullable=False),
    pa.field("_source_id", pa.string(), nullable=False),
    pa.field("_ingested_at", pa.string(), nullable=False),
    pa.field("_run_id", pa.string(), nullable=False),
    pa.field("_schema_version", pa.string(), nullable=False),
    pa.field("_source_row_num", pa.int64(), nullable=False),
    pa.field("_revision_id", pa.string(), nullable=False),
    pa.field("_page_title", pa.string(), nullable=False),
    pa.field("_fetched_at", pa.string(), nullable=False),
])


def load_contract(contracts_dir: Path) -> dict[str, Any]:
    """DS-08 entry of contracts/sources.yaml (pinned revisions, team_map)."""
    doc = yaml.safe_load((Path(contracts_dir) / "sources.yaml").read_text(encoding="utf-8"))
    for src in doc["sources"]:
        if src.get("id") == SOURCE_ID:
            return src
    raise KeyError(f"{SOURCE_ID} not found in {contracts_dir}/sources.yaml")


def pinned_revisions(contract: dict[str, Any]) -> dict[str, str]:
    return {str(k): str(v) for k, v in contract["pinning"]["pinned_revisions"].items()}


def rule_regex(rule: str) -> re.Pattern[str]:
    """The `/pattern/i` written in a DS-08 parse_rules.interim rule."""
    m = re.search(r"/(.+)/i", rule)
    if m is None:
        raise ValueError(f"DS-08 parse_rules.interim rule without /pattern/i: {rule!r}")
    return re.compile(m.group(1), re.IGNORECASE)


def page_title(season_id: str) -> str:
    """'2000–01 FA Premier League' up to 2006-07, 'YYYY–YY Premier League' after (en dash)."""
    start = int(season_id[:4])
    league = "FA Premier League" if start <= 2006 else "Premier League"
    return f"{start}–{season_id[5:7]} {league}"


def revision_id(html: str) -> str | None:
    m = re.search(r'"wgRevisionId":(\d+)', html)
    return m.group(1) if m else None


def normalise_team(name: str) -> str:
    s = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    s = re.sub(r"\[[^\]]*\]", "", s).strip()
    s = re.sub(r"\bA\.?F\.?C\.?$|\bF\.?C\.?$", "", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip().lower()


def clean_cell(value: Any) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return ""
    s = re.sub(r"\[[^\]]*\]", "", str(value))
    return re.sub(r"\s+", " ", s).strip()


def parse_date(text: str) -> str | None:
    """Day-first 'D Month YYYY' (ordinal suffix dropped) -> 'YYYY-MM-DD'; anything else -> None."""
    s = re.sub(r"^(\d+)(st|nd|rd|th)\b", r"\1", text)
    try:
        return datetime.strptime(s, "%d %B %Y").date().isoformat()
    except ValueError:
        return None


def _section_tables(soup: BeautifulSoup) -> list:
    """Every table.wikitable between id="Managerial_changes" and the next heading, in document order."""
    anchor = soup.find(id="Managerial_changes")
    if anchor is None:
        return []
    block = anchor.find_parent("div", class_="mw-heading") or (
        anchor if anchor.name in ("h2", "h3", "h4") else anchor.find_parent(["h2", "h3", "h4"])
    )
    tables = []
    for sib in block.find_next_siblings():
        cls = sib.get("class") or []
        if sib.name in ("h2", "h3", "h4") or "mw-heading" in cls:
            break
        if sib.name == "table" and "wikitable" in cls:
            tables.append(sib)
        else:
            tables.extend(sib.find_all("table", class_="wikitable"))
    return tables


def parse_page(
    html: str, season_id: str, team_map: dict[str, str], parse_rules: dict[str, Any]
) -> list[dict[str, Any]]:
    """Kept change rows of one page (content columns only), in document order, per DS-08 `parse_rules`."""
    column_keywords = parse_rules["column_keywords"]  # canonical column -> header keywords; order matters
    incoming_interim = rule_regex(parse_rules["interim"]["incoming_interim"])
    outgoing_interim = rule_regex(parse_rules["interim"]["outgoing_interim"])
    soup = BeautifulSoup(html, "lxml")
    for el in soup.select("sup.reference, sup.noprint, span.sortkey"):
        el.decompose()

    rows: list[dict[str, Any]] = []
    for table in _section_tables(soup):
        # read_html copies rowspan/colspan cells into every row they span and joins multi-row headers
        df = pd.read_html(StringIO(str(table)))[0]
        headers = [" ".join(map(str, c)) if isinstance(c, tuple) else str(c) for c in df.columns]
        col_of: dict[str, int] = {}
        for idx, header in enumerate(headers):
            low = header.lower()
            for key, words in column_keywords.items():
                if key not in col_of and any(w in low for w in words):
                    col_of[key] = idx
                    break
        if not {"team_wiki", "outgoing", "incoming"} <= col_of.keys():
            continue
        for values in df.itertuples(index=False, name=None):
            cells = {key: (clean_cell(values[col_of[key]]) if key in col_of else "") for key in column_keywords}
            if cells["team_wiki"] == "" or cells["team_wiki"].lower() == "team":
                continue
            rows.append({
                "season_id": season_id,
                "team_wiki": cells["team_wiki"],
                "outgoing": cells["outgoing"],
                "manner": cells["manner"],
                "vacancy_date": parse_date(cells["vacancy_date"]),
                "position": cells["position"],
                "incoming": cells["incoming"],
                "appointment_date": parse_date(cells["appointment_date"]),
                "team": team_map.get(normalise_team(cells["team_wiki"])),
                "incoming_interim": bool(incoming_interim.search(cells["incoming"])),
                "outgoing_interim": bool(
                    outgoing_interim.search(cells["outgoing"]) or outgoing_interim.search(cells["manner"])
                ),
            })
    return rows


def parse_season_file(
    path: Path,
    season_id: str,
    pinned_revision: str,
    team_map: dict[str, str],
    *,
    parse_rules: dict[str, Any],
    ingested_at: str,
    run_id: str,
) -> list[dict[str, Any]]:
    """Bronze records of one cached page; fails when the page is not the pinned revision (TB-3)."""
    html = path.read_text(encoding="utf-8")
    rev = revision_id(html)
    if rev != pinned_revision:
        raise ValueError(f"{path}: wgRevisionId {rev} != pinned revision {pinned_revision} for {season_id}")
    fetched_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    records = parse_page(html, season_id, team_map, parse_rules)
    for row_num, rec in enumerate(records, start=1):
        rec.update({
            "_source_id": SOURCE_ID,
            "_ingested_at": ingested_at,
            "_run_id": run_id,
            "_schema_version": SCHEMA_VERSION,
            "_source_row_num": row_num,
            "_revision_id": rev,
            "_page_title": page_title(season_id),
            "_fetched_at": fetched_at,
        })
    return records


def build_wiki_arrow(records: list[dict[str, Any]]) -> pa.Table:
    return pa.table({f.name: [r.get(f.name) for r in records] for f in ARROW_SCHEMA}, schema=ARROW_SCHEMA)


def parse_cache(
    html_dir: Path,
    contract: dict[str, Any],
    *,
    ingested_at: str,
    run_id: str,
    loaded: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    """Records of every pinned season whose pinned revision is not its latest loaded one (`loaded`: season -> revision)."""
    team_map = contract["team_map"]["map"]
    loaded = loaded or {}
    records: list[dict[str, Any]] = []
    for season_id, rev in pinned_revisions(contract).items():
        if loaded.get(season_id) == rev:
            continue
        path = Path(html_dir) / f"{season_id}.html"
        if not path.exists():
            raise FileNotFoundError(f"DS-08 page {path} not cached; run `make fetch-data` first")
        records.extend(parse_season_file(
            path, season_id, rev, team_map, parse_rules=contract["parse_rules"], ingested_at=ingested_at, run_id=run_id
        ))
    return records


def latest_loaded_revisions(con: duckdb.DuckDBPyConnection, alias: str = "lake") -> dict[str, str]:
    """season_id -> revision of its most recently ingested rows in Bronze."""
    if not table_exists(con, "bronze", TABLE_NAME, alias=alias):
        return {}
    rows = con.execute(
        f"SELECT season_id, arg_max(_revision_id, _ingested_at) FROM {alias}.bronze.{TABLE_NAME} GROUP BY season_id"
    ).fetchall()
    return {str(season): str(rev) for season, rev in rows}


def ingest(
    con: duckdb.DuckDBPyConnection,
    cfg: LakehouseConfig,
    *,
    run_id: str,
    html_dir: Path | None = None,
    force_append: bool = False,
) -> list[IngestSummary]:
    contract = load_contract(cfg.contracts_dir)
    loaded = {} if force_append else latest_loaded_revisions(con)
    records = parse_cache(
        html_dir or (cfg.data_dir / SOURCE_ID),
        contract,
        ingested_at=utc_now_iso(),
        run_id=run_id,
        loaded=loaded,
    )
    skipped = f"pinned revisions of all {len(loaded)} seasons already loaded" if (not records and loaded) else None
    summary = execute_bronze_dataset(
        con=con,
        cfg=cfg,
        run_id=run_id,
        job="ingest_wiki_managers",
        source_id=SOURCE_ID,
        table_name=TABLE_NAME,
        schema_filename=SCHEMA_FILE,
        records=records,
        build_arrow=build_wiki_arrow,
        skipped_reason=skipped,
    )
    return [summary]
