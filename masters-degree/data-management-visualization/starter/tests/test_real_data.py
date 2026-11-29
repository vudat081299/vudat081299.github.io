"""Tier 3 · sanity checks on the real data. Skipped until `python -m pipelines.run_local` has run.

They read the folders named by EPL_REAL_DATA_DIR (default: <starter>/data), not the per-test tmp dir.
"""
import os
from pathlib import Path

import pandas as pd
import pytest

from pipelines.analytics import sprt
from pipelines.transform import quality

REAL = Path(os.environ.get("EPL_REAL_DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
FACT = REAL / "silver" / "fact_match.parquet"
pytestmark = pytest.mark.skipif(not FACT.exists(), reason="real data not built: run python -m pipelines.run_local")


@pytest.fixture(scope="module")
def fact():
    return pd.read_parquet(FACT)


def test_volume(fact):
    assert len(fact) == 9880 and fact.season_id.nunique() == 26
    assert fact.groupby("season_id").size().eq(380).all()


def test_no_blocking_rule_fails(fact):
    summary, _ = quality.run_rules(fact)
    assert quality.blocking(summary).empty


def test_xg_epochs(fact):
    xg = fact.xg_home.notna() & fact.xg_away.notna()
    assert not xg[fact.season_id <= "2017-18"].any()
    assert xg[fact.season_id >= "2019-20"].all()


def test_xg_present_but_not_plausible_from_2019_20(fact):
    chk = quality.xg_season_check(fact).set_index("season_id")
    assert chk.loc["2018-19", "plausible"] and chk.loc["2018-19", "coverage"] < 0.6     # 197 of 380 matches
    modern = chk.loc[chk.index >= "2019-20"]
    assert (modern.coverage == 1).all() and not modern.plausible.any()
    assert (modern.r_xg_goals.abs() < 0.15).all()
    assert quality.xg_usable_seasons(chk.reset_index()) == []


def test_closed_door_calendar(fact):
    cd = fact[fact.crowd_regime == "closed_doors"]
    assert cd.match_date.min() == pd.Timestamp("2020-06-17")
    assert (fact[fact.season_id == "2019-20"].fanless_window.sum()) == 92


def test_home_advantage_shape(fact):
    t = sprt.home_table(fact).set_index("season_id")
    assert t.loc["2020-21", "home_wins"] < t.loc["2020-21", "away_wins"]
    assert (t.drop("2020-21").home_wins > t.drop("2020-21").away_wins).all()
    assert sprt.estimate_p1(fact) == pytest.approx(0.62, abs=0.01)
