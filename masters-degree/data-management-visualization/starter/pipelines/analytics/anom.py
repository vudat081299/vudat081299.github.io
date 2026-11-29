"""BQ-2 · Do individual referees show card rates that differ from the league average? (ANOM for rates)

    python -m pipelines.analytics.anom

Method (Params locked in README.md, "Locked analysis plan"):
- Two eras analysed separately: pre-VAR 2000-01..2018-19 and VAR 2019-20..2025-26.
- Metric: yellow cards per match (both teams); red cards per match as a second, low-count metric.
- Season drift removed by indirect standardisation: a referee's expected count E_i is the sum, over his
  matches, of the league mean of that season. Ratio R_i = O_i / E_i; league centre = sum O / sum E = 1.
- Referees with fewer than min_matches matches in the era are not plotted (too little information).
- Decision limits for unequal sample sizes: 1 +/- h * sqrt(phi / E_i) * sqrt(1 - E_i / E_total).
  h by simulation of the max |standardised deviation| under H0 (exact for Poisson counts and the actual E_i);
  the Sidak approximation h = z(1 - (1 - (1 - alpha)^(1/k)) / 2) is reported next to it.
- Overdispersion: phi = Pearson chi2 / df of a season x referee multiplicative fit over all matches.
  Poisson limits (phi = 1) and phi-adjusted limits (negative-binomial simulation) are both reported;
  the adjusted limits decide "strict" / "lenient".
Reference: Nelson, Wludyka & Copeland (2005), The Analysis of Means, SIAM, ch. 4 (ANOM for count data).
Dagster later: asset `gold_referee_anom`; the per-match counts can come from a dbt model.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import stats

from pipelines.common import io, paths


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


def simulate_h(expected: np.ndarray, e_total: float, phi: float, alpha: float, n_sim: int, seed: int) -> float:
    """1 - alpha quantile of max_i |R_i - centre| / se_i under H0. The referees not on the chart are pooled
    in one extra 'rest' group so the centre is re-estimated in every simulated league, as in the data."""
    rng = np.random.default_rng(seed)
    rest = e_total - expected.sum()
    e_all = np.append(expected, rest) if rest > 1e-9 else np.append(expected, 0.0)

    def draw(mean):
        out = np.zeros((n_sim, len(mean)))
        pos = mean > 0
        if phi <= 1.0:
            out[:, pos] = rng.poisson(mean[pos], size=(n_sim, pos.sum()))
        else:
            r = mean[pos] / (phi - 1.0)              # NB with var = phi * mean
            out[:, pos] = rng.negative_binomial(r, r / (r + mean[pos]), size=(n_sim, pos.sum()))
        return out

    o = draw(e_all)
    centre = o.sum(axis=1, keepdims=True) / e_total
    se = np.sqrt(phi / expected) * np.sqrt(1 - expected / e_total)
    z = (o[:, :-1] / expected - centre) / se
    return float(np.quantile(np.abs(z).max(axis=1), 1 - alpha))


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
    elig["ldl_adjusted"] = 1 - h_adj * np.sqrt(max(phi, 1.0) / e) * shrink
    elig["udl_adjusted"] = 1 + h_adj * np.sqrt(max(phi, 1.0) / e) * shrink
    for kind in ("poisson", "adjusted"):
        elig[f"verdict_{kind}"] = np.select([elig.ratio > elig[f"udl_{kind}"], elig.ratio < elig[f"ldl_{kind}"]],
                                            ["strict", "lenient"], "within")
    info = {"metric": metric, "referees_total": len(ref), "referees_on_chart": k,
            "matches_on_chart": int(elig.matches.sum()), "matches_total": int(ref.matches.sum()),
            "league_rate_per_match": float(t[metric].mean()), "phi": phi,
            "h_poisson_sim": h_pois, "h_adjusted_sim": h_adj, "h_sidak": sidak_h(k, params.alpha),
            **{f"{v}_{kind}": int((elig[f"verdict_{kind}"] == v).sum())
               for kind in ("poisson", "adjusted") for v in ("strict", "lenient")}}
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
