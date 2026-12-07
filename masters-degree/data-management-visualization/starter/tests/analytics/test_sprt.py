import numpy as np
import pandas as pd
import pytest

from pipelines.analytics import sprt


# --- tier 1: hand-calculated -------------------------------------------------------------------
def test_bounds_by_hand():
    lo, hi = sprt.bounds(0.05, 0.10)
    assert lo == pytest.approx(np.log(0.10 / 0.95)) == pytest.approx(-2.2513, abs=1e-4)
    assert hi == pytest.approx(np.log(18)) == pytest.approx(2.8904, abs=1e-4)


def test_llr_steps_by_hand():
    s = sprt.llr_steps(np.array([1, 0]), 0.5, 0.6)
    assert s[0] == pytest.approx(np.log(1.2)) and s[1] == pytest.approx(np.log(0.8))


def test_stops_at_first_crossing():
    # p1 = 0.6: each home win adds 0.1823; 16 home wins in a row -> 2.917 > 2.890 at the 16th
    r = sprt.sprt(np.ones(30, dtype=int), 0.5, 0.6, 0.05, 0.10)
    assert r["decision"] == "H1" and r["n_decisive"] == 16


def test_wald_oc_at_the_two_hypotheses():
    oc0, _ = sprt.wald_oc_asn(0.5, 0.5, 0.62, 0.05, 0.10)
    oc1, _ = sprt.wald_oc_asn(0.62, 0.5, 0.62, 0.05, 0.10)
    assert oc0 == pytest.approx(0.95, abs=1e-6) and oc1 == pytest.approx(0.10, abs=1e-6)


def test_home_table_by_hand():
    f = pd.DataFrame({"season_id": ["s"] * 4, "result": ["H", "H", "D", "A"],
                      "home_goals": [2, 1, 0, 0], "away_goals": [0, 0, 0, 1]})
    t = sprt.home_table(f).iloc[0]
    assert (t.home_wins, t.draws, t.away_wins) == (2, 1, 1)
    assert t.p_home_given_decisive == pytest.approx(2 / 3)


# --- tier 2: simulation with a known answer ----------------------------------------------------
def test_error_rates_by_simulation():
    acc0_at_p0, _, _ = sprt.simulate_oc_asn(0.5, 0.5, 0.62, 0.05, 0.10, 20000, seed=1)
    acc0_at_p1, _, _ = sprt.simulate_oc_asn(0.62, 0.5, 0.62, 0.05, 0.10, 20000, seed=2)
    assert 1 - acc0_at_p0 <= 0.05 / 0.9 + 0.005          # Wald: real alpha <= alpha / (1 - beta)
    assert acc0_at_p1 <= 0.10 / 0.95 + 0.005             # real beta <= beta / (1 - alpha)


def test_simulated_asn_is_a_bit_above_wald():
    _, asn_w = sprt.wald_oc_asn(0.5, 0.5, 0.62, 0.05, 0.10)
    _, asn_s, _ = sprt.simulate_oc_asn(0.5, 0.5, 0.62, 0.05, 0.10, 20000, seed=3)
    assert asn_w < asn_s < 1.15 * asn_w                  # Wald ignores the overshoot at the boundary


def test_result_does_not_depend_on_order_or_kickoff_time_inside_a_date():
    # one look per match date: the file's Time is wrong from 2019-20 (docs/dq-issues.md), so neither the row
    # order nor the kickoff time of the matches of one day may move the stop point
    rng = np.random.default_rng(4)
    n = 300
    day = pd.to_datetime("2020-09-12") + pd.to_timedelta(np.repeat(np.arange(n // 5), 5), unit="D")
    slot = pd.to_timedelta(np.tile([12.5, 15, 15, 17.5, 20], n // 5), unit="h")
    m = pd.DataFrame({"match_id": range(n), "kickoff_ts": (day + slot).tz_localize("UTC"), "match_date": day,
                      "result": rng.choice(["H", "D", "A"], size=n, p=[0.40, 0.25, 0.35])})
    a = sprt.run_sequence(m, 0.62)
    b = sprt.run_sequence(m.sample(frac=1, random_state=5), 0.62)
    c = sprt.run_sequence(m.assign(kickoff_ts=m.kickoff_ts.sample(frac=1, random_state=6).to_numpy()), 0.62)
    assert repr(a) == repr(b) == repr(c)


def test_p1_does_not_peek_at_the_tested_seasons(mini_fact):
    # anti-leakage: p1 is fixed from p1_from..p1_to; results of later seasons (the ones tested) cannot move it
    p = sprt.Params(p1_from="2019-20", p1_to="2019-20")
    p1 = sprt.estimate_p1(mini_fact, p)
    mutated = mini_fact.copy()
    later = mutated.season_id > p.p1_to
    mutated.loc[later, "result"] = "H"
    assert sprt.estimate_p1(mutated, p) == p1
    mutated.loc[~later, "result"] = "A"                  # the estimation window itself must move it
    assert sprt.estimate_p1(mutated, p) != p1


def test_mini_fixture_runs(mini_fact):
    table, runs, oc, info = sprt.run(mini_fact, sprt.Params(n_sim=500, p1_from="2019-20", p1_to="2019-20"))
    assert len(table) == 2 and runs.decision.isin(["H0", "H1", "none"]).all()
    assert info["p1"] == pytest.approx(5 / 8)            # 2019-20 fixture: 5 home wins, 3 away wins
