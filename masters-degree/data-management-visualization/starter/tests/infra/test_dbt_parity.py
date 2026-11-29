"""dbt reproduces pipelines/transform/silver.py on samples/: same rows, columns, values and row order.

Runs only where dbt is installed (`make test` runs it in the epl-tools image); skipped otherwise.
"""
import csv
import os
import shutil
import subprocess
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from orchestration.lakehouse import conform
from pipelines.analytics import anom, outliers, sprt
from pipelines.common import teams
from pipelines.transform import quality

STARTER = Path(__file__).resolve().parents[2]


def test_team_seed_matches_python_map():
    with open(STARTER / "dbt" / "seeds" / "team_name_map.csv", newline="") as f:
        rows = {r["wiki_name"]: (r["zenodo_name"], r["team_id"]) for r in csv.DictReader(f)}
    assert rows == {k: (v, teams.team_id(v)) for k, v in teams.WIKI_TO_ZENODO.items()}


@pytest.fixture(scope="module")
def dbt_ci(tmp_path_factory):
    if not shutil.which("dbt"):
        pytest.skip("dbt not installed (pip install -r requirements-lake.txt, or `make test`)")
    work = tmp_path_factory.mktemp("dbt")
    env = {**os.environ, "DBT_TARGET": "ci", "DBT_DUCKDB_PATH": str(work / "ci.duckdb"),
           "DBT_TARGET_PATH": str(work / "target"), "DBT_LOG_PATH": str(work / "logs")}
    p = subprocess.run(["dbt", "--no-use-colors", "build", "--project-dir", "dbt", "--profiles-dir", "dbt"],
                       cwd=STARTER, env=env, capture_output=True, text=True)
    assert p.returncode == 0, p.stdout[-3000:]
    con = duckdb.connect(str(work / "ci.duckdb"), read_only=True)
    yield con, p.stdout
    con.close()


def test_dq_warnings_match_quality_py(dbt_ci, mini_fact):
    _, out = dbt_ci
    summary, _ = quality.run_rules(mini_fact)
    for r in summary[summary.severity == "warn"].itertuples():
        name = "dq_" + r.rule_id[3:]
        line = next(ln for ln in out.splitlines() if f" {name}_" in ln and ("PASS" in ln or "WARN" in ln))
        got = int(line.split("WARN ")[1].split()[0]) if " WARN " in line else 0
        assert got == r.violations, f"{r.rule_id}: dbt {got}, quality.py {r.violations}"


def _same(a: pd.DataFrame, b: pd.DataFrame):
    pd.testing.assert_frame_equal(a.reset_index(drop=True), b[a.columns].reset_index(drop=True))


def test_fact_match_equals_silver_py(dbt_ci, mini_fact):
    con, _ = dbt_ci
    got = con.sql("SELECT * FROM silver.fact_match").df()
    assert list(got.columns) == list(mini_fact.columns)
    ref = pd.read_parquet(_parquet(mini_fact))          # as run_local's analytics see it
    _same(ref.drop(columns=["_ingested_at"]), conform("fact_match", got).drop(columns=["_ingested_at"])
          .assign(_run_id="test"))


def test_fact_team_match_equals_silver_py(dbt_ci, mini_team_match):
    con, _ = dbt_ci
    got = conform("fact_team_match", con.sql("SELECT * FROM silver.fact_team_match").df())
    _same(pd.read_parquet(_parquet(mini_team_match)), got)


def test_gold_staging_inputs_equal_python(dbt_ci, mini_fact):
    con, _ = dbt_ci
    fact = pd.read_parquet(_parquet(mini_fact))
    usable = quality.xg_usable_seasons(quality.xg_season_check(fact))
    totals = outliers.match_totals(fact)
    totals["xg"] = totals.xg.where(totals.season_id.isin(usable))      # DQ-301: quarantined xG is NULL in SQL
    for sql_name, py in (("bq1_match_totals", totals), ("bq2_referee_cards", anom.card_table(fact)),
                         ("bq4_season_results", sprt.home_table(fact))):
        got = con.sql(f"SELECT * FROM gold_staging.{sql_name}").df()
        pd.testing.assert_frame_equal(py.reset_index(drop=True), got[py.columns], check_dtype=False)


def test_dq_301_equals_quality_py(dbt_ci, mini_fact):
    con, _ = dbt_ci
    py = quality.xg_season_check(pd.read_parquet(_parquet(mini_fact)))
    got = con.sql("SELECT * FROM gold_staging.dq_xg_seasons").df()
    pd.testing.assert_frame_equal(py.reset_index(drop=True), got[py.columns], check_dtype=False)


def _parquet(df: pd.DataFrame):
    from io import BytesIO
    buf = BytesIO()
    df.to_parquet(buf, index=False)
    buf.seek(0)
    return buf
