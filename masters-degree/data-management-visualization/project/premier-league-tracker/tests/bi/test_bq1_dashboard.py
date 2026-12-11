"""BQ-1 Superset YAML bundle integrity and live Gold serving SQL smoke tests (svc_bi)."""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from pipelines.common.config import LakehouseConfig
from pipelines.common.iceberg import connect_polaris, table_exists

REPO_ROOT = Path("/app") if Path("/app/bi").exists() else Path(__file__).resolve().parents[2]
BQ1_BUNDLE = REPO_ROOT / "bi" / "superset" / "product" / "bq1_match_outliers"
OPS_DB_YAML = REPO_ROOT / "bi" / "superset" / "ops" / "data_health" / "databases" / "epl_lakehouse.yaml"


def _load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# 1. Offline Superset YAML bundle integrity tests
# ---------------------------------------------------------------------------

def test_bq1_bundle_structure_uuids_and_gold_isolation():
    meta = _load_yaml(BQ1_BUNDLE / "metadata.yaml")
    assert meta["version"] == "1.0.0"
    assert meta["type"] == "Dashboard"

    ops_db = _load_yaml(OPS_DB_YAML)
    prod_db = _load_yaml(BQ1_BUNDLE / "databases" / "epl_lakehouse.yaml")
    assert prod_db["uuid"] == ops_db["uuid"], "BQ-1 bundle must share EPL Lakehouse (svc_bi) database UUID"
    assert prod_db["expose_in_sqllab"] is False
    assert prod_db["allow_dml"] is False

    datasets = {}
    for p in sorted((BQ1_BUNDLE / "datasets" / "epl_lakehouse").glob("*.yaml")):
        ds = _load_yaml(p)
        assert ds["schema"] == "gold", f"Product dataset {p.name} must read gold.*, got {ds['schema']}"
        assert ds["database_uuid"] == prod_db["uuid"]
        datasets[ds["uuid"]] = ds
    assert len(datasets) == 4

    charts = {}
    for p in sorted((BQ1_BUNDLE / "charts").glob("*.yaml")):
        ch = _load_yaml(p)
        assert ch["dataset_uuid"] in datasets, f"Chart {p.name} references unknown dataset_uuid"
        params = ch["params"]
        if ch["viz_type"] == "echarts_timeseries_bar":
            x_axis = params.get("x_axis")
            groupby = params.get("groupby") or []
            assert x_axis not in groupby, f"Chart {p.name} duplicates x_axis '{x_axis}' in groupby (breaks Superset pivot)"
        charts[ch["uuid"]] = ch
    assert len(charts) == 14

    dash = _load_yaml(BQ1_BUNDLE / "dashboards" / "bq1_match_outliers.yaml")
    assert dash["slug"] == "bq1-match-outliers"
    assert dash["published"] is True

    pos = dash["position"]
    referenced_chart_uuids = {
        node["meta"]["uuid"]
        for node in pos.values()
        if isinstance(node, dict) and node.get("type") == "CHART"
    }
    assert referenced_chart_uuids == set(charts.keys()), "Every chart YAML must be placed in dashboard layout"

    # Verify all native filter targets resolve to valid dataset UUID and declared column
    native_filters = dash["metadata"]["native_filter_configuration"]
    assert len(native_filters) == 8
    for nf in native_filters:
        for target in nf["targets"]:
            ds_uuid = target["datasetUuid"]
            col_name = target["column"]["name"]
            assert ds_uuid in datasets
            ds_cols = {c["column_name"] for c in datasets[ds_uuid]["columns"]}
            assert col_name in ds_cols, f"Native filter '{nf['name']}' targets undeclared column '{col_name}'"


# ---------------------------------------------------------------------------
# 2. Live Polaris svc_bi serving SQL tests for BQ-1 dashboard charts
# ---------------------------------------------------------------------------

def test_bq1_serving_queries_return_expected_gold_results_as_svc_bi():
    cfg = LakehouseConfig.from_env()
    if not cfg.polaris_creds_file.exists():
        pytest.skip("Polaris runtime credentials not present; skipping live BQ-1 serving test")

    con = connect_polaris("svc_bi", cfg=cfg, alias="lake")
    try:
        if not table_exists(con, "gold", "bq1_match_outliers", alias="lake"):
            pytest.skip("gold.bq1_match_outliers not promoted yet")

        # C-01..C-03 KPIs (both 4-axis contract and 5-axis DS-01 + DS-02 metrics)
        total, multi4, multi5, upsets, stat_and_upset, three_axis, peak = con.execute(
            """
            SELECT
                COUNT(*),
                SUM(CASE WHEN is_multi_axis_outlier THEN 1 ELSE 0 END),
                SUM(CASE WHEN is_multi_axis_5 THEN 1 ELSE 0 END),
                SUM(CASE WHEN is_upset_outlier THEN 1 ELSE 0 END),
                SUM(CASE WHEN is_stat_and_upset_outlier THEN 1 ELSE 0 END),
                SUM(CASE WHEN axes_flagged_count >= 3 THEN 1 ELSE 0 END),
                ROUND(MAX(multi_axis_score), 2)
            FROM lake.gold.bq1_match_outliers
            """
        ).fetchone()
        assert total == 9880
        assert multi4 == 139
        assert multi5 == 173
        assert upsets == 278
        assert stat_and_upset == 5
        assert three_axis == 13
        assert peak == 3.0

        # DS-02 100% coverage in Gold (zero NULL implied_prob_actual or z_upset)
        missing_odds = con.execute(
            "SELECT COUNT(*) FROM lake.gold.bq1_match_outliers WHERE implied_prob_actual IS NULL OR z_upset IS NULL"
        ).fetchone()[0]
        assert missing_odds == 0

        # C-05 dataset_meta freshness & caveats row
        meta_rows = con.execute(
            """
            SELECT row_count, seasons_covered, active_caveats
            FROM lake.gold.dataset_meta
            WHERE table_name = 'gold.bq1_match_outliers'
            """
        ).fetchall()
        assert len(meta_rows) == 1
        assert meta_rows[0][0] == 9880
        assert "26 seasons" in meta_rows[0][1]
        assert "DQI-008" in meta_rows[0][2]

        # C-06 Seasonal outliers (26 seasons)
        season_rows = con.execute(
            """
            SELECT season_id, era_label, COUNT(*)
            FROM lake.gold.bq1_match_outliers
            WHERE is_multi_axis_outlier = TRUE
            GROUP BY season_id, era_label
            ORDER BY season_id
            """
        ).fetchall()
        assert len(season_rows) == 26
        season_map = {s: n for s, _, n in season_rows}
        assert season_map["2020-21"] == 11

        # C-07 Era outlier rate (5 eras, covid_season highest at 2.89%)
        era_rows = con.execute(
            """
            SELECT era_label,
                   ROUND(100.0 * SUM(CASE WHEN is_multi_axis_outlier THEN 1 ELSE 0 END) / COUNT(*), 2) AS rate_pct
            FROM lake.gold.bq1_match_outliers
            GROUP BY era_label
            ORDER BY rate_pct DESC
            """
        ).fetchall()
        assert len(era_rows) == 5
        assert era_rows[0] == ("covid_season", 2.89)

        # C-04 Top-12 clubs virtual dataset SQL (5-axis: Arsenal & Man City tied #1 = 26, Chelsea #3 = 22)
        dna_sql = _load_yaml(BQ1_BUNDLE / "datasets" / "epl_lakehouse" / "bq1_club_chaos_dna.yaml")["sql"]
        dna_rows = con.execute(dna_sql.replace("gold.bq1_match_outliers", "lake.gold.bq1_match_outliers")).fetchall()
        club_totals: dict[str, int] = {}
        for label, _, cnt in dna_rows:
            club_totals[label] = club_totals.get(label, 0) + cnt
        assert len(club_totals) == 12
        assert club_totals["Arsenal (26)"] == 26
        assert club_totals["Man City (26)"] == 26
        assert club_totals["Chelsea (22)"] == 22

        # Cross-source bubble map (412 notable matches = 173 multi-axis + 239 pure upsets)
        bubble_cnt = con.execute(
            "SELECT COUNT(*) FROM lake.gold.bq1_match_outliers WHERE is_multi_axis_5 = TRUE OR is_upset_outlier = TRUE"
        ).fetchone()[0]
        assert bubble_cnt == 412

        # Top-15 5-axis heatmap virtual dataset SQL (75 cells = 15 matches x 5 axes)
        hm_sql = _load_yaml(BQ1_BUNDLE / "datasets" / "epl_lakehouse" / "bq1_top15_axes_heatmap.yaml")["sql"]
        hm_sql_lake = hm_sql.replace("gold.bq1_match_outliers", "lake.gold.bq1_match_outliers")
        hm_rows = con.execute(hm_sql_lake).fetchall()
        assert len(hm_rows) == 75
        assert len({r[1] for r in hm_rows}) == 5

        reason_rows = con.execute(
            """
            SELECT outlier_reason_5, COUNT(*) AS n
            FROM lake.gold.bq1_match_outliers
            WHERE is_multi_axis_5 = TRUE
            GROUP BY outlier_reason_5
            ORDER BY n DESC
            """
        ).fetchall()
        assert len(reason_rows) == 16
        assert reason_rows[0] == ("goals; shots_on_target", 51)
        assert reason_rows[1] == ("cards; fouls", 36)

        # Calendar-month 5-axis outlier rate (Aug-Oct 2.40% vs Mar-Apr 1.22%)
        early_rate, spring_rate = con.execute(
            """
            SELECT
                ROUND(100.0 * SUM(CASE WHEN is_multi_axis_5 THEN 1 ELSE 0 END)
                      FILTER (WHERE EXTRACT(MONTH FROM match_date) IN (8, 9, 10))
                      / COUNT(*) FILTER (WHERE EXTRACT(MONTH FROM match_date) IN (8, 9, 10)), 2),
                ROUND(100.0 * SUM(CASE WHEN is_multi_axis_5 THEN 1 ELSE 0 END)
                      FILTER (WHERE EXTRACT(MONTH FROM match_date) IN (3, 4))
                      / COUNT(*) FILTER (WHERE EXTRACT(MONTH FROM match_date) IN (3, 4)), 2)
            FROM lake.gold.bq1_match_outliers
            """
        ).fetchone()
        assert early_rate == 2.40
        assert spring_rate == 1.22

        # Top 5-Axis Ranked Matches Leaderboard (#1 Arsenal 1-2 Leeds 2001-02, #2 Portsmouth 7-4 Reading 2007-08, #3 QPR 1-0 Chelsea 2011-12)
        top3 = con.execute(
            """
            SELECT outlier_rank_5, season_id, home_team_name, scoreline, away_team_name, axes_flagged_5
            FROM lake.gold.bq1_match_outliers
            ORDER BY outlier_rank_5 ASC
            LIMIT 3
            """
        ).fetchall()
        assert top3[0] == (1, "2001-02", "Arsenal", "1-2", "Leeds", 2)
        assert top3[1] == (2, "2007-08", "Portsmouth", "7-4", "Reading", 3)
        assert top3[2] == (3, "2011-12", "QPR", "1-0", "Chelsea", 3)
    finally:
        con.close()
