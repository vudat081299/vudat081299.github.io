"""BQ-4 · Is home advantage real, and did it fall to 50-50 without crowds? (Wald SPRT, Bernoulli)

    python -m pipelines.analytics.sprt

Correct framing: about a quarter of matches are draws, so P(home win) = 0.5 is NOT "no advantage".
No advantage means a home win is as likely as an away win. Use decisive matches only:
    y = 1 if the home team won, 0 if the away team won (draws skipped)
    p = P(home win | not a draw)
    H0: p = 0.5 (no home advantage)      H1: p = p1, the pre-COVID level
p1 is estimated from 2000-01..2018-19 (fixed before any test is run). alpha = 0.05, beta = 0.10.
Log-likelihood ratio summed over decisive matches; stop at ln((1 - beta) / alpha) -> accept H1 (advantage)
or at ln(beta / (1 - alpha)) -> accept H0 (50-50). A run that ends before a boundary = "no decision".
Matches of one date are one look: the boundary is checked after the whole date, so the result does not
depend on how the matches of a day are ordered. The file's kickoff Time cannot order them: from 2019-20 it
agrees with football-data.co.uk for only 10-24 % of matches per season (docs/dq-issues.md, WeekDay and Time).
Runs, each in date order: every season from its first match; the closed-doors period
(2020-06-17 .. 2021-05-16 without the capped windows); the whole restricted window as a sensitivity.
Operating characteristic (OC) and average sample number (ASN) by simulation, next to Wald's formulas.
Accepting H0 means "the data so far fit 0.5 better than p1", not "no home advantage": every run also
reports the full-run p_hat, a binomial test of it against 0.5, and OC(p_hat); summed over the seasons with
crowds, OC(p_hat) is the number of H0 verdicts expected from type II errors alone.
Dagster later: asset `gold_home_advantage_sprt`; the per-season W/D/L table is a plain dbt model.
"""
from __future__ import annotations

import sys
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy import optimize, stats

from pipelines.common import io, paths
from pipelines.reporting.style import BLUE, GRAY, INK, ORANGE


@dataclass(frozen=True)
class Params:
    p0: float = 0.5
    alpha: float = 0.05
    beta: float = 0.10
    p1_from: str = "2000-01"
    p1_to: str = "2018-19"       # last full season before VAR and COVID
    n_sim: int = 20000
    seed: int = 20260104


def bounds(alpha: float, beta: float) -> tuple[float, float]:
    """(lower, upper) on the log-likelihood-ratio scale."""
    return float(np.log(beta / (1 - alpha))), float(np.log((1 - beta) / alpha))


def llr_steps(y: np.ndarray, p0: float, p1: float) -> np.ndarray:
    return np.where(y == 1, np.log(p1 / p0), np.log((1 - p1) / (1 - p0)))


def sprt(y: np.ndarray, p0: float, p1: float, alpha: float, beta: float) -> dict:
    """Sequential test on a 0/1 sequence. n_decisive = observations used when a boundary was hit."""
    lo, hi = bounds(alpha, beta)
    llr = np.cumsum(llr_steps(np.asarray(y), p0, p1))
    cross = np.nonzero((llr >= hi) | (llr <= lo))[0]
    if len(cross):
        i = int(cross[0])
        return {"decision": "H1" if llr[i] >= hi else "H0", "n_decisive": i + 1, "llr_end": float(llr[i]),
                "llr_path": llr}
    return {"decision": "none", "n_decisive": len(llr), "llr_end": float(llr[-1]) if len(llr) else 0.0,
            "llr_path": llr}


def home_table(fact: pd.DataFrame) -> pd.DataFrame:
    g = fact.groupby("season_id").result.value_counts().unstack(fill_value=0)
    t = pd.DataFrame({"matches": g.sum(axis=1), "home_wins": g.get("H", 0), "draws": g.get("D", 0),
                      "away_wins": g.get("A", 0)})
    t["home_win_pct"] = t.home_wins / t.matches
    t["draw_pct"] = t.draws / t.matches
    t["away_win_pct"] = t.away_wins / t.matches
    t["p_home_given_decisive"] = t.home_wins / (t.home_wins + t.away_wins)
    gd = fact.home_goals.astype(float) - fact.away_goals.astype(float)
    t["mean_home_goal_diff"] = gd.groupby(fact.season_id).mean()
    return t.reset_index()


def estimate_p1(fact: pd.DataFrame, params: Params = Params()) -> float:
    f = fact[(fact.season_id >= params.p1_from) & (fact.season_id <= params.p1_to)]
    return float((f.result == "H").sum() / f.result.isin(["H", "A"]).sum())


def block_path(matches: pd.DataFrame, p1: float, p0: float = 0.5) -> pd.DataFrame:
    """LLR after each match date. The matches of one date have no trusted order between them, so the
    boundary is checked only after the whole date (a group-sequential look). This makes the stop point
    independent of how the matches of a day are sorted."""
    m = matches.assign(y=matches.result.map({"H": 1, "A": 0}))
    m["step"] = np.where(m.y == 1, np.log(p1 / p0), np.where(m.y == 0, np.log((1 - p1) / (1 - p0)), 0.0))
    g = m.groupby("match_date").agg(matches=("match_id", "size"), decisive=("y", "count"),
                                    step=("step", "sum")).sort_index()
    g["matches_cum"] = g.matches.cumsum()
    g["decisive_cum"] = g.decisive.cumsum()
    g["llr"] = g.step.cumsum()
    return g.reset_index()


def run_sequence(matches: pd.DataFrame, p1: float, params: Params = Params()) -> dict:
    lo, hi = bounds(params.alpha, params.beta)
    path = block_path(matches, p1, params.p0)
    y = matches.result[matches.result.isin(["H", "A"])].eq("H").astype(int)
    cross = path[(path.llr >= hi) | (path.llr <= lo)]
    out = {"matches": len(matches), "decisive": len(y), "home_wins": int(y.sum()),
           "p_hat": float(y.mean()) if len(y) else np.nan, "decision": "none", "stop_decisive_no": pd.NA,
           "stop_match_no": pd.NA, "stop_date": pd.NaT, "llr_end": float(path.llr.iloc[-1]) if len(path) else 0.0}
    if len(cross):
        s = cross.iloc[0]
        out.update(decision="H1" if s.llr >= hi else "H0", stop_decisive_no=int(s.decisive_cum),
                   stop_match_no=int(s.matches_cum), stop_date=s.match_date, llr_end=float(s.llr))
    return out


def wald_oc_asn(p: float, p0: float, p1: float, alpha: float, beta: float) -> tuple[float, float]:
    """Wald approximations: OC(p) = P(accept H0), ASN(p) = expected decisive matches to a decision."""
    a, b = np.log((1 - beta) / alpha), np.log(beta / (1 - alpha))
    u, v = np.log(p1 / p0), np.log((1 - p1) / (1 - p0))
    ez = p * u + (1 - p) * v
    f = lambda hh: p * (p1 / p0) ** hh + (1 - p) * ((1 - p1) / (1 - p0)) ** hh - 1    # noqa: E731
    if abs(ez) < 1e-12:
        oc = a / (a - b)
        asn = -a * b / (p * u * u + (1 - p) * v * v)
        return oc, asn
    hh = optimize.brentq(f, 1e-6, 50) if ez < 0 else optimize.brentq(f, -50, -1e-6)
    A, B = np.exp(a), np.exp(b)
    oc = (A ** hh - 1) / (A ** hh - B ** hh)
    asn = (oc * b + (1 - oc) * a) / ez
    return float(oc), float(asn)


def simulate_oc_asn(p: float, p0: float, p1: float, alpha: float, beta: float, n_sim: int, seed: int,
                    max_n: int | None = None) -> tuple[float, float, float]:
    """(P(accept H0), mean decisive matches used, P(no decision)) when truncated at max_n."""
    rng = np.random.default_rng(seed)
    lo, hi = bounds(alpha, beta)
    n = max_n or 1500                 # "untruncated": P(no boundary by 1,500) is negligible for these p
    y = rng.random((n_sim, n)) < p
    llr = np.cumsum(np.where(y, np.log(p1 / p0), np.log((1 - p1) / (1 - p0))), axis=1)
    out = (llr >= hi) | (llr <= lo)
    hit = out.any(axis=1)
    first = np.where(hit, out.argmax(axis=1), n - 1)
    end = llr[np.arange(n_sim), first]
    acc0 = hit & (end <= lo)
    return float(acc0.mean()), float((first + 1).mean()), float((~hit).mean())


def run(fact: pd.DataFrame, params: Params = Params()) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    p1 = estimate_p1(fact, params)
    table = home_table(fact)
    runs = []
    for s, g in fact.groupby("season_id"):
        runs.append({"run": f"season {s}", "kind": "season", **run_sequence(g, p1, params)})
    special = {
        "closed doors 2020-06-17..2021-05-16 (no capped windows)": fact.crowd_regime == "closed_doors",
        "restricted window 2020-06-17..2021-05-23 (sensitivity)": fact.fanless_window,
        "2019-20 restart only (92 matches)": (fact.season_id == "2019-20") & fact.fanless_window,
        "2020-21 closed-doors matches only": (fact.season_id == "2020-21") & (fact.crowd_regime == "closed_doors"),
    }
    for name, mask in special.items():
        runs.append({"run": name, "kind": "fanless", **run_sequence(fact[mask], p1, params)})
    runs = pd.DataFrame(runs)
    # what the whole run says, next to where SPRT stopped: accepting H0 early is not "no advantage"
    runs["binom_p_full"] = [stats.binomtest(int(h), int(n), params.p0).pvalue if n else np.nan
                            for h, n in zip(runs.home_wins, runs.decisive)]
    runs["oc_wald_at_p_hat"] = [np.nan if not n else 1.0 if p <= 0 else 0.0 if p >= 1
                                else wald_oc_asn(p, params.p0, p1, params.alpha, params.beta)[0]
                                for p, n in zip(runs.p_hat, runs.decisive)]
    fanless_share = fact.groupby("season_id").fanless_window.mean()
    normal = runs.kind.eq("season") & runs.run.str[7:].map(fanless_share).lt(0.5)
    u, v = np.log(p1 / params.p0), np.log((1 - p1) / (1 - params.p0))
    p_flat = float(-v / (u - v))                    # E[step] = 0: the slowest p, ASN is largest here
    oc = []
    trunc = int(round(table.home_wins.add(table.away_wins).median()))
    for p in np.round(np.arange(0.40, 0.701, 0.025), 3):
        w_oc, w_asn = wald_oc_asn(p, params.p0, p1, params.alpha, params.beta)
        s_oc, s_asn, _ = simulate_oc_asn(p, params.p0, p1, params.alpha, params.beta, params.n_sim, params.seed)
        t_oc, t_asn, t_none = simulate_oc_asn(p, params.p0, p1, params.alpha, params.beta, params.n_sim,
                                              params.seed + 1, max_n=trunc)
        oc.append({"p": p, "oc_wald": w_oc, "oc_sim": s_oc, "asn_wald": w_asn, "asn_sim": s_asn,
                   "oc_sim_truncated": t_oc, "asn_sim_truncated": t_asn, "p_no_decision_truncated": t_none})
    info = {"p1": p1, "p0": params.p0, "alpha": params.alpha, "beta": params.beta,
            "lower_bound": bounds(params.alpha, params.beta)[0], "upper_bound": bounds(params.alpha, params.beta)[1],
            "step_home_win": float(np.log(p1 / params.p0)), "step_away_win": float(np.log((1 - p1) / (1 - params.p0))),
            "truncation_decisive_matches": trunc,
            "seasons_with_crowds": int(normal.sum()),
            "h0_seasons_with_crowds": int((runs.decision[normal] == "H0").sum()),
            # if each season's true p were its full-season p_hat: expected H0 count = sum of OC (type II errors)
            "expected_h0_seasons_with_crowds": float(runs.oc_wald_at_p_hat[normal].sum()),
            "p_asn_max": p_flat,
            "asn_wald_max": float(wald_oc_asn(p_flat, params.p0, p1, params.alpha, params.beta)[1])}
    return table, runs, pd.DataFrame(oc), info

# ---------------------------------------------------------------- figures
# Registered in BQS (`figures="figures"`); pipelines/reporting/figures.py draws each {png name: draw(ax)} it returns.


def draw_sprt_paths(fact: pd.DataFrame, p1: float, ax) -> None:
    lo, hi = bounds(0.05, 0.10)
    runs = {"2018-19 (crowds)": (fact.season_id == "2018-19", GRAY),
            "closed doors Jun 2020–May 2021": (fact.crowd_regime == "closed_doors", ORANGE),
            "2022-23 (crowds)": (fact.season_id == "2022-23", BLUE)}
    for name, (mask, colr) in runs.items():
        p = block_path(fact[mask], p1)
        stop = np.nonzero(((p.llr >= hi) | (p.llr <= lo)).to_numpy())[0]
        n = stop[0] + 1 if len(stop) else len(p)
        ax.step(p.decisive_cum[:n], p.llr[:n], where="post", color=colr, label=name)
    ax.axhline(hi, color=INK, lw=1, ls="--")
    ax.axhline(lo, color=INK, lw=1, ls="--")
    ax.annotate("accept H1: home advantage", (1, hi), xytext=(0, 4), textcoords="offset points", fontsize=8)
    ax.annotate("accept H0: 50-50", (1, lo), xytext=(0, -12), textcoords="offset points", fontsize=8)
    ax.set_xlabel("decisive matches (draws skipped)")
    ax.set_ylabel("log-likelihood ratio")
    ax.set_title("BQ-4 · SPRT paths until a boundary (checked after each match date)", loc="left")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)


def draw_home_share(table: pd.DataFrame, p1: float, ax) -> None:
    ax.plot(table.season_id, table.p_home_given_decisive, color=BLUE, marker="o", ms=4)
    ax.axhline(0.5, color=INK, lw=1, ls="--")
    ax.axhline(p1, color=GRAY, lw=1, ls="--")
    ax.annotate("no advantage (0.5)", (0, 0.5), xytext=(0, -12), textcoords="offset points", fontsize=8)
    ax.annotate(f"pre-COVID level ({p1:.3f})", (0, p1), xytext=(0, 4), textcoords="offset points", fontsize=8)
    ax.set_xticks(range(0, len(table), 5), table.season_id.iloc[::5])
    ax.set_ylabel("P(home win | not a draw)")
    ax.set_title("Home wins among decisive matches, per season", loc="left")


def figures(fact: pd.DataFrame) -> dict:
    p1 = estimate_p1(fact)
    return {"bq4_sprt_paths.png": lambda ax: draw_sprt_paths(fact, p1, ax),
            "bq4_home_share.png": lambda ax: draw_home_share(io.read("gold", "bq4_home_table"), p1, ax)}


def main(argv: list[str] | None = None):
    table, runs, oc, info = run(io.read("silver", "fact_match"))
    io.write(table, "gold", "bq4_home_table")
    io.write(runs, "gold", "bq4_sprt_runs")
    io.write(oc, "gold", "bq4_oc_asn")
    io.write(pd.DataFrame([info]), "gold", "bq4_summary")      # BQS lists it: the Dagster graph writes it too
    out = paths.results()
    table.to_csv(out / "bq4_home_table.csv", index=False)
    runs.to_csv(out / "bq4_sprt_runs.csv", index=False)
    oc.to_csv(out / "bq4_oc_asn.csv", index=False)
    pd.DataFrame([info]).to_csv(out / "bq4_summary.csv", index=False)
    print(info)
    print(runs.to_string(index=False))
    print("params:", asdict(Params()))
    return table, runs, oc, info


if __name__ == "__main__":
    main(sys.argv[1:])
