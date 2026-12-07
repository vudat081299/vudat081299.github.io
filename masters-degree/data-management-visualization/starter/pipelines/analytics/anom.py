"""BQ-2 · Do individual referees show card rates that differ from the league average? (ANOM for rates)

    python -m pipelines.analytics.anom

Method (Params locked in README.md, "Locked analysis plan"):
- Two eras analysed separately: pre-VAR 2000-01..2018-19 and VAR 2019-20..2025-26.
- Metric: yellow cards per match (both teams); red cards per match as a second, low-count metric.
- Season drift removed by indirect standardisation: a referee's expected count E_i is the sum, over his
  matches, of the league mean of that season. Ratio R_i = O_i / E_i; league centre = sum O / sum E = 1.
- Referees with fewer than min_matches matches in the era are not plotted (too little information).
- Symmetric limits (normal approximation, the textbook form): 1 +/- h * sqrt(phi / E_i) * sqrt(1 - E_i / E_total),
  h by simulation of the max |standardised deviation| under H0; the Sidak value
  h = z(1 - (1 - (1 - alpha)^(1/k)) / 2) is reported next to it. Columns *_poisson (phi = 1), *_normal.
- Deciding limits (*_adjusted): asymmetric, simulated quantiles of R_i - centre + 1 under H0 (negative
  binomial with var = phi * mean, centre re-estimated in every simulated league), with one per-referee tail
  a chosen so that P(any referee outside) = alpha. They never go below 0 and follow the skew of small counts.
  When P(O_i = 0) > a / 2 a referee cannot fall below his lower limit: "lenient" is undetectable for him
  (info column lenient_detectable counts the referees for whom it is). Red cards (E ~ 5-25): few or none.
- Overdispersion: phi = Pearson chi2 / df of a season x referee multiplicative fit over all matches.
Reference: Nelson, Wludyka & Copeland (2005), The Analysis of Means, SIAM, ch. 3, sec. 3.3 (Poisson data, unbalanced one-factor studies).
Dagster later: asset `gold_referee_anom`; the per-match counts can come from a dbt model.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import stats

from pipelines.common import io, paths
from pipelines.reporting.style import BLUE, GRAY, INK, ORANGE


@dataclass(frozen=True)
class Params:
    alpha: float = 0.05          # overall false-alarm probability for the whole chart (all referees)
    min_matches: int = 30        # about one full season of appointments for a regular referee
    n_sim: int = 20000           # simulations for h
    seed: int = 20260102


def card_table(fact: pd.DataFrame) -> pd.DataFrame:
    t = fact[["match_id", "season_id", "era", "referee"]].copy()
    t["yellow"] = (fact.home_yellow + fact.away_yellow).astype(float)
    t["red"] = (fact.home_red + fact.away_red).astype(float)
    return t


def standardise(t: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Per referee: n, observed O, expected E from season means, ratio O/E."""
    t = t.assign(season_rate=t.groupby("season_id")[metric].transform("mean"))
    g = t.groupby("referee").agg(matches=("match_id", "size"), observed=(metric, "sum"), expected=("season_rate", "sum"))
    g["ratio"] = g.observed / g.expected
    g["rate_per_match"] = g.observed / g.matches
    return g.reset_index()


def dispersion(t: pd.DataFrame, metric: str) -> float:
    """Pearson phi of the model mu = season_rate * referee_ratio (all referees, all matches of the era)."""
    sr = t.groupby("season_id")[metric].transform("mean")
    ref = standardise(t, metric).set_index("referee").ratio
    mu = sr * t.referee.map(ref)
    ok = mu > 0
    df = ok.sum() - t.season_id.nunique() - t.referee.nunique() + 1
    return float(((t.loc[ok, metric] - mu[ok]) ** 2 / mu[ok]).sum() / df)


def null_leagues(expected: np.ndarray, e_total: float, phi: float, n_sim: int, seed: int
                 ) -> tuple[np.ndarray, np.ndarray]:
    """(R: n_sim x k simulated O_i / E_i, centre: n_sim x 1) under H0. The referees not on the chart are pooled
    in one extra 'rest' group so the centre is re-estimated in every simulated league, as in the data."""
    rng = np.random.default_rng(seed)
    rest = e_total - expected.sum()
    mean = np.append(expected, rest) if rest > 1e-9 else np.append(expected, 0.0)
    o = np.zeros((n_sim, len(mean)))
    pos = mean > 0
    if phi <= 1.0:
        o[:, pos] = rng.poisson(mean[pos], size=(n_sim, pos.sum()))
    else:
        r = mean[pos] / (phi - 1.0)                  # NB with var = phi * mean
        o[:, pos] = rng.negative_binomial(r, r / (r + mean[pos]), size=(n_sim, pos.sum()))
    return o[:, :-1] / expected, o.sum(axis=1, keepdims=True) / e_total


def simulate_h(expected: np.ndarray, e_total: float, phi: float, alpha: float, n_sim: int, seed: int) -> float:
    """1 - alpha quantile of max_i |R_i - centre| / se_i under H0 (h of the symmetric limits)."""
    R, centre = null_leagues(expected, e_total, phi, n_sim, seed)
    se = np.sqrt(phi / expected) * np.sqrt(1 - expected / e_total)
    return float(np.quantile(np.abs((R - centre) / se).max(axis=1), 1 - alpha))


def simulate_limits(expected: np.ndarray, e_total: float, phi: float, alpha: float, n_sim: int, seed: int
                    ) -> tuple[np.ndarray, np.ndarray, float]:
    """Asymmetric limits (ldl_i, udl_i, a): per-referee a/2 and 1 - a/2 quantiles of R_i - centre + 1 under H0,
    with a found by bisection so that the share of simulated leagues with any referee outside is <= alpha.
    A ratio is outside when it is strictly below ldl_i or strictly above udl_i."""
    R, centre = null_leagues(expected, e_total, phi, n_sim, seed)
    S = np.sort(R - centre + 1, axis=0)
    n = len(S)

    def limits(a):
        lo = S[int(np.floor(a / 2 * (n - 1)))]
        hi = S[int(np.ceil((1 - a / 2) * (n - 1)))]
        return lo, hi

    def fwer(a):
        lo, hi = limits(a)
        X = R - centre + 1
        return float(((X < lo) | (X > hi)).any(axis=1).mean())

    a_lo, a_hi = 0.0, alpha
    for _ in range(30):
        mid = (a_lo + a_hi) / 2
        a_lo, a_hi = (mid, a_hi) if fwer(mid) <= alpha else (a_lo, mid)
    lo, hi = limits(a_lo)
    return np.maximum(lo, 0.0), hi, a_lo           # O_i / E_i >= 0: a limit below 0 decides nothing


def p_zero(expected: np.ndarray, phi: float) -> np.ndarray:
    """P(O_i = 0) under H0: Poisson when phi <= 1, else negative binomial with var = phi * mean."""
    if phi <= 1.0:
        return np.exp(-expected)
    r = expected / (phi - 1.0)
    return (r / (r + expected)) ** r


def sidak_h(k: int, alpha: float) -> float:
    return float(stats.norm.ppf(1 - (1 - (1 - alpha) ** (1 / k)) / 2))


def anom(t: pd.DataFrame, metric: str, params: Params = Params()) -> tuple[pd.DataFrame, dict]:
    """t: card_table rows of ONE era. Returns (chart rows for eligible referees, chart parameters)."""
    ref = standardise(t, metric)
    e_total = ref.expected.sum()
    elig = ref[ref.matches >= params.min_matches].copy()
    phi = dispersion(t, metric)
    k = len(elig)
    e = elig.expected.to_numpy()
    h_pois = simulate_h(e, e_total, 1.0, params.alpha, params.n_sim, params.seed)
    h_adj = simulate_h(e, e_total, max(phi, 1.0), params.alpha, params.n_sim, params.seed + 1)
    shrink = np.sqrt(1 - e / e_total)
    elig["ldl_poisson"] = 1 - h_pois * np.sqrt(1 / e) * shrink
    elig["udl_poisson"] = 1 + h_pois * np.sqrt(1 / e) * shrink
    elig["ldl_normal"] = 1 - h_adj * np.sqrt(max(phi, 1.0) / e) * shrink
    elig["udl_normal"] = 1 + h_adj * np.sqrt(max(phi, 1.0) / e) * shrink
    lo, hi, a_each = simulate_limits(e, e_total, max(phi, 1.0), params.alpha, params.n_sim, params.seed + 2)
    elig["ldl_adjusted"], elig["udl_adjusted"] = lo, hi
    elig["lenient_detectable"] = p_zero(e, max(phi, 1.0)) <= a_each / 2
    kinds = ("poisson", "normal", "adjusted")
    for kind in kinds:
        elig[f"verdict_{kind}"] = np.select([elig.ratio > elig[f"udl_{kind}"], elig.ratio < elig[f"ldl_{kind}"]],
                                            ["strict", "lenient"], "within")
    info = {"metric": metric, "referees_total": len(ref), "referees_on_chart": k,
            "matches_on_chart": int(elig.matches.sum()), "matches_total": int(ref.matches.sum()),
            "league_rate_per_match": float(t[metric].mean()), "phi": phi,
            "h_poisson_sim": h_pois, "h_adjusted_sim": h_adj, "h_sidak": sidak_h(k, params.alpha),
            "alpha_each": a_each, "lenient_detectable": int(elig.lenient_detectable.sum()),
            "normal_ldl_below_0": int((elig.ldl_normal < 0).sum()),
            **{f"{v}_{kind}": int((elig[f"verdict_{kind}"] == v).sum())
               for kind in kinds for v in ("strict", "lenient")}}
    return elig.sort_values("ratio", ascending=False).reset_index(drop=True), info


def run(fact: pd.DataFrame, params: Params = Params()) -> tuple[pd.DataFrame, pd.DataFrame]:
    t = card_table(fact)
    charts, infos = [], []
    for era in ("pre_var", "var"):
        if not (t.era == era).any():
            continue
        for metric in ("yellow", "red"):
            chart, info = anom(t[t.era == era], metric, params)
            charts.append(chart.assign(era=era, metric=metric))
            infos.append({"era": era, **info})
    return pd.concat(charts, ignore_index=True), pd.DataFrame(infos)

# ---------------------------------------------------------------- figures
# Registered in BQS (`figures="figures"`); pipelines/reporting/figures.py draws each {png name: draw(ax)} it returns.


def draw_anom(chart: pd.DataFrame, era: str, ax) -> None:
    c = chart[(chart.era == era) & (chart.metric == "yellow")].sort_values("expected").reset_index(drop=True)
    x = np.arange(len(c))
    ax.step(x, c.udl_adjusted, where="mid", color=GRAY, lw=1)
    ax.step(x, c.ldl_adjusted, where="mid", color=GRAY, lw=1)
    ax.axhline(1, color=INK, lw=1)
    col = np.where(c.verdict_adjusted == "strict", ORANGE, np.where(c.verdict_adjusted == "lenient", BLUE, GRAY))
    ax.scatter(x, c.ratio, s=28, color=col, zorder=3)
    for i, r in c[c.verdict_adjusted != "within"].iterrows():
        ax.annotate(f"{r.verdict_adjusted}", (i, r.ratio), xytext=(4, 0), textcoords="offset points", fontsize=8)
    ax.set_xticks([])
    ax.set_xlabel("referees, ordered by expected cards (more matches →)")
    ax.set_ylabel("observed / expected yellows")
    ax.set_title(f"BQ-2 · ANOM yellow cards, era {era}", loc="left")


def figures(fact: pd.DataFrame) -> dict:
    return {"bq2_anom_pre_var.png": lambda ax: draw_anom(io.read("gold", "bq2_referee_anom"), "pre_var", ax),
            "bq2_anom_var.png": lambda ax: draw_anom(io.read("gold", "bq2_referee_anom"), "var", ax)}


def main(argv: list[str] | None = None):
    chart, info = run(io.read("silver", "fact_match"))
    io.write(chart, "gold", "bq2_referee_anom")
    io.write(info, "gold", "bq2_summary")
    chart.to_csv(paths.results() / "bq2_referee_anom.csv", index=False)
    info.to_csv(paths.results() / "bq2_summary.csv", index=False)
    print(info.to_string(index=False))
    print("params:", asdict(Params()))
    return chart, info


if __name__ == "__main__":
    main(sys.argv[1:])
