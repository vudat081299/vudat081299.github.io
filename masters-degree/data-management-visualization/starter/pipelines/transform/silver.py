"""bronze.zenodo_matches_raw -> silver.fact_match (1 row per match) and silver.fact_team_match (2 rows per match).

    python -m pipelines.transform.silver

Pure functions build_fact_match() / build_team_match(); main() only reads and writes Parquet.
dbt later: models/staging/stg_zenodo_matches.sql (rename + cast) and models/silver/fact_match.sql,
models/silver/fact_team_match.sql (UNION ALL of the home view and the away view).

Dropped on purpose: Season*/Qualification* columns (end-of-season table, would leak the future into
any analysis by date), trophy counts and the 20 cup columns (not used by BQ-1..BQ-4).
"""
from __future__ import annotations

import sys

import pandas as pd

from pipelines.common import calendar, io, teams

RENAME = {
    "HomeTeam": "home_team", "AwayTeam": "away_team", "HomeGoal": "home_goals", "AwayGoal": "away_goals",
    "Result": "result", "HomeGoal-HalfTime": "ht_home_goals", "AwayGoal-HalfTime": "ht_away_goals",
    "Result-HalfTime": "ht_result", "Attendance": "attendance_reported", "Referee": "referee",
    "HomeShot": "home_shots", "AwayShot": "away_shots", "HomeOnTargetShot": "home_sot",
    "AwayOnTargetShot": "away_sot", "HomeFoul": "home_fouls", "AwayFoul": "away_fouls",
    "HomeCorner": "home_corners", "AwayCorner": "away_corners", "HomeYellow": "home_yellow",
    "AwayYellow": "away_yellow", "HomeRed": "home_red", "AwayRed": "away_red", "XGHome": "xg_home",
    "XGAway": "xg_away", "HomeManager": "home_manager_src", "AwayManager": "away_manager_src",
}
COUNTS = ["home_goals", "away_goals", "ht_home_goals", "ht_away_goals", "home_shots", "away_shots", "home_sot",
          "away_sot", "home_fouls", "away_fouls", "home_corners", "away_corners", "home_yellow", "away_yellow",
          "home_red", "away_red"]
PROVENANCE = ["_source_id", "_ingested_at", "_run_id", "_schema_version", "_row_in_file"]


def build_fact_match(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(columns=RENAME)
    out = pd.DataFrame(index=df.index)
    out["season_id"] = df["Season"].map(calendar.season_id)
    out["match_date"] = pd.to_datetime(dict(year=df.Year, month=df.Month, day=df.Day))
    raw_time = df["Time"].astype(str)
    hhmm = raw_time.str.extract(r"^\s*(\d{1,2}):(\d{2})")          # one row reads '18:30:' -> repaired (DQ-108)
    out["kickoff_local"] = hhmm[0].str.zfill(2) + ":" + hhmm[1]
    out["kickoff_repaired"] = out.kickoff_local.notna() & ~raw_time.str.fullmatch(r"\d{2}:\d{2}")
    # the file's WeekDay against the date (DQ-109); from 2019-20 WeekDay and Time belong to other matches
    out["weekday_mismatch"] = df["WeekDay"].astype(str).str.strip().ne(out.match_date.dt.strftime("%a"))
    local = pd.to_datetime(out.match_date.dt.strftime("%Y-%m-%d") + " " + out.kickoff_local, errors="coerce")
    out["kickoff_ts"] = (local.dt.tz_localize("Europe/London", ambiguous="NaT", nonexistent="shift_forward")
                         .dt.tz_convert("UTC"))
    out["round"] = df["Round"].astype("Int64")
    for c in ("home_team", "away_team", "result", "ht_result", "referee", "home_manager_src", "away_manager_src"):
        out[c] = df[c]
    out["home_team_id"] = df.home_team.map(teams.team_id)
    out["away_team_id"] = df.away_team.map(teams.team_id)
    out["match_id"] = (out.season_id + "_" + out["round"].astype(str).str.zfill(2) + "_"
                       + out.home_team_id + "_" + out.away_team_id)
    for c in COUNTS:
        out[c] = df[c].astype("Int64")
    for c in ("xg_home", "xg_away"):
        out[c] = df[c].astype("Float64")               # NULL stays NULL, never 0.0
    out["attendance_reported"] = df["attendance_reported"].astype("Int64")
    out["is_derby"] = df["IsDerby"].eq("Yes")
    out["var_flag"] = df["VAR"].eq("Yes")
    out["era"] = calendar.era(out.season_id)
    out["crowd_regime"] = calendar.crowd_regime(out.match_date)
    out["fanless_window"] = out.crowd_regime.ne("normal")
    for c in PROVENANCE:
        out[c] = df[c]
    first = ["match_id", "season_id", "era", "match_date", "kickoff_ts", "round", "home_team", "away_team"]
    out = out[first + [c for c in out.columns if c not in first]]
    return out.sort_values(["kickoff_ts", "match_id"], kind="stable").reset_index(drop=True)


def build_team_match(fact: pd.DataFrame) -> pd.DataFrame:
    """Long table: one row per (match, team). *_for = this team, *_against = the opponent."""
    keep = ["match_id", "season_id", "era", "match_date", "kickoff_ts", "round", "referee", "crowd_regime",
            "fanless_window", "is_derby"]
    sides = []
    for me, op, is_home in (("home", "away", True), ("away", "home", False)):
        s = fact[keep].copy()
        s["team"], s["opponent"], s["is_home"] = fact[f"{me}_team"], fact[f"{op}_team"], is_home
        s["team_id"] = fact[f"{me}_team_id"]
        for metric, src in (("goals", "goals"), ("shots", "shots"), ("sot", "sot"), ("fouls", "fouls"),
                            ("corners", "corners"), ("yellow", "yellow"), ("red", "red")):
            s[f"{metric}_for"] = fact[f"{me}_{src}"]
            s[f"{metric}_against"] = fact[f"{op}_{src}"]
        s["xg_for"], s["xg_against"] = fact[f"xg_{me}"], fact[f"xg_{op}"]
        s["manager_src"] = fact[f"{me}_manager_src"]
        sides.append(s)
    tm = pd.concat(sides, ignore_index=True)
    tm["gd"] = tm.goals_for - tm.goals_against
    tm["xgd"] = tm.xg_for - tm.xg_against
    tm["outcome"] = pd.Series(pd.NA, index=tm.index, dtype="object")
    tm.loc[tm.gd > 0, "outcome"], tm.loc[tm.gd == 0, "outcome"], tm.loc[tm.gd < 0, "outcome"] = "W", "D", "L"
    tm["points"] = tm.outcome.map({"W": 3, "D": 1, "L": 0}).astype("Int64")
    tm = tm.sort_values(["season_id", "team", "kickoff_ts", "match_id"], kind="stable")
    tm["team_match_no"] = tm.groupby(["season_id", "team"]).cumcount() + 1
    return tm.reset_index(drop=True)


def main(argv: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = io.read("bronze", "zenodo_matches_raw")
    fact = build_fact_match(raw)
    tm = build_team_match(fact)
    io.write(fact, "silver", "fact_match")
    io.write(tm, "silver", "fact_team_match")
    print(f"silver.fact_match {len(fact)} rows, silver.fact_team_match {len(tm)} rows")
    return fact, tm


if __name__ == "__main__":
    main(sys.argv[1:])
