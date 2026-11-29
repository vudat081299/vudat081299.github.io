import numpy as np
import pandas as pd
import pytest

from pipelines.analytics import outliers as o


# --- tier 1: hand-calculated -------------------------------------------------------------------
def test_robust_z_by_hand():
    z = o.robust_z(pd.Series([1.0, 2, 3, 4, 100]))
    # median 3, |x - 3| = 2,1,0,1,97 -> MAD 1 -> scale 1.4826
    assert z.iloc[4] == pytest.approx(97 / 1.4826)
    assert z.iloc[2] == 0


def test_robust_z_falls_back_when_mad_is_zero():
    z = o.robust_z(pd.Series([0.0] * 8 + [1, 3]))
    assert np.isfinite(z).all()


def test_benjamini_hochberg_by_hand():
    # sorted p .01 .03 .04 .20 vs q*i/m = .0125 .025 .0375 .05 -> only the first passes
    assert o.benjamini_hochberg(np.array([0.01, 0.04, 0.03, 0.2]), 0.05).tolist() == [True, False, False, False]
    # step-up: .045 <= .05 makes all four rejected even though .04 > .0375
    assert o.benjamini_hochberg(np.array([0.01, 0.02, 0.04, 0.045]), 0.05).all()


def test_mahalanobis_with_identity_is_sum_of_squares():
    X = np.array([[1.0, 2.0], [0.0, 3.0]])
    assert o._mahal2(X, np.zeros(2), np.eye(2)).tolist() == [5.0, 9.0]


# --- tier 2: simulation with a known answer ----------------------------------------------------
def _league(n, rng):
    cov = np.array([[1, .6, .1, .1], [.6, 1, .1, .1], [.1, .1, 1, .5], [.1, .1, .5, 1]])
    X = rng.multivariate_normal(np.zeros(4), cov, size=n)
    return pd.DataFrame(X * [1.5, 2.5, 4.0, 1.5] + [2.7, 8.0, 22.0, 3.5], columns=o.DIMS_A) \
        .assign(season_id="2000-01"), cov


def test_mcd_recovers_correlation_despite_contamination():
    rng = np.random.default_rng(1)
    df, cov = _league(3000, rng)
    df.loc[:149, "goals"] += 12                                # 5 % gross contamination
    z = o.season_robust_z(df, o.DIMS_A).to_numpy()
    _, S = o.mcd(z, starts=100, seed=0)
    d = np.sqrt(np.diag(S))
    corr = S / np.outer(d, d)
    assert corr[0, 1] == pytest.approx(0.6, abs=0.06)
    assert corr[2, 3] == pytest.approx(0.5, abs=0.06)


def test_planted_multi_axis_matches_are_found_and_null_is_quiet():
    rng = np.random.default_rng(2)
    df, _ = _league(3000, rng)
    df["match_id"] = range(len(df))
    planted = [10, 20, 30, 40, 50]
    df.loc[planted, ["goals", "fouls", "cards"]] += [6 * 1.5, 6 * 4.0, 6 * 1.5]     # +6 SD on three axes
    res = o.detect(df, o.DIMS_A, o.Params(mcd_starts=100))
    flagged = set(res[res.flagged].match_id)
    assert set(planted) <= flagged
    assert (res[res.match_id.isin(planted)].pattern == "multi_axis").all()
    assert len(flagged - set(planted)) <= 3                    # BH at q = 0.05 keeps false finds rare


def test_variant_b_reads_only_the_seasons_dq301_allows(mini_fact, monkeypatch):
    # DQ-301 itself is tested in tests/transform/test_quality.py; here: B follows its verdict
    monkeypatch.setattr(o.quality, "xg_usable_seasons", lambda chk: ["2019-20", "2020-21"])
    _, b, summary = o.run(mini_fact, o.Params(mcd_starts=20))
    assert summary.matches.tolist() == [24, 24] and set(b.season_id) == {"2019-20", "2020-21"}


def test_variant_b_is_skipped_when_no_season_has_valid_xg(mini_fact):
    a, b, summary = o.run(mini_fact, o.Params(mcd_starts=20))   # fixture xG is unrelated to goals
    assert b.empty and summary.set_index("variant").loc["B_with_xg", "matches"] == 0
    assert len(a) == 24
