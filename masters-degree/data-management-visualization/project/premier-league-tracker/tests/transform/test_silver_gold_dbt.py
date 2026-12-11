"""Offline dbt Silver/Gold build, deduplication, and idempotency tests using golden sample."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

import duckdb

from pipelines.analytics.bq3_cusum import build_bq3_team_cusum_staging
from pipelines.ingestion import ingest_football_data, ingest_wiki_managers, ingest_zenodo
from pipelines.ingestion.base import read_csv_rows

DBT_DIR = Path("/app/dbt") if Path("/app/dbt").exists() else Path("dbt")
SAMPLES_DIR = Path("/app/samples") if Path("/app/samples").exists() else Path("samples")
CONTRACTS_DIR = Path("/app/contracts") if Path("/app/contracts").exists() else Path("contracts")
# DQ-009 (20 clubs), DQ-030 (380 matches/season), and DQ-031 (all 26 DS-02 seasons) need full seasons; sample has 25 matches
FULL_SEASON_TESTS = [
    "test_dq009_team_season_summary_grain",
    "test_dq030_season_volume",
    "test_dq031_ds02_odds_coverage",
]


def test_dbt_silver_gold_dedup_and_idempotency(tmp_path: Path):
    db_path = tmp_path / "epl_test.duckdb"
    headers, rows = read_csv_rows(SAMPLES_DIR / "zenodo_sample.csv")
    records = [
        ingest_zenodo.parse_zenodo_row(raw, row_num, ingested_at="2026-12-02T10:00:00Z", run_id="r1")
        for row_num, raw in rows
    ]
    # Append a duplicate of row 1 with newer _ingested_at to verify Silver deduplication
    dup = dict(records[0])
    dup["_ingested_at"] = "2026-12-02T11:00:00Z"
    dup["_run_id"] = "r2"
    records.append(dup)

    arrow_tbl = ingest_zenodo.build_zenodo_arrow(headers, records)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
        con.register("_bronze_sample", arrow_tbl)
        con.execute("CREATE TABLE bronze.zenodo_epl_matches_raw AS SELECT * FROM _bronze_sample")
        con.unregister("_bronze_sample")
        # synthetic DS-08 page moved from 2010-11 to the sample's 2025-26, its first club renamed to one with two 2025-26
        # sample matches: Tottenham changes manager between 2025-08-16 and 2026-05-24 (ds08_appointment, in-season change);
        # Wolves' TBA appointment leaves 2026-05-24 to an unlisted caretaker
        page = (SAMPLES_DIR / "wiki_managerial_changes_sample.html").read_text(encoding="utf-8")
        page = page.replace("2010", "2025").replace("2011", "2026").replace("Arsenal F.C.", "Tottenham Hotspur F.C.")
        (tmp_path / "2025-26.html").write_text(page, encoding="utf-8")
        ds08 = ingest_wiki_managers.load_contract(CONTRACTS_DIR)
        wiki_rows = ingest_wiki_managers.parse_season_file(
            tmp_path / "2025-26.html", "2025-26", "1000000001", ds08["team_map"]["map"],
            parse_rules=ds08["parse_rules"], ingested_at="2026-12-02T10:00:00Z", run_id="r1",
        )
        wiki_rows = [r for r in wiki_rows if r["vacancy_date"] is not None]  # the schema rejects rows without a vacancy date
        con.register("_wiki_sample", ingest_wiki_managers.build_wiki_arrow(wiki_rows))
        con.execute("CREATE TABLE bronze.wiki_manager_changes AS SELECT * FROM _wiki_sample")
        con.unregister("_wiki_sample")
        # DS-02 sample odds (0001 + 2425; Charlton vs Man City in 0001 joins zenodo_sample.csv)
        fd_records = []
        for fname, sc in [("football_data_0001_sample.csv", "0001"), ("football_data_2425_sample.csv", "2425")]:
            _, fd_rows = read_csv_rows(SAMPLES_DIR / fname)
            for row_num, raw in fd_rows:
                fd_records.append(
                    ingest_football_data.parse_football_data_row(
                        raw, row_num, season_code=sc, ingested_at="2026-12-02T10:00:00Z", run_id="r1"
                    )
                )
        con.register("_fd_sample", ingest_football_data.build_football_data_arrow(fd_records))
        con.execute("CREATE TABLE bronze.football_data_odds_raw AS SELECT * FROM _fd_sample")
        con.unregister("_fd_sample")
    finally:
        con.close()

    env = os.environ.copy()
    env["DBT_TARGET"] = "local_test"
    env["DBT_LOCAL_DUCKDB_PATH"] = str(db_path)

    for _ in range(2):
        proc = subprocess.run(
            ["dbt", "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR), "--exclude", *FULL_SEASON_TESTS],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"dbt build failed:\n{proc.stdout}\n{proc.stderr}"

    con = duckdb.connect(str(db_path))
    try:
        assert con.execute("SELECT COUNT(*) FROM silver.fact_match").fetchone()[0] == 25
        assert con.execute("SELECT COUNT(*) FROM silver.fact_team_match").fetchone()[0] == 50
        assert con.execute("SELECT COUNT(*) FROM gold_staging.bq1_match_outliers").fetchone()[0] == 25
        assert con.execute("SELECT COUNT(*) FROM gold_staging.bq4_home_advantage_sprt").fetchone()[0] == 50
        assert con.execute("SELECT COUNT(*) FROM silver.fact_match WHERE season_id < '2018-19' AND (xg_home IS NOT NULL OR xg_away IS NOT NULL)").fetchone()[0] == 0

        # DQ-016: no xG in BQ-1; REQ-07: BQ-4 carries crowd_regime; DQ-031: DS-02 sample joins with score parity
        assert con.execute("SELECT COUNT(*) FROM gold_staging.bq1_match_outliers WHERE has_xg_data OR xg_total IS NOT NULL").fetchone()[0] == 0
        assert con.execute("SELECT COUNT(z_fouls) FROM gold_staging.bq1_match_outliers").fetchone()[0] == 25
        assert con.execute("SELECT COUNT(*) FROM silver.fact_match_odds WHERE score_matches_ds01 AND date_matches_ds01").fetchone()[0] >= 1
        assert con.execute(
            "SELECT COUNT(*) FROM gold_staging.bq1_match_outliers WHERE implied_prob_actual IS NOT NULL AND scoreline IS NOT NULL AND referee_name IS NOT NULL"
        ).fetchone()[0] >= 1
        # 2019-20 restart (2020-07-26) and 2020-21 (2020-09-12, four matches) are closed doors
        assert con.execute(
            "SELECT crowd_regime, is_closed_doors, COUNT(*) FROM gold_staging.bq4_home_advantage_sprt"
            " WHERE sprt_mode = 'all_matches' GROUP BY ALL ORDER BY ALL"
        ).fetchall() == [("closed_doors", True, 5), ("normal", False, 20)]

        bq3_cnt = build_bq3_team_cusum_staging(con, alias=None)
        assert bq3_cnt == 50
        assert con.execute(
            "SELECT COUNT(*) FROM gold_staging.bq3_team_cusum WHERE tenure_start_source = 'spell_start' AND tenure_start_date IS NULL AND NOT is_caretaker"
        ).fetchone()[0] == 48
        # DS-08 tenures: one ds08_appointment (an in-season manager change), one unlisted caretaker; is_manager_change never NULL
        assert con.execute(
            "SELECT start_source, is_caretaker, COUNT(*) FROM silver.dim_manager_tenure WHERE start_source <> 'spell_start' GROUP BY ALL ORDER BY ALL"
        ).fetchall() == [("ds08_appointment", False, 1), ("unlisted_caretaker", True, 1)]
        assert con.execute(
            "SELECT team_id, match_date::VARCHAR, manager_id, season_id FROM silver.fact_team_match WHERE is_manager_change"
        ).fetchall() == [("tottenham", "2026-05-24", "ezra_quillfeather", "2025-26")]
        assert con.execute("SELECT COUNT(*) FROM silver.fact_team_match WHERE is_manager_change IS NULL").fetchone()[0] == 0
        assert con.execute(
            "SELECT tenure_start_source, is_caretaker, is_manager_change, COUNT(*) FROM gold_staging.bq3_team_cusum"
            " WHERE tenure_start_source <> 'spell_start' GROUP BY ALL ORDER BY ALL"
        ).fetchall() == [("ds08_appointment", False, True, 1), ("unlisted_caretaker", True, False, 1)]
        # REQ-13: one dataset_meta row per gold.bq1..bq4 in local_test too
        assert sorted(r[0] for r in con.execute("SELECT table_name FROM gold_staging.dataset_meta").fetchall()) == [
            "gold.bq1_match_outliers",
            "gold.bq2_referee_anom",
            "gold.bq3_team_cusum",
            "gold.bq4_home_advantage_sprt",
        ]
    finally:
        con.close()
