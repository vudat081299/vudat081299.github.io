import numpy as np
import pandas as pd
import pytest

from pipelines.reporting import eda


def _fact(rows: list[dict]) -> pd.DataFrame:
    """Hand-built fact_match rows; unspecified counts are 0, xG missing."""
    base = {"season_id": "2018-19", "crowd_regime": "normal", "result": "D", "xg_home": np.nan, "xg_away": np.nan}
    cols = [c for pair in eda.COUNTS.values() for c in pair]
    out = pd.DataFrame([{**base, **{c: 0 for c in cols}, **r} for r in rows])
    out["match_id"] = [f"m{i}" for i in range(len(out))]
    out["era"] = np.where(out.season_id >= "2019-20", "var", "pre_var")
    out["fanless_window"] = out.crowd_regime.ne("normal")
    for c in cols:
        out[c] = out[c].astype("Int64")
    out[["xg_home", "xg_away"]] = out[["xg_home", "xg_away"]].astype("Float64")
    return out


# --- tier 1: hand-calculated -------------------------------------------------------------------
def test_outcome_shares_by_hand():
    f = _fact([{"result": r} for r in "HHDA"])
    o = eda.outcome_shares(f).iloc[0]
    assert (o.matches, o.home_wins, o.draws, o.away_wins) == (4, 2, 1, 1)
    assert (o.home_win_share, o.draw_share, o.away_win_share) == (0.5, 0.25, 0.25)


def test_counts_and_ratio_by_hand():
    # goals per match 1, 3, 5: mean 3, sample variance 4, ratio 4/3; reds all 0 -> ratio undefined
    f = _fact([{"home_goals": 1}, {"home_goals": 2, "away_goals": 1}, {"home_goals": 4, "away_goals": 1}])
    s = eda.by_season(eda.match_counts(f)).set_index("metric")
    assert s.loc["goals", "mean"] == 3 and s.loc["goals", "var"] == 4
    assert s.loc["goals", "var_mean_ratio"] == pytest.approx(4 / 3)
    assert np.isnan(s.loc["red", "var_mean_ratio"])


def test_periods_overlap_as_documented():
    f = _fact([{"season_id": "2018-19"}, {"season_id": "2019-20"},
               {"season_id": "2020-21", "crowd_regime": "closed_doors"},
               {"season_id": "2020-21", "crowd_regime": "capped"}])
    p = eda.by_period(eda.match_counts(f))
    n = p[p.metric == "goals"].set_index("period").n
    assert n.to_dict() == {"pre_var": 1, "var": 3, "var_with_crowds": 1, "closed_doors": 1, "fanless_window": 2}


def test_stable_band_reports_the_extreme_seasons():
    season = pd.DataFrame({"season_id": ["2017-18", "2018-19", "2019-20"], "metric": "goals",
                           "mean": [2.5, 2.9, 3.1]})
    b = eda.stable_band(season).set_index("era")
    assert b.loc["pre_var", "min_season"] == "2017-18" and b.loc["pre_var", "max_season"] == "2018-19"
    assert b.loc["var", "seasons"] == 1 and b.loc["var", "median_mean"] == 3.1


def test_xg_counts_one_sided_matches():
    f = _fact([{"xg_home": 1.0, "xg_away": 0.5}, {"xg_home": 0.7}, {}])
    tm = pd.DataFrame({"season_id": "2018-19", "xg_for": [1.0, 0.5, 0.7, np.nan, np.nan, np.nan],
                       "goals_for": 0, "sot_for": 0})
    x = eda.xg_by_season(f, tm).iloc[0]
    assert (x.matches, x.matches_xg_both, x.matches_xg_one_side, x.with_xg) == (3, 1, 1, 3)
    assert x.distinct_xg_pairs == 1
    assert np.isnan(x.r_match_xg_goals)          # fewer than 2 * XG_MIN_MATCHES: no verdict


# --- tier 2: simulation with a known answer ----------------------------------------------------
def _team_match(x: np.ndarray, seasons: np.ndarray) -> pd.DataFrame:
    tm = pd.DataFrame({"season_id": seasons})
    for col in eda.TEAM_COUNTS.values():
        tm[col] = x
    return tm


def test_dispersion_separates_poisson_from_negative_binomial():
    rng = np.random.default_rng(7)
    n, seasons = 8000, np.repeat(["2000-01", "2001-02", "2002-03", "2003-04"], 2000)
    pois = rng.poisson(3.0, n)
    nb = rng.negative_binomial(3, 3 / (3 + 3.0), n)           # mean 3, var = 3 + 9/3 = 6, ratio 2
    for x, want in ((pois, 1.0), (nb, 2.0)):
        f = _fact([{"season_id": s, "home_goals": int(v)} for s, v in zip(seasons, x)])
        d = eda.dispersion(eda.match_counts(f), _team_match(x, seasons)).set_index(["grain", "metric"])
        assert d.loc[("match_total", "goals"), "within_season_median"] == pytest.approx(want, abs=0.15)
        assert d.loc[("team_match", "goals"), "pooled_ratio"] == pytest.approx(want, abs=0.15)


def test_xg_check_finds_a_shuffled_season():
    rng = np.random.default_rng(11)
    rows, tms = [], []
    for s, shuffle in (("2019-20", False), ("2020-21", True)):
        sot = rng.poisson(4.5, size=(200, 2))
        goals = rng.binomial(sot, 0.3)
        xg = 0.3 * sot + rng.normal(0, 0.3, size=(200, 2)) + 0.2
        if shuffle:
            xg = xg[rng.permutation(200)]
        rows += [{"season_id": s, "home_goals": g[0], "away_goals": g[1], "home_sot": t[0], "away_sot": t[1],
                  "xg_home": v[0], "xg_away": v[1]} for g, t, v in zip(goals, sot, xg)]
        tms.append(pd.DataFrame({"season_id": s, "xg_for": xg.ravel(), "goals_for": goals.ravel(),
                                 "sot_for": sot.ravel()}))
    x = eda.xg_by_season(_fact(rows), pd.concat(tms, ignore_index=True)).set_index("season_id")
    assert x.loc["2019-20", "r_xg_goals"] > 0.3 and x.loc["2019-20", "r_match_xg_sot"] > 0.3
    assert abs(x.loc["2020-21", "r_xg_goals"]) < 0.2 and not x.loc["2020-21", "plausible"]


# --- on the self-made sample league ------------------------------------------------------------
def test_run_on_samples(mini_fact, mini_team_match):
    out = eda.run(mini_fact, mini_team_match)
    assert set(out) == {"outcomes_by_season", "outcomes_by_period", "counts_by_season", "counts_by_period",
                        "stable_band", "dispersion", "xg_by_season"}
    o = out["outcomes_by_season"]
    assert o[["home_win_share", "draw_share", "away_win_share"]].sum(axis=1).tolist() == pytest.approx([1.0] * len(o))
    assert o.matches.sum() == len(mini_fact)
    assert out["counts_by_season"].season_id.nunique() == mini_fact.season_id.nunique()
