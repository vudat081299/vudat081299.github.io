import hashlib

import pandas as pd

from pipelines.common import calendar
from pipelines.transform import silver


def test_season_id():
    assert calendar.season_id("0001") == "2000-01"
    assert calendar.season_id("1920") == "2019-20"
    assert calendar.season_id(910) == "2009-10"


def test_fact_match_shape_and_leakage_columns_dropped(mini_raw, mini_fact):
    assert len(mini_fact) == len(mini_raw) == 24
    assert set(mini_fact.season_id) == {"2019-20", "2020-21"}
    assert "SeasonPosHome" not in mini_fact.columns
    assert mini_fact.match_id.is_unique


def test_kickoff_converted_to_utc(mini_fact):
    aug = mini_fact[mini_fact.match_date == "2019-08-10"].kickoff_ts.iloc[0]
    jan = mini_fact[mini_fact.match_date == "2020-01-11"].kickoff_ts.iloc[0]
    assert (aug.hour, jan.hour) == (14, 15)                # 15:00 BST = 14:00 UTC, 15:00 GMT = 15:00 UTC


def test_malformed_kickoff_is_repaired_and_flagged(mini_fact):
    r = mini_fact[mini_fact.kickoff_repaired]
    assert len(r) == 1 and r.kickoff_local.iloc[0] == "17:30" and r.kickoff_ts.notna().all()


def test_weekday_checked_against_the_date(mini_fact):
    r = mini_fact[mini_fact.weekday_mismatch]
    assert r.match_date.dt.strftime("%Y-%m-%d").tolist() == ["2020-07-26"]


def test_crowd_regime_by_date_not_attendance(mini_fact):
    def regime(day):
        return set(mini_fact.loc[mini_fact.match_date == pd.Timestamp(day), "crowd_regime"])
    assert regime("2020-03-07") == {"normal"}
    assert regime("2020-06-20") == {"closed_doors"}          # the file says 30,000: the date wins
    assert regime("2020-12-05") == {"capped"}
    assert regime("2021-03-13") == {"closed_doors"}
    assert regime("2021-05-23") == {"capped"}
    assert regime("2020-09-12") == {"closed_doors"}


def test_team_match_two_rows_per_match(mini_fact, mini_team_match):
    tm = mini_team_match
    assert len(tm) == 2 * len(mini_fact)
    assert (tm.groupby("match_id").size() == 2).all()
    assert (tm.groupby("match_id").gd.sum() == 0).all()
    assert (tm.groupby("match_id").points.sum().isin([2, 3])).all()
    assert tm.groupby(["season_id", "team"]).team_match_no.max().eq(6).all()


def test_rebuild_is_identical(mini_raw):
    def digest(df):
        return hashlib.sha256(pd.util.hash_pandas_object(df.drop(columns=["_ingested_at"], errors="ignore"), index=True).values).hexdigest()
    a = silver.build_team_match(silver.build_fact_match(mini_raw))
    b = silver.build_team_match(silver.build_fact_match(mini_raw.sample(frac=1, random_state=1)))
    assert digest(a) == digest(b)
