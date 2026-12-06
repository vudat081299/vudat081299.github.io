"""Offline tests for the DS-08 Wikipedia managerial-changes ingestor and its fetch guard (synthetic fixture)."""
from __future__ import annotations

import shutil
from pathlib import Path

import duckdb
import pytest

from pipelines.ingestion import fetch_data
from pipelines.ingestion import ingest_wiki_managers as wiki
from pipelines.ingestion.validator import SchemaValidator

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "samples" / "wiki_managerial_changes_sample.html"
SCHEMA = REPO / "contracts" / "schemas" / "wiki_manager_changes.schema.json"
FIXTURE_REV = "1000000001"
CONTRACT = wiki.load_contract(REPO / "contracts")
TEAM_MAP = CONTRACT["team_map"]["map"]
PARSE_RULES = CONTRACT["parse_rules"]


def _records() -> list[dict]:
    return wiki.parse_season_file(
        FIXTURE, "2010-11", FIXTURE_REV, TEAM_MAP,
        parse_rules=PARSE_RULES, ingested_at="2026-12-06T00:00:00Z", run_id="pytest_wiki",
    )


def test_fixture_rows_follow_parse_rules():
    recs = _records()
    # header repeated in tbody, empty-team row, the non-change table and the next section are not rows
    assert [r["team_wiki"] for r in recs] == [
        "Arsenal F.C.",
        "Arsenal F.C.",  # rowspan copied
        "Wolverhampton Wanderers",  # span.sortkey stripped
        "Imaginary Town A.F.C.",
        "Brighton & Hove Albion",
        "Swansea City A.F.C.",  # second table, wrapped in a div, header "Club"/"Replaced by"
    ]
    assert [r["_source_row_num"] for r in recs] == [1, 2, 3, 4, 5, 6]
    assert [r["team"] for r in recs] == ["Arsenal", "Arsenal", "Wolves", None, "Brighton", "Swansea"]
    assert [r["manner"] for r in recs][2:4] == ["Mutual consent", "Mutual consent"]  # rowspan copied
    assert [r["vacancy_date"] for r in recs] == [
        "2010-09-01", "2010-10-15", "2011-01-03", "2011-02-10", None, "2011-03-04",
    ]
    assert [r["appointment_date"] for r in recs] == [
        "2010-09-02", "2010-10-15", None, "2011-02-11", "2011-05-01", "2011-03-04",
    ]
    assert [r["incoming_interim"] for r in recs] == [True, False, False, False, False, True]
    assert [r["outgoing_interim"] for r in recs] == [False, True, False, True, True, False]
    assert recs[3]["position"] == "Pre-season"
    assert {r["_revision_id"] for r in recs} == {FIXTURE_REV}
    assert {r["_page_title"] for r in recs} == {"2010–11 Premier League"}
    assert all(r["_fetched_at"].endswith("Z") for r in recs)


def test_schema_quarantines_unparsed_vacancy_and_keeps_null_team_and_appointment():
    res = SchemaValidator(SCHEMA).validate_batch(_records())
    assert len(res.valid_records) == 5
    assert len(res.rejected_records) == 1
    assert res.rejected_records[0]["row_index"] == 5
    assert "vacancy_date" in res.rejected_records[0]["error_reason"]
    assert not res.drift_fields
    tbl = wiki.build_wiki_arrow(res.valid_records)
    assert tbl.num_rows == 5
    assert tbl.schema.names == list(wiki.ARROW_SCHEMA.names)
    assert tbl.column("team").null_count == 1
    assert tbl.column("appointment_date").null_count == 1


def test_page_not_at_pinned_revision_fails():
    with pytest.raises(ValueError, match="pinned revision"):
        wiki.parse_season_file(FIXTURE, "2010-11", "999", TEAM_MAP, parse_rules=PARSE_RULES, ingested_at="x", run_id="r")


def test_parse_cache_reads_pinned_seasons_and_skips_loaded_revisions(tmp_path: Path):
    shutil.copy(FIXTURE, tmp_path / "2010-11.html")
    contract = {"pinning": {"pinned_revisions": {"2010-11": int(FIXTURE_REV)}}, "team_map": {"map": TEAM_MAP},
                "parse_rules": PARSE_RULES}
    assert len(wiki.parse_cache(tmp_path, contract, ingested_at="x", run_id="r")) == 6
    assert wiki.parse_cache(tmp_path, contract, ingested_at="x", run_id="r", loaded={"2010-11": FIXTURE_REV}) == []
    # pin rolled back to an older revision that is in Bronze but not the latest loaded: parsed again
    assert len(wiki.parse_cache(tmp_path, contract, ingested_at="x", run_id="r", loaded={"2010-11": "1000000002"})) == 6
    contract["pinning"]["pinned_revisions"]["2011-12"] = 5
    with pytest.raises(FileNotFoundError, match="make fetch-data"):
        wiki.parse_cache(tmp_path, contract, ingested_at="x", run_id="r")


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Évertön FC", "everton"),
        ("Manchester United F.C.[1]", "manchester united"),
        ("AFC Bournemouth", "afc bournemouth"),
        ("Brighton and Hove Albion  ", "brighton and hove albion"),
        ("Swansea City afc", "swansea city"),
    ],
)
def test_team_normalisation(raw, expected):
    assert wiki.normalise_team(raw) == expected


def test_team_map_covers_contract_keys():
    assert all(TEAM_MAP[wiki.normalise_team(k)] == v for k, v in TEAM_MAP.items())


@pytest.mark.parametrize(
    "text, expected",
    [("1st September 2010", "2010-09-01"), ("23 May 2011", "2011-05-23"), ("TBA", None), ("31 February 2011", None), ("", None)],
)
def test_parse_date(text, expected):
    assert wiki.parse_date(text) == expected


def test_latest_loaded_revision_per_season():
    con = duckdb.connect(":memory:")
    con.execute("ATTACH ':memory:' AS lake")
    assert wiki.latest_loaded_revisions(con) == {}
    con.execute("CREATE SCHEMA lake.bronze")
    con.execute(
        "CREATE TABLE lake.bronze.wiki_manager_changes AS SELECT * FROM (VALUES"
        " ('2010-11', '1', '2026-01-01T00:00:00Z'), ('2010-11', '2', '2026-02-01T00:00:00Z'),"
        " ('2010-11', '1', '2026-03-01T00:00:00Z'), ('2011-12', '5', '2026-01-01T00:00:00Z'))"
        " t(season_id, _revision_id, _ingested_at)"
    )
    assert wiki.latest_loaded_revisions(con) == {"2010-11": "1", "2011-12": "5"}


def test_ds08_pinned_revisions_requires_26_entries(tmp_path: Path, monkeypatch):
    src = tmp_path / "sources.yaml"
    src.write_text('pinned_revisions:\n  "2000-01": 1\n  "2001-02": 2\n', encoding="utf-8")
    monkeypatch.setattr(fetch_data, "SOURCES_YAML", src)
    with pytest.raises(ValueError, match="26"):
        fetch_data.ds08_pinned_revisions()


def test_page_title_and_pinned_revisions():
    assert wiki.page_title("2006-07") == "2006–07 FA Premier League"
    assert wiki.page_title("2007-08") == "2007–08 Premier League"
    pinned = wiki.pinned_revisions(CONTRACT)
    assert len(pinned) == 26
    assert fetch_data.ds08_pinned_revisions() == pinned


def test_fetch_fails_before_first_request_without_user_agent(monkeypatch):
    def no_request(*args, **kwargs):
        raise AssertionError("a request was attempted")

    monkeypatch.delenv("WIKI_USER_AGENT", raising=False)
    monkeypatch.setattr(fetch_data, "download", no_request)
    monkeypatch.setattr("sys.argv", ["fetch_data.py", "--sources", "DS-01,DS-08"])
    assert fetch_data.main() == 2


def test_fetch_jobs_use_pinned_oldid_urls():
    jobs = fetch_data.build_jobs({"DS-08"})
    assert len(jobs) == 26
    source_id, url, dest = jobs[0]
    assert (source_id, url, dest.name) == ("DS-08", "https://en.wikipedia.org/w/index.php?oldid=1371813087", "2000-01.html")
