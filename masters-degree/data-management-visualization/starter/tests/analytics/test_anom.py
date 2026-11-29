import numpy as np
import pandas as pd
import pytest

from pipelines.analytics import anom


# --- tier 1: hand-calculated -------------------------------------------------------------------
def test_standardise_by_hand():
    t = pd.DataFrame({"match_id": range(6), "season_id": ["s1"] * 4 + ["s2"] * 2,
                      "referee": ["A", "A", "B", "B", "A", "B"], "yellow": [4.0, 2, 2, 0, 5, 3]})
    # season means: s1 = 2, s2 = 4. A: O = 4+2+5 = 11, E = 2+2+4 = 8. B: O = 2+0+3 = 5, E = 2+2+4 = 8
    g = anom.standardise(t, "yellow").set_index("referee")
    assert g.loc["A", ["observed", "expected"]].tolist() == [11, 8]
    assert g.loc["B", "ratio"] == pytest.approx(5 / 8)
    assert g.expected.sum() == t.yellow.sum()                 # league centre is exactly 1


def test_sidak_h():
    assert anom.sidak_h(1, 0.05) == pytest.approx(1.959964, abs=1e-6)
    assert anom.sidak_h(20, 0.05) == pytest.approx(3.0160, abs=1e-3)


# --- tier 2: simulation with a known answer ----------------------------------------------------
def _league(rng, n_ref=20, n_per=60, rate=3.2, boost=None, nb_phi=None):
    rows = []
    for r in range(n_ref):
        lam = rate * (boost if (boost and r == 0) else 1.0)
        if nb_phi:
            k = lam / (nb_phi - 1)
            y = rng.negative_binomial(k, k / (k + lam), n_per)
        else:
            y = rng.poisson(lam, n_per)
        rows += [{"match_id": f"{r}-{i}", "season_id": f"s{i % 3}", "referee": f"R{r:02d}", "yellow": float(v)}
                 for i, v in enumerate(y)]
    return pd.DataFrame(rows)


def test_false_alarm_rate_close_to_alpha():
    rng = np.random.default_rng(3)
    p = anom.Params(n_sim=2000, min_matches=30)
    alarms = alarms_adj = 0
    leagues = 150
    for _ in range(leagues):
        chart, _ = anom.anom(_league(rng), "yellow", p)
        alarms += (chart.verdict_poisson != "within").any()
        alarms_adj += (chart.verdict_adjusted != "within").any()
    assert 0.01 <= alarms / leagues <= 0.10, alarms / leagues
    assert 0.01 <= alarms_adj / leagues <= 0.10, alarms_adj / leagues


def test_asymmetric_limits_for_small_counts():
    # red-card-like rates: E ~ 5 per referee. Normal limits go below 0; simulated ones do not, and are skewed
    rng = np.random.default_rng(6)
    chart, info = anom.anom(_league(rng, rate=0.08), "yellow", anom.Params(n_sim=4000))
    assert (chart.ldl_normal < 0).any()
    assert (chart.ldl_adjusted >= 0).all()
    assert ((chart.udl_adjusted - 1) > (1 - chart.ldl_adjusted)).all()     # longer tail upwards
    assert info["lenient_detectable"] < info["referees_on_chart"]          # O = 0 is too likely for some


def test_strict_referee_is_found():
    rng = np.random.default_rng(4)
    found = 0
    for _ in range(30):
        chart, _ = anom.anom(_league(rng, boost=1.4), "yellow", anom.Params(n_sim=2000))
        found += chart.set_index("referee").loc["R00", "verdict_adjusted"] == "strict"
    assert found >= 25


def test_dispersion_detects_extra_poisson_variation():
    rng = np.random.default_rng(5)
    assert anom.dispersion(_league(rng, n_per=200), "yellow") == pytest.approx(1.0, abs=0.08)
    assert anom.dispersion(_league(rng, n_per=200, nb_phi=1.6), "yellow") == pytest.approx(1.6, abs=0.15)


def test_min_matches_filter(mini_fact):
    chart, info = anom.run(mini_fact, anom.Params(n_sim=500, min_matches=5))
    assert set(chart.matches) >= {8} and (chart.matches >= 5).all()
