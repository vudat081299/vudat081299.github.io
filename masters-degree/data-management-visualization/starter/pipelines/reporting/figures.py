"""PNG figures for the report, drawn from gold tables. Plotting lives here, never in analytics/.

    python -m pipelines.reporting.figures

Superset later replaces these with dashboard charts over gold.* (one panel per business question).
"""
from __future__ import annotations

import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from pipelines.analytics import BQS  # noqa: E402
from pipelines.analytics import sprt as sprt_mod  # noqa: E402
from pipelines.common import io, paths  # noqa: E402

BLUE, ORANGE, GRAY, INK = "#257de0", "#f47230", "#9c9c9c", "#191919"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": GRAY, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "axes.grid": True, "grid.color": "#e6e6e6", "grid.linewidth": 0.6, "lines.linewidth": 2})


def bq1_figure(a: pd.DataFrame, ax) -> None:
    seasons = sorted(a.season_id.unique())
    x = a.season_id.map({s: i for i, s in enumerate(seasons)}) + np.random.default_rng(0).uniform(-0.3, 0.3, len(a))
    ax.scatter(x[~a.flagged], a.d2[~a.flagged], s=6, color=GRAY, alpha=0.4, linewidths=0, label="not flagged")
    ax.scatter(x[a.flagged], a.d2[a.flagged], s=24, color=ORANGE, label="flagged (BH q = 0.05)")
    ax.axhline(a.loc[a.flagged, "d2"].min(), color=ORANGE, lw=1, ls="--")
    ax.set_xticks(range(0, len(seasons), 5), [seasons[i] for i in range(0, len(seasons), 5)])
    ax.set_ylabel("robust Mahalanobis d²")
    ax.set_title("BQ-1 · match outliers, 4 dims (goals, SOT, fouls, cards)", loc="left")
    ax.legend(frameon=False, loc="upper left")


def bq2_figure(chart: pd.DataFrame, era: str, ax) -> None:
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


def bq3_figure(path: pd.DataFrame, cmp: pd.DataFrame, h: float, ax) -> None:
    hit = cmp[(cmp.signal == "gd") & cmp.coincides]
    row = hit.iloc[0] if len(hit) else cmp[cmp.signal == "gd"].iloc[0]
    p = path[(path.signal == "gd") & (path.season_id == row.season_id) & (path.team == row.team)]
    ax.plot(p.team_match_no, p.c_plus, color=BLUE, label="C+ (form up)")
    ax.plot(p.team_match_no, -p.c_minus, color=ORANGE, label="−C− (form down)")
    ax.axhline(h, color=GRAY, lw=1, ls="--")
    ax.axhline(-h, color=GRAY, lw=1, ls="--")
    ax.axvline(row.event_match_no, color=INK, lw=1)
    ax.annotate("manager change", (row.event_match_no, h), xytext=(4, -10), textcoords="offset points", fontsize=8)
    ax.set_xlabel("team match number")
    ax.set_ylabel("CUSUM (σ units)")
    ax.set_title("BQ-3 · CUSUM on goal difference, one team-season", loc="left")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)


def bq4_figure(fact: pd.DataFrame, p1: float, ax) -> None:
    lo, hi = sprt_mod.bounds(0.05, 0.10)
    runs = {"2018-19 (crowds)": (fact.season_id == "2018-19", GRAY),
            "closed doors Jun 2020–May 2021": (fact.crowd_regime == "closed_doors", ORANGE),
            "2022-23 (crowds)": (fact.season_id == "2022-23", BLUE)}
    for name, (mask, colr) in runs.items():
        p = sprt_mod.block_path(fact[mask], p1)
        stop = np.nonzero(((p.llr >= hi) | (p.llr <= lo)).to_numpy())[0]
        n = stop[0] + 1 if len(stop) else len(p)
        ax.step(p.decisive_cum[:n], p.llr[:n], where="post", color=colr, label=name)
    ax.axhline(hi, color=INK, lw=1, ls="--")
    ax.axhline(lo, color=INK, lw=1, ls="--")
    ax.annotate("accept H1: home advantage", (1, hi), xytext=(0, 4), textcoords="offset points", fontsize=8)
    ax.annotate("accept H0: 50-50", (1, lo), xytext=(0, -12), textcoords="offset points", fontsize=8)
    ax.set_xlabel("decisive matches (draws skipped)")
    ax.set_ylabel("log-likelihood ratio")
    ax.set_title("BQ-4 · SPRT paths until a boundary (checked after each kickoff slot)", loc="left")
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3)


def home_figure(table: pd.DataFrame, p1: float, ax) -> None:
    ax.plot(table.season_id, table.p_home_given_decisive, color=BLUE, marker="o", ms=4)
    ax.axhline(0.5, color=INK, lw=1, ls="--")
    ax.axhline(p1, color=GRAY, lw=1, ls="--")
    ax.annotate("no advantage (0.5)", (0, 0.5), xytext=(0, -12), textcoords="offset points", fontsize=8)
    ax.annotate(f"pre-COVID level ({p1:.3f})", (0, p1), xytext=(0, 4), textcoords="offset points", fontsize=8)
    ax.set_xticks(range(0, len(table), 5), table.season_id.iloc[::5])
    ax.set_ylabel("P(home win | not a draw)")
    ax.set_title("Home wins among decisive matches, per season", loc="left")


# One function per business question, named in its BQS entry (pipelines/analytics/__init__.py):
# fact_match in, {png file name: draw(ax)} out. A BQ without figures leaves `figures=None`.
def bq1_figures(fact: pd.DataFrame) -> dict:
    return {"bq1_outliers.png": lambda ax: bq1_figure(io.read("gold", "bq1_outliers_a"), ax)}


def bq2_figures(fact: pd.DataFrame) -> dict:
    return {"bq2_anom_pre_var.png": lambda ax: bq2_figure(io.read("gold", "bq2_referee_anom"), "pre_var", ax),
            "bq2_anom_var.png": lambda ax: bq2_figure(io.read("gold", "bq2_referee_anom"), "var", ax)}


def bq3_figures(fact: pd.DataFrame) -> dict:
    return {"bq3_cusum_example.png": lambda ax: bq3_figure(io.read("gold", "bq3_cusum_path"),
                                                           io.read("gold", "bq3_manager_vs_change"),
                                                           float(io.read("gold", "bq3_summary").h.iloc[0]), ax)}


def bq4_figures(fact: pd.DataFrame) -> dict:
    p1 = sprt_mod.estimate_p1(fact)
    return {"bq4_sprt_paths.png": lambda ax: bq4_figure(fact, p1, ax),
            "bq4_home_share.png": lambda ax: home_figure(io.read("gold", "bq4_home_table"), p1, ax)}


def main(argv: list[str] | None = None) -> list[str]:
    out = paths.results("fig")
    fact = io.read("silver", "fact_match")
    jobs = {}
    for bq in BQS:
        if bq.figures:
            jobs.update(globals()[bq.figures](fact))
    for name, draw in jobs.items():
        fig, ax = plt.subplots(figsize=(7.5, 3.6), dpi=150)
        draw(ax)
        fig.tight_layout()
        fig.savefig(out / name)
        plt.close(fig)
    print(f"{len(jobs)} figures -> {out}")
    return list(jobs)


if __name__ == "__main__":
    main(sys.argv[1:])
