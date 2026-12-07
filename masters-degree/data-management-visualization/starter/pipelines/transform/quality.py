"""Data-quality rules on silver.fact_match (WAP gate stand-in).

    python -m pipelines.transform.quality     # writes gold.dq_results, exits 1 if an error rule fails

severity 'error' = blocking: gold is not built (in the lakehouse: dbt test fails -> no promote).
severity 'warn'  = flag: rows are counted and listed, the run continues, the analysis handles them.
severity 'quarantine' = column level: the run continues, but the column is unusable in the failing seasons;
    analytics read only the seasons that xg_usable_seasons() returns (DQ-301, xG).
Rule ids match docs/dq-rules.md; dbt later: one generic or singular test per rule, same id in meta.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Callable

import pandas as pd

from pipelines.common import calendar, io
from pipelines.transform.silver import COUNTS


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str           # 'error' | 'warn'
    dimension: str          # completeness | uniqueness | validity | volume | consistency
    description: str
    violations: Callable[[pd.DataFrame], pd.Series]    # bool mask of violating rows


def _expected_result(h: pd.Series, a: pd.Series) -> pd.Series:
    return pd.Series(["H" if x > y else "A" if x < y else "D" for x, y in zip(h, a)], index=h.index)


def _season_window(df: pd.DataFrame) -> pd.Series:
    start = pd.to_datetime(df.season_id.str[:4] + "-07-01")
    end = pd.to_datetime((df.season_id.str[:4].astype(int) + 1).astype(str) + "-08-31")
    return (df.match_date < start) | (df.match_date > end)


def _copied_attendance(df: pd.DataFrame) -> pd.Series:
    """Same non-zero crowd as the previous row of the file for a different home ground."""
    f = df.sort_values("_row_in_file")
    same = (f.attendance_reported == f.attendance_reported.shift()) & (f.home_team != f.home_team.shift()) \
        & (f.attendance_reported > 0)
    return same.reindex(df.index).fillna(False)


XG_MIN_R = 0.3              # corr(xG, goals) and corr(xG, shots on target) per season, team-match level
XG_MIN_MATCHES = 10         # fewer matches with xG in a season: no verdict, the season is not plausible
XG_MIN_COVERAGE = 0.95      # share of a season's matches with xG needed to analyse that season


def _xg_check(season: pd.Series, xg: pd.Series, goals: pd.Series, sot: pd.Series) -> pd.DataFrame:
    d = pd.DataFrame({"season_id": season.to_numpy(), "xg": xg.astype(float).to_numpy(),
                      "goals": goals.astype(float).to_numpy(), "sot": sot.astype(float).to_numpy()})
    rows = []
    for s, g in d.groupby("season_id"):
        ok = g.dropna()
        enough = len(ok) >= 2 * XG_MIN_MATCHES
        r_goals = float(ok.xg.corr(ok.goals)) if enough else float("nan")
        r_sot = float(ok.xg.corr(ok.sot)) if enough else float("nan")
        rows.append({"season_id": s, "team_matches": len(g), "with_xg": len(ok), "coverage": len(ok) / len(g),
                     "r_xg_goals": r_goals, "r_xg_sot": r_sot,
                     "plausible": bool(r_goals >= XG_MIN_R and r_sot >= XG_MIN_R)})
    out = pd.DataFrame(rows)
    out["usable"] = out.plausible & (out.coverage >= XG_MIN_COVERAGE)
    return out


def xg_season_check(fact: pd.DataFrame) -> pd.DataFrame:
    """DQ-301 per season: team-matches with xG, coverage, corr of xG with goals and with shots on target
    (one value per team-match), plausible (both corr >= XG_MIN_R), usable (plausible and complete).
    On the Zenodo file xG is present for every match from 2019-20 but corr ~ 0: the pairs belong to other
    matches (swapped or repeated between matches of the same day)."""
    return _xg_check(pd.concat([fact.season_id, fact.season_id]), pd.concat([fact.xg_home, fact.xg_away]),
                     pd.concat([fact.home_goals, fact.away_goals]), pd.concat([fact.home_sot, fact.away_sot]))


def xg_season_check_tm(tm: pd.DataFrame) -> pd.DataFrame:
    """The same check on silver.fact_team_match (already one row per team-match)."""
    return _xg_check(tm.season_id, tm.xg_for, tm.goals_for, tm.sot_for)


def xg_usable_seasons(check: pd.DataFrame) -> list[str]:
    """Seasons whose xG may be analysed: plausible and present for >= XG_MIN_COVERAGE of the matches."""
    return sorted(check.loc[check.usable, "season_id"])


def _xg_quarantined(df: pd.DataFrame) -> pd.Series:
    """DQ-301 rows: xG present in a season whose xG is not plausible."""
    chk = xg_season_check(df)
    bad = set(chk.loc[(chk.with_xg > 0) & ~chk.plausible, "season_id"])
    return df.season_id.isin(bad) & df.xg_home.notna() & df.xg_away.notna()


RULES: list[Rule] = [
    Rule("DQ-001", "error", "uniqueness", "match_id unique (season, round, home, away)",
         lambda d: d.match_id.duplicated(keep=False) | d.duplicated(["season_id", "home_team", "away_team"], keep=False)),
    Rule("DQ-002", "error", "volume", "380 matches per season",
         lambda d: d.groupby("season_id").match_id.transform("size") != 380),
    Rule("DQ-003", "error", "volume", "each team plays 19 home and 19 away matches per season",
         lambda d: (d.groupby(["season_id", "home_team"]).match_id.transform("size") != 19)
         | (d.groupby(["season_id", "away_team"]).match_id.transform("size") != 19)),
    Rule("DQ-004", "error", "completeness", "date, kickoff, teams, goals, result, referee not null",
         lambda d: d[["match_date", "kickoff_ts", "home_team", "away_team", "home_goals", "away_goals", "result",
                      "referee"]].isna().any(axis=1)),
    Rule("DQ-005", "error", "consistency", "result agrees with the score",
         lambda d: d.result != _expected_result(d.home_goals, d.away_goals)),
    Rule("DQ-006", "error", "validity", "all counts >= 0",
         lambda d: (d[COUNTS] < 0).any(axis=1).fillna(False)),
    Rule("DQ-007", "error", "validity", "match date between 1 July of the start year and 31 August of the next",
         _season_window),
    Rule("DQ-008", "error", "completeness", "shots, shots on target, fouls, corners, cards not null",
         lambda d: d[[c for c in COUNTS if not c.startswith("ht_") and "goals" not in c]].isna().any(axis=1)),
    Rule("DQ-009", "error", "consistency", "half-time goals <= full-time goals",
         lambda d: ((d.ht_home_goals > d.home_goals) | (d.ht_away_goals > d.away_goals)).fillna(False)),
    Rule("DQ-010", "error", "completeness", "xG present for both teams from 2019-20 (presence; DQ-301 checks values)",
         lambda d: (d.season_id >= calendar.VAR_FIRST_SEASON) & (d.xg_home.isna() | d.xg_away.isna())),
    Rule("DQ-101", "warn", "consistency", "shots on target > shots (home or away)",
         lambda d: ((d.home_sot > d.home_shots) | (d.away_sot > d.away_shots)).fillna(False)),
    Rule("DQ-102", "warn", "consistency", "goals > shots on target (own goals can explain some)",
         lambda d: ((d.home_goals > d.home_sot) | (d.away_goals > d.away_sot)).fillna(False)),
    Rule("DQ-103", "warn", "completeness", "xG null before 2019-20 (expected epoch: no xG source)",
         lambda d: (d.season_id < calendar.VAR_FIRST_SEASON) & (d.xg_home.isna() | d.xg_away.isna())),
    Rule("DQ-104", "warn", "validity", "attendance > 0 recorded for a match played behind closed doors",
         lambda d: (d.crowd_regime == "closed_doors") & (d.attendance_reported > 0).fillna(False)),
    Rule("DQ-105", "warn", "validity", "attendance = 0 outside the COVID restriction window",
         lambda d: (d.crowd_regime == "normal") & (d.attendance_reported == 0).fillna(False)),
    Rule("DQ-106", "warn", "validity", "attendance copied: same non-zero crowd as the previous row, other ground",
         _copied_attendance),
    Rule("DQ-107", "warn", "validity", "3 or more red cards for one team in a match (check against a report)",
         lambda d: ((d.home_red >= 3) | (d.away_red >= 3)).fillna(False)),
    Rule("DQ-108", "warn", "validity", "kickoff time not in HH:MM form in the file (repaired in silver)",
         lambda d: d.kickoff_repaired),
    Rule("DQ-109", "warn", "consistency",
         "WeekDay disagrees with the date (from 2019-20 WeekDay and Time belong to other matches; no BQ reads them)",
         lambda d: d.weekday_mismatch),
    Rule("DQ-301", "quarantine", "validity",
         "xG plausible per season: corr(xG, goals) and corr(xG, shots on target) >= 0.3; failing seasons: "
         "xG unusable, BQ-1 variant B and BQ-3 xGD skip them", _xg_quarantined),
]
DETAIL_COLS = ["match_id", "match_date", "home_team", "away_team", "home_goals", "away_goals", "home_shots",
               "away_shots", "home_sot", "away_sot", "attendance_reported", "crowd_regime"]


def run_rules(fact: pd.DataFrame, rules: list[Rule] = RULES) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(summary: one row per rule, rows: every violating row with its rule id)."""
    summary, hits = [], []
    for r in rules:
        mask = r.violations(fact).astype(bool)
        summary.append({"rule_id": r.id, "severity": r.severity, "dimension": r.dimension,
                        "description": r.description, "violations": int(mask.sum()),
                        "by_season": "; ".join(f"{k}:{v}" for k, v in
                                               fact.loc[mask].groupby("season_id").size().items())})
        if r.id not in ("DQ-103", "DQ-301"):    # whole seasons: counted, not listed
            hits.append(fact.loc[mask, DETAIL_COLS].assign(rule_id=r.id))
    return pd.DataFrame(summary), pd.concat(hits, ignore_index=True)


def manager_rule(per_season: pd.DataFrame) -> dict:
    """DQ-201 (warn): team-seasons where Zenodo and Wikipedia disagree on 'had an in-season manager change'."""
    bad = int((per_season.teams - per_season.teams_agree).sum())
    return {"rule_id": "DQ-201", "severity": "warn", "dimension": "consistency",
            "description": "manager change in season: Zenodo manager columns disagree with Wikipedia",
            "violations": bad,
            "by_season": "; ".join(f"{s}:{n}" for s, n in
                                   zip(per_season.season_id, per_season.teams - per_season.teams_agree) if n)}


def referee_name_variants(fact: pd.DataFrame, threshold: float = 0.85) -> pd.DataFrame:
    """Pairs of referee spellings that look alike (difflib ratio >= threshold): candidates for one person."""
    names = sorted(fact.referee.dropna().unique())
    pairs = [(a, b, SequenceMatcher(None, a.lower(), b.lower()).ratio())
             for i, a in enumerate(names) for b in names[i + 1:]]
    return pd.DataFrame([p for p in pairs if p[2] >= threshold], columns=["name_a", "name_b", "similarity"])


def referee_rule(fact: pd.DataFrame) -> dict:
    v = referee_name_variants(fact)
    return {"rule_id": "DQ-202", "severity": "warn", "dimension": "consistency",
            "description": "referee names that differ only slightly (possible spelling variants, difflib >= 0.85)",
            "violations": len(v), "by_season": ""}


def blocking(summary: pd.DataFrame) -> pd.DataFrame:
    return summary[(summary.severity == "error") & (summary.violations > 0)]


def main(argv: list[str] | None = None) -> pd.DataFrame:
    fact = io.read("silver", "fact_match")
    summary, rows = run_rules(fact)
    summary = pd.concat([summary, pd.DataFrame([referee_rule(fact)])], ignore_index=True)
    io.write(summary, "gold", "dq_results")
    io.write(rows, "gold", "dq_rows")
    print(summary.drop(columns="by_season").to_string(index=False))
    if len(blocking(summary)):
        sys.exit(f"blocked by {list(blocking(summary).rule_id)}")
    return summary


if __name__ == "__main__":
    main(sys.argv[1:])
