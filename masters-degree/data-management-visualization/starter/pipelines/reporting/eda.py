"""EDA on silver before the analysis plan is locked: baselines, dispersion, eras, xG availability.

    python -m pipelines.reporting.eda

Reads silver.fact_match and silver.fact_team_match; writes results/eda/*.csv and results/fig/eda_*.png.
Does not run the four BQ methods. Not part of run_local or Dagster: run it once, before docs/analysis-plan.md.
Compute functions are pure (DataFrame in, DataFrame out); file IO and plotting live in main() and draw_*.

Periods (they overlap on purpose):
    pre_var          2000-01..2018-19
    var              2019-20..2025-26
    var_with_crowds  var seasons, crowd_regime 'normal'
    closed_doors     crowd_regime 'closed_doors' (crowd calendar, pipelines/common/calendar.py)
    fanless_window   closed_doors + capped (fanless_window flag in silver)
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from pipelines.common import io, paths
from pipelines.reporting.style import BLUE, GRAY, INK, ORANGE, RC
from pipelines.transform import quality

# per-match totals of both teams: name -> (home column, away column) in silver.fact_match
COUNTS: dict[str, tuple[str, str]] = {
    "goals": ("home_goals", "away_goals"),
    "shots": ("home_shots", "away_shots"),
    "sot": ("home_sot", "away_sot"),
    "fouls": ("home_fouls", "away_fouls"),
    "corners": ("home_corners", "away_corners"),
    "yellow": ("home_yellow", "away_yellow"),
    "red": ("home_red", "away_red"),
}
# the same counts for one team in silver.fact_team_match
TEAM_COUNTS: dict[str, str] = {"goals": "goals_for", "shots": "shots_for", "sot": "sot_for", "fouls": "fouls_for",
                               "corners": "corners_for", "yellow": "yellow_for", "red": "red_for"}
PERIODS = ("pre_var", "var", "var_with_crowds", "closed_doors", "fanless_window")


def outcome_shares(fact: pd.DataFrame) -> pd.DataFrame:
    """Per season: matches, home wins, draws, away wins and their shares."""
    t = pd.crosstab(fact.season_id, fact.result).reindex(columns=["H", "D", "A"], fill_value=0)
    t.columns = ["home_wins", "draws", "away_wins"]
    t.insert(0, "matches", t.sum(axis=1))
    for c in ("home_wins", "draws", "away_wins"):
        t[c.replace("wins", "win").replace("draws", "draw") + "_share"] = t[c] / t.matches
    return t.reset_index()


def outcome_shares_by_period(fact: pd.DataFrame) -> pd.DataFrame:
    """The same shares over the overlapping periods of PERIODS, plus home wins among decisive matches."""
    masks = period_masks(fact)
    out = pd.concat([outcome_shares(fact[masks[p]].assign(season_id=p)) for p in PERIODS], ignore_index=True)
    out = out.rename(columns={"season_id": "period"})
    out["home_share_of_decisive"] = out.home_wins / (out.home_wins + out.away_wins)
    return out


def match_counts(fact: pd.DataFrame) -> pd.DataFrame:
    """One row per match: the seven per-match totals plus season, era and crowd regime."""
    t = fact[["match_id", "season_id", "era", "crowd_regime", "fanless_window"]].copy()
    for name, (h, a) in COUNTS.items():
        t[name] = (fact[h] + fact[a]).astype("float64")
    return t


def period_masks(t: pd.DataFrame) -> dict[str, pd.Series]:
    return {"pre_var": t.era.eq("pre_var"), "var": t.era.eq("var"),
            "var_with_crowds": t.era.eq("var") & t.crowd_regime.eq("normal"),
            "closed_doors": t.crowd_regime.eq("closed_doors"), "fanless_window": t.fanless_window.astype(bool)}


def _describe(x: pd.Series) -> dict:
    x = x.dropna()
    n, m = len(x), float(x.mean()) if len(x) else float("nan")
    v = float(x.var(ddof=1)) if n > 1 else float("nan")
    return {"n": n, "mean": m, "sd": v ** 0.5, "se": (v / n) ** 0.5 if n > 1 else float("nan"),
            "var": v, "var_mean_ratio": v / m if m > 0 else float("nan")}


def by_season(t: pd.DataFrame) -> pd.DataFrame:
    """Long table (season, metric): n, mean, sd, se, var, var/mean. t = match_counts()."""
    rows = [{"season_id": s, "metric": c, **_describe(g[c])} for s, g in t.groupby("season_id") for c in COUNTS]
    return pd.DataFrame(rows)


def by_period(t: pd.DataFrame) -> pd.DataFrame:
    """Long table (period, metric) over the overlapping periods of PERIODS. t = match_counts()."""
    masks = period_masks(t)
    rows = [{"period": p, "metric": c, **_describe(t.loc[masks[p], c])} for p in PERIODS for c in COUNTS]
    return pd.DataFrame(rows)


def stable_band(season: pd.DataFrame) -> pd.DataFrame:
    """Per metric and era: range of the season means (min, median, max) and the seasons at the ends.
    season = by_season() with an `era` column added, or derived here from the season id."""
    s = season.assign(era=np.where(season.season_id >= "2019-20", "var", "pre_var"))
    rows = []
    for (metric, era), g in s.groupby(["metric", "era"], sort=False):
        lo, hi = g.loc[g["mean"].idxmin()], g.loc[g["mean"].idxmax()]
        rows.append({"metric": metric, "era": era, "seasons": len(g), "min_mean": lo["mean"], "min_season": lo.season_id,
                     "median_mean": float(g["mean"].median()), "max_mean": hi["mean"], "max_season": hi.season_id})
    order = {c: i for i, c in enumerate(COUNTS)}
    return pd.DataFrame(rows).sort_values(["metric", "era"], key=lambda c: c.map(order) if c.name == "metric"
                                          else c).reset_index(drop=True)


def dispersion(t: pd.DataFrame, tm: pd.DataFrame) -> pd.DataFrame:
    """Var/mean of each count at two grains (match total, one team in a match).
    pooled = all matches together (season-to-season drift inflates it);
    within_season = median of the per-season ratios; share_seasons_over_1_2 = seasons with ratio > 1.2."""
    rows = []
    for grain, df, cols in (("match_total", t, {c: c for c in COUNTS}),
                            ("team_match", tm, TEAM_COUNTS)):
        for metric, col in cols.items():
            x = df[col].astype("float64")
            per = df.assign(_x=x).groupby("season_id")._x.agg(["mean", "var"])
            r = per["var"] / per["mean"]
            pooled = _describe(x)
            rows.append({"grain": grain, "metric": metric, "n": pooled["n"], "mean": pooled["mean"],
                         "var": pooled["var"], "pooled_ratio": pooled["var_mean_ratio"],
                         "within_season_median": float(r.median()), "within_season_min": float(r.min()),
                         "within_season_max": float(r.max()),
                         "share_seasons_over_1_2": float((r > 1.2).mean())})
    return pd.DataFrame(rows)


def xg_by_season(fact: pd.DataFrame, tm: pd.DataFrame) -> pd.DataFrame:
    """Per season: matches with xG on both sides / one side / none, team-match coverage and
    corr(xG, goals), corr(xG, shots on target) at team-match level (the DQ-301 check, quality.xg_season_check_tm),
    the same two correlations at match-total level, and distinct (xG home, xG away) pairs among matches with both."""
    both = fact.xg_home.notna() & fact.xg_away.notna()
    one = fact.xg_home.notna() ^ fact.xg_away.notna()
    m = pd.DataFrame({"season_id": fact.season_id, "both": both, "one": one,
                      "pair": fact.xg_home.astype("float64").round(4).astype(str) + "/"
                      + fact.xg_away.astype("float64").round(4).astype(str),
                      "xg": (fact.xg_home + fact.xg_away).astype("float64"),
                      "goals": (fact.home_goals + fact.away_goals).astype("float64"),
                      "sot": (fact.home_sot + fact.away_sot).astype("float64")})
    rows = []
    for s, g in m.groupby("season_id"):
        ok = g[g.both]
        enough = len(ok) >= 2 * quality.XG_MIN_MATCHES
        rows.append({"season_id": s, "matches": len(g), "matches_xg_both": int(g.both.sum()),
                     "matches_xg_one_side": int(g.one.sum()), "distinct_xg_pairs": int(ok.pair.nunique()),
                     "r_match_xg_goals": float(ok.xg.corr(ok.goals)) if enough else float("nan"),
                     "r_match_xg_sot": float(ok.xg.corr(ok.sot)) if enough else float("nan")})
    chk = quality.xg_season_check_tm(tm).rename(columns={"coverage": "team_match_coverage"})
    return pd.DataFrame(rows).merge(chk, on="season_id", how="left")


def run(fact: pd.DataFrame, tm: pd.DataFrame) -> dict[str, pd.DataFrame]:
    t = match_counts(fact)
    season = by_season(t)
    return {"outcomes_by_season": outcome_shares(fact), "outcomes_by_period": outcome_shares_by_period(fact),
            "counts_by_season": season,
            "counts_by_period": by_period(t), "stable_band": stable_band(season),
            "dispersion": dispersion(t, tm), "xg_by_season": xg_by_season(fact, tm)}


# --- figures (drawn from the tables above) --------------------------------------------------------
def _season_ticks(ax, seasons, step: int = 5) -> None:
    seasons = list(seasons)
    ax.set_xticks(range(0, len(seasons), step), seasons[::step])
    if "2019-20" in seasons:
        ax.axvline(seasons.index("2019-20") - 0.5, color=GRAY, lw=1, ls=":")


def draw_outcomes(o: pd.DataFrame, ax) -> None:
    x = range(len(o))
    for col, colour, label, marker in (("home_win_share", BLUE, "home win", "o"), ("draw_share", GRAY, "draw", "s"),
                                       ("away_win_share", ORANGE, "away win", "^")):
        ax.plot(x, o[col], color=colour, marker=marker, ms=3)
        ax.annotate(label, (len(o) - 1, o[col].iloc[-1]), xytext=(4, 0), textcoords="offset points",
                    fontsize=8, color=INK, va="center")
    _season_ticks(ax, o.season_id)
    ax.set_ylabel("share of matches")
    ax.set_title("Home win, draw, away win share per season (dotted: VAR from 2019-20)", loc="left")


def draw_counts(season: pd.DataFrame, axes) -> None:
    for ax, metric in zip(axes.flat, COUNTS):
        g = season[season.metric == metric].reset_index(drop=True)
        x = np.arange(len(g))
        ax.fill_between(x, g["mean"] - 1.96 * g.se, g["mean"] + 1.96 * g.se, color=BLUE, alpha=0.2, lw=0)
        ax.plot(x, g["mean"], color=BLUE, marker="o", ms=2, lw=1.2)
        _season_ticks(ax, g.season_id, step=10)
        ax.tick_params(labelsize=7)
        ax.set_title(f"{metric} per match", loc="left", fontsize=9)
    for ax in list(axes.flat)[len(COUNTS):]:
        ax.set_visible(False)


def draw_dispersion(disp: pd.DataFrame, ax) -> None:
    """Per metric (match totals): range of the per-season var/mean ratios, median as a dot."""
    d = disp[disp.grain == "match_total"].reset_index(drop=True)
    y = np.arange(len(d))[::-1]
    ax.hlines(y, d.within_season_min, d.within_season_max, color=GRAY, lw=2)
    ax.plot(d.within_season_median, y, "o", color=BLUE, ms=5)
    for yi, (_, r) in zip(y, d.iterrows()):
        ax.annotate(f"median {r.within_season_median:.2f}", (r.within_season_max, yi), xytext=(6, 0),
                    textcoords="offset points", fontsize=8, va="center")
    ax.axvline(1, color=INK, lw=1, ls="--")
    ax.annotate("Poisson (var = mean)", (1, len(d) - 0.4), xytext=(4, 0), textcoords="offset points", fontsize=8)
    ax.set_yticks(y, d.metric)
    ax.set_xlabel("variance / mean within a season (line: min to max over 26 seasons)")
    ax.set_title("Dispersion of per-match totals: above 1 = overdispersed", loc="left")
    ax.grid(axis="y", visible=False)


def draw_xg(xg: pd.DataFrame, ax) -> None:
    x = range(len(xg))
    ax.bar(x, xg.team_match_coverage, color=GRAY, alpha=0.5)
    ax.plot(x, xg.r_xg_goals, color=BLUE, marker="o", ms=3)
    ax.plot(x, xg.r_xg_sot, color=ORANGE, marker="^", ms=3)
    ax.axhline(quality.XG_MIN_R, color=INK, lw=1, ls="--")
    ax.annotate(f"DQ-301 threshold r = {quality.XG_MIN_R}", (0, quality.XG_MIN_R), xytext=(0, 4),
                textcoords="offset points", fontsize=8)
    first = xg.index[xg.r_xg_goals.notna()][0]
    ax.annotate("r(xG, goals)", (first, xg.r_xg_goals[first]), xytext=(-6, 0), textcoords="offset points",
                fontsize=8, ha="right", va="center", color=BLUE)
    ax.annotate("r(xG, shots on target)", (first, xg.r_xg_sot[first]), xytext=(-6, 0), textcoords="offset points",
                fontsize=8, ha="right", va="center", color=ORANGE)
    ax.annotate("bars: share of team-matches with xG", (0, 0.9), fontsize=8)
    _season_ticks(ax, xg.season_id)
    ax.set_ylim(-0.1, 1.05)
    ax.set_title("xG coverage and correlation per season (team-match level)", loc="left")


def main(argv: list[str] | None = None) -> dict[str, pd.DataFrame]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update(RC)

    out = run(io.read("silver", "fact_match"), io.read("silver", "fact_team_match"))
    d = paths.results("eda")
    for name, df in out.items():
        df.to_csv(d / f"{name}.csv", index=False)
    fig_dir = paths.results("fig")
    single = {"eda_outcomes.png": lambda ax: draw_outcomes(out["outcomes_by_season"], ax),
              "eda_dispersion.png": lambda ax: draw_dispersion(out["dispersion"], ax),
              "eda_xg.png": lambda ax: draw_xg(out["xg_by_season"], ax)}
    for name, draw in single.items():
        fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
        draw(ax)
        fig.tight_layout()
        fig.savefig(fig_dir / name)
        plt.close(fig)
    fig, axes = plt.subplots(2, 4, figsize=(11, 5), dpi=150)
    draw_counts(out["counts_by_season"], axes)
    fig.suptitle("Per-match totals per season, mean and 95 % CI (dotted: VAR from 2019-20)", x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(fig_dir / "eda_counts.png")
    plt.close(fig)
    with pd.option_context("display.width", 160, "display.max_columns", 20):
        print(out["counts_by_period"].pivot(index="metric", columns="period", values="mean").round(3))
        print(out["dispersion"].round(3).to_string(index=False))
    print(f"{len(out)} tables -> {d}; 4 figures -> {fig_dir}")
    return out


if __name__ == "__main__":
    main(sys.argv[1:])
