import numpy as np
import pandas as pd
import pytest

from pipelines.analytics import cusum


# --- tier 1: hand-calculated -------------------------------------------------------------------
def test_cusum_path_by_hand():
    # k = 0.5, h = 3. C+: 0, 0.5, 2.0, 3.5 -> alarm at step 4; C+ was last 0 at step 1 -> change at step 2
    p = cusum.cusum_path(np.array([0.0, 1, 2, 2, 0]), k=0.5, h=3)
    assert p.c_plus.tolist()[:4] == [0, 0.5, 2.0, 3.5]
    assert p.alarm.tolist() == ["", "", "", "up", ""]
    assert p.change_step[3] == 2
    assert p.c_plus[4] == 0 and p.c_minus[4] == 0             # both sides reset after the alarm


def test_cusum_down_side():
    p = cusum.cusum_path(np.array([1.0, -2, -2, -2]), k=0.5, h=4)
    assert p.alarm.tolist() == ["", "", "", "down"] and p.change_step[3] == 2


# --- tier 2: simulation with a known answer ----------------------------------------------------
def test_arl0_matches_textbook_value():
    # Montgomery, Introduction to SQC, Table 9.3: two-sided tabular CUSUM, k = 0.5, h = 4 -> ARL0 = 168
    assert cusum.arl_two_sided(4.0, 0.5, runs=20000, seed=1) == pytest.approx(168, rel=0.05)


def test_shift_is_detected_near_the_true_change_point():
    rng = np.random.default_rng(7)
    good = 0
    for _ in range(300):
        z = np.r_[rng.standard_normal(19), rng.standard_normal(19) - 1.5]     # shift down at match 20
        p = cusum.cusum_path(z, 0.5, 4.17)
        a = p[p.alarm == "down"]
        if len(a) and abs(int(a.change_step.iloc[0]) - 20) <= 3:
            good += 1
    assert good / 300 >= 0.6


def _toy_league(rng, seasons=("2000-01", "2001-02", "2002-03"), teams=("A", "B", "C", "D")):
    rows = []
    for s in seasons:
        for t in teams:
            for n in range(1, 39):
                rows.append({"season_id": s, "team": t, "team_match_no": n,
                             "match_date": pd.Timestamp(int(s[:4]), 8, 1) + pd.Timedelta(days=7 * n),
                             "gd": float(rng.integers(-3, 4)), "xgd": np.nan})
    return pd.DataFrame(rows)


# --- anti-leakage (architecture: baselines use kickoff_ts < anchor) ----------------------------
def test_baseline_does_not_peek_at_the_monitored_season():
    rng = np.random.default_rng(8)
    tm = _toy_league(rng)
    base = cusum.baselines(tm, "gd").set_index(["season_id", "team"])
    m = tm.season_id == "2001-02"
    for change in (lambda x: x + 5,                                          # level: would leak into mu0
                   lambda x: 3 * x,                                          # scale: would leak into sigma0
                   lambda x: x + rng.normal(0, 2, len(x))):                  # noise: both
        mutated = tm.copy()
        mutated.loc[m, "gd"] = change(mutated.loc[m, "gd"].to_numpy())      # change the whole monitored season
        base2 = cusum.baselines(mutated, "gd").set_index(["season_id", "team"])
        pd.testing.assert_series_equal(base.loc["2001-02"].mu0, base2.loc["2001-02"].mu0)
        pd.testing.assert_series_equal(base.loc["2001-02"].sigma0, base2.loc["2001-02"].sigma0)
    assert base.loc[("2001-02", "A"), "baseline_rule"] == "previous_season"
    assert base.loc[("2000-01", "A"), "baseline_rule"] == "first_n"


def test_first_n_baseline_uses_only_the_first_matches():
    rng = np.random.default_rng(9)
    tm = _toy_league(rng, seasons=("2000-01",))
    b1 = cusum.baselines(tm, "gd")
    late = tm.team_match_no > cusum.Params().n_first
    tm.loc[late, "gd"] = 9.0
    b2 = cusum.baselines(tm, "gd")
    assert b1.mu0.tolist() == b2.mu0.tolist() and b1.sigma0.tolist() == b2.sigma0.tolist()
    assert (b1.monitor_from == cusum.Params().n_first + 1).all()


def test_cusum_up_to_t_ignores_matches_after_t():
    rng = np.random.default_rng(10)
    tm = _toy_league(rng)
    base = cusum.baselines(tm, "gd")
    p1, _ = cusum.run_cusum(tm, base, h=4.17, k=0.5)
    fut = tm.copy()
    fut.loc[fut.team_match_no > 25, "gd"] = -9.0
    p2, _ = cusum.run_cusum(fut, base, h=4.17, k=0.5)
    keep = ["c_plus", "c_minus", "alarm"]
    a = p1[p1.team_match_no <= 25][keep].reset_index(drop=True)
    b = p2[p2.team_match_no <= 25][keep].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_manager_comparison_counts_a_coinciding_change():
    events = pd.DataFrame({"season_id": ["2001-02"], "team": ["A"], "vacancy_date": [pd.Timestamp("2001-12-01")],
                           "in_season": [True], "permanent_departure": [True],
                           "event_match_no": pd.array([20], dtype="Int64")})
    alarms = pd.DataFrame({"season_id": ["2001-02"], "team": ["A"], "alarm": ["down"], "change_match_no": [18]})
    base = pd.DataFrame({"season_id": ["2001-02"], "team": ["A"], "monitor_from": [1]})
    out, info = cusum.compare_with_managers(events, alarms, base, cusum.Params(n_perm=2000))
    assert out.coincides.tolist() == [True] and out.down_before.tolist() == [True]
    assert info["null_mean_share"] == pytest.approx(7 / 38, abs=0.03)     # 7 of 38 positions within +/-3 of 18


def test_alarms_marked_when_they_coincide_with_a_departure():
    alarms = pd.DataFrame({"season_id": ["2001-02"] * 2 + ["2002-03"], "team": ["A", "A", "A"],
                           "alarm": ["down", "up", "down"], "change_match_no": [18, 30, 18]})
    cmp = pd.DataFrame({"season_id": ["2001-02"], "team": ["A"], "event_match_no": [20]})
    out = cusum.mark_manager_changes(alarms, cmp, window=3)
    assert out.near_manager_change.tolist() == [True, False, False]       # 30 is 10 away; 2002-03 has no departure
    assert out.manager_event_match_no.tolist()[0] == 20 and out.manager_event_match_no.isna().tolist()[1:] == [True, True]
    assert cusum.mark_manager_changes(alarms.iloc[:0], cmp, 3).columns[-1] == "near_manager_change"
