"""Data dictionary of the DS-01 Zenodo CSV, computed from the file: docs/data-dictionary.md.

    python -m pipelines.reporting.data_dictionary                  # data/bronze/raw/<file> -> docs/data-dictionary.md
    python -m pipelines.reporting.data_dictionary --csv EPL.csv --out /tmp/dd.md

profile(raw) is pure: per column, the type as load_bronze reads it, % non-null, seasons with data, distinct
values and range. render() adds MEANING (checked against the values; how in each note) and the silver column
(from silver.RENAME, so it follows the code). A column missing from MEANING prints as "unclear", never a guess.
Names of people (NAMES) are never printed; other text columns list their values only when there are <= 6.
Not part of run_local or Dagster: run it when the pinned file changes.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

import pandas as pd

from pipelines.common import calendar, paths
from pipelines.ingestion import zenodo_matches
from pipelines.transform import silver

STARTER = Path(__file__).resolve().parents[2]
UNCLEAR = ("unclear", "Not in MEANING: establish it from the values before using the column.")
NAMES = {"Referee", "HomeManager", "AwayManager"}       # people: count them, never list them
END_OF_SEASON = "End-of-season value: known only after the season, leaks the future into any analysis by date."

_CUPS = {
    "PremierLeague": "the Premier League",
    "FACup": "the FA Cup",
    "CarabaoCup": "the League Cup (EFL Cup, sponsor name Carabao Cup)",
    "CommunityShield": "the FA Community Shield (played in August, at the start of the season)",
    "ChampionsLeague": "the UEFA Champions League",
    "EuropaLeague": "the UEFA Europa League (UEFA Cup until 2008-09)",
    "ConferenceLeague": "the UEFA Europa Conference League",
    "SuperCup": "the UEFA Super Cup",
    "ClubWorldCup": "the FIFA Club World Cup",
    "IntercontinentalCup": "the FIFA Intercontinental Cup",
}

# column -> (meaning, note). One line each; numbers in notes come from the pinned file (SHA-256 in the header).
MEANING: dict[str, tuple[str, str]] = {
    "Season": ("Season code: start and end year, two digits each ('0001' = 2000-01, '2526' = 2025-26).",
               "Read as text: as a number '0001' becomes 1."),
    "Year": ("Calendar year of the match date.", ""),
    "Month": ("Month of the match date.", ""),
    "Day": ("Day of the month of the match date.", ""),
    "WeekDay": ("Day of the week as written in the file.",
                "Disagrees with Year/Month/Day in 1,849 rows, 1,843 of them from 2019-20 (DQ-109). The date is right: "
                "dates and scores agree with football-data.co.uk for all 2,660 matches 2019-20..2025-26. Silver keeps "
                "only the flag weekday_mismatch."),
    "Time": ("Kickoff time, UK clock (HH:MM).",
             "One row reads '18:30:' (DQ-108, repaired in silver). Silver reads it as Europe/London time and "
             "stores kickoff_ts in UTC. From 2019-20 it agrees with football-data.co.uk for only 10-24 % of the "
             "matches of a season (it belongs to other matches, like WeekDay): no BQ orders matches within a date by it."),
    "Round": ("Round number as recorded (1-38); the dataset README calls it the matchweek.",
              "Not a matchweek: 24-35 distinct values per season from 2019-20, and a team can appear up to 5 times "
              "in one Round. Silver keeps it only inside match_id; match order comes from kickoff_ts."),
    "HomeTeam": ("Home club, short name used throughout the file (46 clubs).", ""),
    "AwayTeam": ("Away club, same names as HomeTeam.", ""),
    "HomeGoal": ("Full-time goals of the home club.", ""),
    "AwayGoal": ("Full-time goals of the away club.", ""),
    "Result": ("Full-time result: H home win, D draw, A away win.", "Agrees with the score in every row (DQ-005)."),
    "HomeGoal-HalfTime": ("Half-time goals of the home club.", "Never above full time (DQ-009)."),
    "AwayGoal-HalfTime": ("Half-time goals of the away club.", "Never above full time (DQ-009)."),
    "Result-HalfTime": ("Half-time result: H, D, A.", "Agrees with the half-time score in every row."),
    "Attendance": ("Reported crowd.",
                   "0 in 363 rows (2019-20 and 2020-21); some closed-doors matches carry 10,000+ (DQ-104), some "
                   "values are copied from the previous row (DQ-106). Used by no BQ (L-07): crowd status comes from "
                   "the date calendar."),
    "Referee": ("Referee of the match, full name.",
                "Spelling variants checked by DQ-202. This project never prints the names."),
    "HomeShot": ("Shots by the home club.", ""),
    "AwayShot": ("Shots by the away club.", ""),
    "HomeOnTargetShot": ("Shots on target by the home club.", "Above total shots in a few rows (DQ-101)."),
    "AwayOnTargetShot": ("Shots on target by the away club.", "Above total shots in a few rows (DQ-101)."),
    "HomeFoul": ("Fouls committed by the home club.", ""),
    "AwayFoul": ("Fouls committed by the away club.", ""),
    "HomeCorner": ("Corners won by the home club.", ""),
    "AwayCorner": ("Corners won by the away club.", ""),
    "HomeYellow": ("Yellow cards shown to the home club.",
                   "Whether a second yellow also counts here is not documented."),
    "AwayYellow": ("Yellow cards shown to the away club.",
                   "Whether a second yellow also counts here is not documented."),
    "HomeRed": ("Red cards shown to the home club.", "3 for one team in one match once (DQ-107)."),
    "AwayRed": ("Red cards shown to the away club.", ""),
    "XGHome": ("Expected goals of the home club, as delivered.",
               "2018-19: 197 of 380 matches have both xG values (198 have XGHome). From 2019-20 every match has "
               "xG, but the values do not belong to their match (DQ-301): quarantined, never analysed."),
    "XGAway": ("Expected goals of the away club, as delivered.", "As XGHome."),
    "SeasonPosHome": ("Final league position of the home club that season.",
                      END_OF_SEASON + " 2024-25 rows carry the 2023-24 final table (17 clubs in both seasons "
                      "match); 2005-06 has two clubs in 9th."),
    "SeasonPlayedHome": ("League matches the home club played that season.", "38 in every row. " + END_OF_SEASON),
    "SeasonWinHome": ("Final number of wins of the home club that season.",
                      END_OF_SEASON + " Wrong for most 2024-25 clubs (see SeasonPosHome)."),
    "SeasonDrawHome": ("Final number of draws of the home club that season.", END_OF_SEASON),
    "SeasonLossHome": ("Final number of losses of the home club that season.", END_OF_SEASON),
    "SeasonGFHome": ("Final goals scored by the home club that season.",
                     END_OF_SEASON + " Differs from the sum of the file's own results in 21 team-seasons, "
                     "19 of them 2024-25."),
    "SeasonGAHome": ("Final goals conceded by the home club that season.", END_OF_SEASON + " As SeasonGFHome."),
    "SeasonGDHome": ("Final goal difference of the home club that season.", END_OF_SEASON),
    "SeasonPointsHome": ("Final points of the home club that season, after deductions.",
                         END_OF_SEASON + " Deductions show (Portsmouth 2009-10: 19, Everton 2023-24: 40)."),
    "QualificationOrRelegationHome": ("End-of-season outcome of the home club: European qualification, "
                                      "relegation, or 'Not Applicable'.", END_OF_SEASON),
    "SeasonPosAway": ("As SeasonPosHome, for the away club.",
                      END_OF_SEASON + " The *Home and *Away copies of one club-season disagree in 35 club-seasons."),
    "SeasonPlayedAway": ("As SeasonPlayedHome, for the away club.", "38 in every row. " + END_OF_SEASON),
    "SeasonWinAway": ("As SeasonWinHome, for the away club.", END_OF_SEASON),
    "SeasonDrawAway": ("As SeasonDrawHome, for the away club.", END_OF_SEASON),
    "SeasonLossAway": ("As SeasonLossHome, for the away club.", END_OF_SEASON),
    "SeasonGFAway": ("As SeasonGFHome, for the away club.", END_OF_SEASON),
    "SeasonGAAway": ("As SeasonGAHome, for the away club.", END_OF_SEASON),
    "SeasonGDAway": ("As SeasonGDHome, for the away club.", END_OF_SEASON),
    "SeasonPointsAway": ("As SeasonPointsHome, for the away club.", END_OF_SEASON),
    "QualificationOrRelegationAway": ("As QualificationOrRelegationHome, for the away club.", END_OF_SEASON),
    "HomeCity": ("City of the home club.", "One city per club in every row."),
    "HomeRegion": ("Region of England of the home club, the dataset's own five-way grouping.", ""),
    "AwayCity": ("City of the away club.", "Same city per club as HomeCity."),
    "AwayRegion": ("Region of the away club, same grouping as HomeRegion.", ""),
    "IsDerby": ("Yes when both clubs come from the same city.",
                "Equals HomeCity = AwayCity in every row (834 Yes); the README says local or regional derby."),
    "HomeStadium": ("Ground the match was played at (the home club's ground).",
                    "Two grounds in 7 club-seasons; not all of them are known moves. Not used by any BQ."),
    "HomeManager": ("Manager of the home club as recorded in the file.",
                    "Changes 168 times, always at a club's first match of a new calendar year, never in 2024-25 or "
                    "2025-26: not the manager at kickoff after an in-season change. Kept only for DQ-201; BQ-3 uses "
                    "DS-02. This project never prints the names."),
    "AwayManager": ("Manager of the away club as recorded in the file.", "As HomeManager."),
    "HomeTrophies": ("Number of the ten competitions below that the home club won in that season.",
                     "Equals the count of 'Yes' in the ten *Home trophy flags in every row (the README says a "
                     "historical count). " + END_OF_SEASON),
    "AwayTrophies": ("As HomeTrophies, for the away club.", "Equals the count of 'Yes' in the ten *Away flags. "
                     + END_OF_SEASON),
    "HomeForm": ("Last 1-5 league results of the home club in this file before this match, newest first (W/D/L).",
                 "Rebuilt exactly from the file's own results: spans seasons, skips seasons outside the league. "
                 "Empty at a club's first match in the file. Pre-match, no leak; not used by any BQ."),
    "AwayForm": ("As HomeForm, for the away club.", "As HomeForm."),
    "H2HForm": ("Last 1-5 league meetings of the two clubs in this file before this match, newest first: "
                "H = today's home club won, A = today's away club won, D = draw.",
                "Rebuilt exactly from the file's own results. Empty when the clubs have not met before in the file. "
                "Not used by any BQ."),
    "VAR": ("Yes when VAR was in use for the match.",
            "Yes for every match from 2019-20, No before (the README says partial in 2019-20; the file is not)."),
}
for _cup, _name in _CUPS.items():
    for _side, _other in (("Home", "home"), ("Away", "away")):
        _note = ("No in every row. " if _cup == "IntercontinentalCup" else "") + END_OF_SEASON
        if _cup == "PremierLeague":
            _note += " 2024-25 flags Liverpool, as the file's own results do, against SeasonPosHome."
        MEANING[f"{_cup}{_side}"] = (f"Yes if the {_other} club won {_name} in that season.", _note)

# silver columns that silver.RENAME does not cover (Season, dates, ids, flags)
SILVER_EXTRA = {
    "Season": "season_id ('2000-01')", "Year": "match_date", "Month": "match_date", "Day": "match_date",
    "WeekDay": "weekday_mismatch (DQ-109)", "Time": "kickoff_local, kickoff_ts (UTC)", "Round": "round (in match_id)",
    "HomeTeam": "home_team, home_team_id", "AwayTeam": "away_team, away_team_id",
    "IsDerby": "is_derby", "VAR": "var_flag",
}


def silver_column(col: str) -> str:
    return SILVER_EXTRA.get(col) or silver.RENAME.get(col) or "dropped"


def _type(s: pd.Series) -> str:
    v = s.dropna()
    if pd.api.types.is_integer_dtype(s):
        return "integer"
    if pd.api.types.is_float_dtype(s):
        return "integer, written 1.0" if len(v) and (v % 1 == 0).all() else "decimal"
    if len(v) and set(v.astype(str)) <= {"Yes", "No"}:
        return "Yes/No"
    return "text"


def _seasons(sids: list[str], total: int) -> str:
    if not sids:
        return f"0/{total}"
    if len(sids) == total:
        return f"{total}/{total}"
    return f"{len(sids)}/{total}: {sids[0]}..{sids[-1]}"


def _values(s: pd.Series, kind: str) -> str:
    v = s.dropna()
    if not len(v):
        return ""
    if s.name in NAMES:
        return f"{v.nunique()} distinct"
    if kind.startswith("integer") or kind == "decimal":
        fmt = (lambda x: f"{x:g}")
        return f"{fmt(v.min())}..{fmt(v.max())}"
    if kind == "Yes/No":
        return f"Yes {int((v == 'Yes').sum()):,}"
    n = v.nunique()
    return ", ".join(map(str, v.unique())) if n <= 6 else f"{n} distinct"


def profile(raw: pd.DataFrame) -> pd.DataFrame:
    """One row per CSV column, in file order: type, % non-null, seasons with data, values."""
    sid = raw["Season"].astype(str).str.zfill(4).map(calendar.season_id)
    total = sid.nunique()
    rows = []
    for i, c in enumerate(raw.columns, 1):
        if c.startswith("_"):
            continue
        s = raw[c]                                   # read_csv already turns empty cells into NaN
        nn = s.notna()
        kind = _type(s)
        rows.append({"no": i, "column": c, "type": kind, "non_null_pct": round(100 * nn.mean(), 1),
                     "seasons": _seasons(sorted(sid[nn].unique()), total), "values": _values(s, kind)})
    return pd.DataFrame(rows)


def _cell(x) -> str:
    return str(x).replace("|", "\\|")


def render(prof: pd.DataFrame, source: dict) -> str:
    known = prof.column.isin(MEANING)
    kept = (prof.column.map(silver_column) != "dropped").sum()
    out = [
        "# Data dictionary · DS-01 Zenodo match CSV",
        "",
        f"- File: `{source['file']}`, {source['bytes']:,} bytes, SHA-256 `{source['sha256']}`.",
        f"- Shape: {source['rows']:,} rows x {len(prof)} columns; seasons {source['seasons']}.",
        "- Generated by `python -m pipelines.reporting.data_dictionary` from that file; edit meanings in "
        "`MEANING` of that module, not here.",
        "- Type: as `load_bronze` reads the CSV (`Season` forced to text). \"integer, written 1.0\" = whole numbers "
        "stored with a decimal point.",
        "- Non-null: share of rows with a value. Seasons: seasons with at least one value.",
        f"- Silver: the `silver.fact_match` column it becomes; {kept} of {len(prof)} columns are kept, the rest are "
        "dropped (not used by BQ-1..BQ-4, or end-of-season values that leak).",
        "- DQ-xxx: rules in `docs/dq-rules.md`; counts per run in `results/dq_report.csv`.",
    ]
    if not known.all():
        out.append(f"- Unclear: {', '.join(f'`{c}`' for c in prof.column[~known])} (not in `MEANING`).")
    out += ["", "| # | Column | Type | Non-null % | Seasons | Values | Meaning | Silver | Notes |",
            "|---|---|---|---|---|---|---|---|---|"]
    for r in prof.itertuples():
        meaning, note = MEANING.get(r.column, UNCLEAR)
        out.append("| " + " | ".join(_cell(x) for x in (
            r.no, f"`{r.column}`", r.type, f"{r.non_null_pct:.1f}", r.seasons, r.values, meaning,
            silver_column(r.column), note)) + " |")
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> Path:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--csv", type=Path, default=paths.data_dir() / "bronze" / "raw" / zenodo_matches.FILE_NAME)
    ap.add_argument("--out", type=Path, default=STARTER / "docs" / "data-dictionary.md")
    a = ap.parse_args(argv)
    if not a.csv.exists():
        raise SystemExit(f"{a.csv} missing: run python -m pipelines.ingestion.zenodo_matches first")
    raw = pd.read_csv(a.csv, dtype={"Season": str})             # same read as load_bronze
    data = a.csv.read_bytes()
    sids = sorted(raw["Season"].map(calendar.season_id).unique())
    source = {"file": a.csv.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
              "rows": len(raw), "seasons": f"{sids[0]}..{sids[-1]} ({len(sids)})"}
    a.out.write_text(render(profile(raw), source), encoding="utf-8")
    print(f"{a.out}: {raw.shape[1]} columns, {len(raw)} rows, sha256 {source['sha256'][:12]}...")
    return a.out


if __name__ == "__main__":
    main(sys.argv[1:])
