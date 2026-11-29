"""BQ-1 · Which matches are statistically unusual on several dimensions at once?

    python -m pipelines.analytics.outliers

Method (parameters in Params, locked in README.md before looking at results):
1. Per-match totals (both teams): goals, shots on target, fouls, cards (yellow + red); + xG total (variant B).
2. Robust z within each season: z = (x - median) / (1.4826 * MAD). Season-wise because fouls and cards fall
   over the 26 seasons; median/MAD because counts are skewed and the outliers we hunt would inflate mean/SD.
3. Robust covariance of the z vectors with MCD (Minimum Covariance Determinant, Rousseeuw & Van Driessen 1999):
   squared robust Mahalanobis distance d2 ~ chi2(p) for a typical match.
4. p = P(chi2_p > d2); Benjamini-Hochberg at q = 0.05 over all matches of the variant -> flagged.
   The p-values are approximate: on count data d2 has a heavier tail than chi2 (summary column
   share_d2_above_chi2_q99 shows by how much), so BH does not hold the FDR at q exactly. Flags are candidates.
5. Axis count: number of dimensions with |z| >= 2. Flagged + >= 3 axes = "multi-axis", the matches BQ-1 asks for.
Variant A: 4 dims, 26 seasons (2000-01..2025-26). Variant B: 5 dims with xG, only on the seasons whose xG
passes DQ-301 (plausible and complete). On the Zenodo file no season passes, so variant B has 0 matches.
Compute functions are pure (DataFrame in, DataFrame out). dbt cannot do MCD: this stays a Python asset
(Dagster `gold_match_outliers`) reading silver.fact_match.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import stats

from pipelines.common import io, paths
from pipelines.reporting.style import GRAY, ORANGE
from pipelines.transform import quality

DIMS_A = ["goals", "sot", "fouls", "cards"]
DIMS_B = DIMS_A + ["xg"]


@dataclass(frozen=True)
class Params:
    fdr_q: float = 0.05           # Benjamini-Hochberg false discovery rate
    axis_z: float = 2.0           # |robust z| at or above this counts as extreme on that axis
    multi_axis_min: int = 3       # "multi-axis" = extreme on at least this many axes
    mcd_starts: int = 200         # random (p+1)-subsets for the MCD search
    mcd_reweight_q: float = 0.975 # one-step reweighting cut-off (chi2 quantile)
    seed: int = 20260101


def match_totals(fact: pd.DataFrame) -> pd.DataFrame:
    t = fact[["match_id", "season_id", "match_date", "home_team", "away_team", "home_goals", "away_goals"]].copy()
    t["goals"] = fact.home_goals + fact.away_goals
    t["sot"] = fact.home_sot + fact.away_sot
    t["fouls"] = fact.home_fouls + fact.away_fouls
    t["cards"] = fact.home_yellow + fact.away_yellow + fact.home_red + fact.away_red
    t["xg"] = fact.xg_home + fact.xg_away
    for c in ("goals", "sot", "fouls", "cards", "xg"):
        t[c] = t[c].astype("float64")
    return t


def robust_z(x: pd.Series) -> pd.Series:
    """(x - median) / (1.4826 MAD); falls back to IQR/1.349, then SD, when MAD is 0."""
    med = x.median()
    scale = 1.4826 * (x - med).abs().median()
    if not scale > 0:
        scale = (x.quantile(0.75) - x.quantile(0.25)) / 1.349
    if not scale > 0:
        scale = x.std(ddof=1)
    return (x - med) / scale


def season_robust_z(tot: pd.DataFrame, dims: list[str]) -> pd.DataFrame:
    z = tot.groupby("season_id")[dims].transform(robust_z)
    return z.add_prefix("z_")


def _cov_det(X: np.ndarray, idx: np.ndarray):
    mu = X[idx].mean(axis=0)
    S = np.cov(X[idx], rowvar=False)
    return mu, S, np.linalg.det(S)


def _mahal2(X: np.ndarray, mu: np.ndarray, S: np.ndarray) -> np.ndarray:
    D = X - mu
    return np.einsum("ij,jk,ik->i", D, np.linalg.pinv(S), D)


def mcd(X: np.ndarray, starts: int = 200, reweight_q: float = 0.975, seed: int = 0) -> tuple[np.ndarray, np.ndarray]:
    """FAST-MCD (simplified): random (p+1) starts, C-steps to convergence, best determinant,
    consistency factor, one reweighting step. Returns (location, scatter)."""
    n, p = X.shape
    h = (n + p + 1) // 2
    rng = np.random.default_rng(seed)
    best = (np.inf, None, None)
    for _ in range(starts):
        idx = rng.choice(n, p + 1, replace=False)
        mu, S, det = _cov_det(X, idx)
        if det <= 0:
            continue
        prev = np.inf
        for _ in range(100):                                    # C-steps: det of the h-subset never increases
            d2 = _mahal2(X, mu, S)
            new = np.argsort(d2, kind="stable")[:h]
            mu, S, det = _cov_det(X, new)
            if det >= prev * (1 - 1e-10):
                break
            prev = det
        if 0 < det < best[0]:
            best = (det, mu, S)
    _, mu, S = best
    d2 = _mahal2(X, mu, S)
    S = S * np.median(d2) / stats.chi2.ppf(0.5, p)              # consistency at the normal model
    keep = _mahal2(X, mu, S) <= stats.chi2.ppf(reweight_q, p)   # reweighting step
    mu, S = X[keep].mean(axis=0), np.cov(X[keep], rowvar=False)
    d2 = _mahal2(X, mu, S)
    S = S * np.median(d2) / stats.chi2.ppf(0.5, p)
    return mu, S


def benjamini_hochberg(p: np.ndarray, q: float) -> np.ndarray:
    """Boolean mask of rejected hypotheses (BH step-up)."""
    p = np.asarray(p, dtype=float)
    m = len(p)
    order = np.argsort(p, kind="stable")
    ok = p[order] <= q * np.arange(1, m + 1) / m
    k = np.max(np.nonzero(ok)[0]) + 1 if ok.any() else 0
    out = np.zeros(m, dtype=bool)
    out[order[:k]] = True
    return out


def detect(tot: pd.DataFrame, dims: list[str], params: Params = Params()) -> pd.DataFrame:
    """tot: output of match_totals restricted to rows with all dims present."""
    z = season_robust_z(tot, dims)
    X = z.to_numpy(float)
    mu, S = mcd(X, params.mcd_starts, params.mcd_reweight_q, params.seed)
    d2 = _mahal2(X, mu, S)
    out = pd.concat([tot.reset_index(drop=True), z.reset_index(drop=True)], axis=1)
    out["d2"] = d2
    out["p_value"] = stats.chi2.sf(d2, len(dims))
    out["flagged"] = benjamini_hochberg(out.p_value.to_numpy(), params.fdr_q)
    zc = out[[f"z_{d}" for d in dims]]
    out["axes_extreme"] = (zc.abs() >= params.axis_z).sum(axis=1)
    out["axes_high"] = (zc >= params.axis_z).sum(axis=1)
    out["extreme_dims"] = zc.apply(lambda r: ",".join(d for d in dims if abs(r[f"z_{d}"]) >= params.axis_z), axis=1)
    out["pattern"] = np.select(
        [~out.flagged, out.axes_extreme >= params.multi_axis_min, out.axes_extreme == 2, out.axes_extreme == 1],
        ["not_flagged", "multi_axis", "two_axis", "single_axis"], "joint_only")
    return out.sort_values("d2", ascending=False).reset_index(drop=True)


def summarize(res: pd.DataFrame, variant: str) -> pd.DataFrame:
    if res.empty:
        return pd.DataFrame([{"variant": variant, "matches": 0, "seasons": 0, "flagged": 0, "multi_axis": 0,
                              "two_axis": 0, "single_axis": 0, "joint_only": 0, "multi_axis_all_high": 0,
                              "d2_threshold": np.nan, "share_d2_above_chi2_q99": np.nan}])
    c = res.pattern.value_counts()
    return pd.DataFrame([{
        "variant": variant, "matches": len(res), "seasons": res.season_id.nunique(),
        "flagged": int(res.flagged.sum()),
        **{k: int(c.get(k, 0)) for k in ("multi_axis", "two_axis", "single_axis", "joint_only")},
        "multi_axis_all_high": int(((res.pattern == "multi_axis") & (res.axes_high >= 3)).sum()),
        "d2_threshold": float(res.loc[res.flagged, "d2"].min()) if res.flagged.any() else np.nan,
        # calibration: under chi2(p), 1 % of matches should exceed the 0.99 quantile
        "share_d2_above_chi2_q99": float((res.d2 > stats.chi2.ppf(0.99, res.filter(like="z_").shape[1])).mean()),
    }])


def run(fact: pd.DataFrame, params: Params = Params()) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    tot = match_totals(fact)
    a = detect(tot.dropna(subset=DIMS_A), DIMS_A, params).assign(variant="A_no_xg")
    usable = quality.xg_usable_seasons(quality.xg_season_check(fact))      # DQ-301: column-level quarantine
    modern = tot[tot.season_id.isin(usable)].dropna(subset=DIMS_B)
    if len(modern) > len(DIMS_B) + 1:
        b = detect(modern, DIMS_B, params).assign(variant="B_with_xg")
    else:                                                                 # no season with valid xG: B is skipped
        b = pd.DataFrame(columns=list(a.columns) + ["z_xg"]).assign(variant="B_with_xg")
    return a, b, pd.concat([summarize(a, "A_no_xg"), summarize(b, "B_with_xg")], ignore_index=True)

# ---------------------------------------------------------------- figures
# Registered in BQS (`figures="figures"`); pipelines/reporting/figures.py draws each {png name: draw(ax)} it returns.


def draw_outliers(a: pd.DataFrame, ax) -> None:
    seasons = sorted(a.season_id.unique())
    x = a.season_id.map({s: i for i, s in enumerate(seasons)}) + np.random.default_rng(0).uniform(-0.3, 0.3, len(a))
    ax.scatter(x[~a.flagged], a.d2[~a.flagged], s=6, color=GRAY, alpha=0.4, linewidths=0, label="not flagged")
    ax.scatter(x[a.flagged], a.d2[a.flagged], s=24, color=ORANGE, label="flagged (BH q = 0.05)")
    ax.axhline(a.loc[a.flagged, "d2"].min(), color=ORANGE, lw=1, ls="--")
    ax.set_xticks(range(0, len(seasons), 5), [seasons[i] for i in range(0, len(seasons), 5)])
    ax.set_ylabel("robust Mahalanobis d²")
    ax.set_title("BQ-1 · match outliers, 4 dims (goals, SOT, fouls, cards)", loc="left")
    ax.legend(frameon=False, loc="upper left")


def figures(fact: pd.DataFrame) -> dict:
    return {"bq1_outliers.png": lambda ax: draw_outliers(io.read("gold", "bq1_outliers_a"), ax)}


def main(argv: list[str] | None = None):
    fact = io.read("silver", "fact_match")
    a, b, summary = run(fact)
    xg = quality.xg_season_check(fact)                   # DQ-301 per season: which seasons variant B may use
    io.write(a, "gold", "bq1_outliers_a")
    io.write(b, "gold", "bq1_outliers_b")
    io.write(summary, "gold", "bq1_summary")
    io.write(xg, "gold", "dq_xg_seasons")
    out = paths.results()
    summary.to_csv(out / "bq1_summary.csv", index=False)
    xg.to_csv(out / "xg_season_check.csv", index=False)
    for v, df in (("a", a), ("b", b)):
        df[df.flagged.astype(bool)].to_csv(out / f"bq1_flagged_{v}.csv", index=False)
    print(summary.to_string(index=False))
    print("params:", asdict(Params()))
    return a, b, summary


if __name__ == "__main__":
    main(sys.argv[1:])
