"""Season ids, eras and the COVID crowd-restriction calendar.

Crowd status is decided by DATE, not by the Attendance column: the source file records crowds of
10,000-60,000 for matches played behind closed doors in June-July 2020 (see docs/dq-rules.md, DQ-104).

Dates (sources in docs/data-card.md):
- 2020-06-17  Premier League restarts behind closed doors after the March 2020 suspension.
- 2020-12-02  end of England's second national lockdown: limited crowds allowed in low-risk tiers only
              (at most 2,000 in tier 2, 4,000 in tier 1); most grounds stayed empty.
- 2021-01-04  third national lockdown announced: all matches behind closed doors again.
- 2021-05-17  step 3 of the roadmap: up to 10,000 spectators or 25 % of capacity (last two rounds of 2020-21).
- 2021-05-23  last match day of 2020-21; full crowds from 2021-22.
"""
from __future__ import annotations

import pandas as pd

VAR_FIRST_SEASON = "2019-20"          # VAR used in every Premier League match from 2019-20

RESTART_BCD = pd.Timestamp("2020-06-17")
CAPPED_1 = (pd.Timestamp("2020-12-02"), pd.Timestamp("2021-01-03"))
CAPPED_2 = (pd.Timestamp("2021-05-17"), pd.Timestamp("2021-05-23"))
RESTRICTED_END = pd.Timestamp("2021-05-23")


def season_id(code: str | int) -> str:
    """Zenodo 'Season' code -> canonical season_id: '0001' -> '2000-01', '2526' -> '2025-26'."""
    code = str(code).zfill(4)
    start = 2000 + int(code[:2])
    return f"{start}-{code[2:]}"


def season_start_year(sid: str) -> int:
    return int(sid[:4])


def era(sid: pd.Series) -> pd.Series:
    """'pre_var' for 2000-01..2018-19, 'var' from 2019-20 (string compare works for 'YYYY-YY')."""
    return pd.Series(["var" if s >= VAR_FIRST_SEASON else "pre_var" for s in sid], index=sid.index)


def crowd_regime(match_date: pd.Series) -> pd.Series:
    """'normal' | 'closed_doors' | 'capped' (crowds allowed only in some places, with a cap)."""
    d = pd.to_datetime(match_date)
    capped = d.between(*CAPPED_1) | d.between(*CAPPED_2)
    restricted = d.between(RESTART_BCD, RESTRICTED_END)
    out = pd.Series("normal", index=d.index, dtype="object")
    out[restricted] = "closed_doors"
    out[capped] = "capped"
    return out
