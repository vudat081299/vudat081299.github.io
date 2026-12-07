# DQ issues

One entry per rule that fired on the real file, plus DQ-301. Rule definitions: `docs/dq-rules.md`.
Counts: `results/dq_report.csv` (rows in `results/dq_rows.csv`, DQ-201 detail in `results/manager_crosscheck_*.csv`,
DQ-301 per season in `results/xg_season_check.csv`), run_id in `results/run_meta.json`.
Rules with 0 violations on this run: DQ-001..DQ-010, DQ-105, DQ-202.
Handling words: block (stop before gold), flag (keep rows, count), quarantine column (drop the column in failing seasons), fix in silver.

## DQ-101 · shots on target > shots

- Symptom: a side has more shots on target than shots.
- Count: 3 matches (2000-01: 2, 2021-22: 1). One 2000-01 row has 0 home shots and 5 home shots on target.
- Impact: none on a BQ result; shots are not a BQ-1 axis, shots on target are (BQ-1 variant A).
- Cause: recording error in the source (hypothesis); which of the two numbers is wrong is not known.
- Handling: flag; rows kept.

## DQ-102 · goals > shots on target

- Symptom: a side scores more goals than it has shots on target.
- Count: 51 matches across 23 seasons (1-3 per season).
- Impact: BQ-1 (goals and shots on target are both axes); a few matches may look unusual for this reason.
- Cause: own goals count as goals but not as shots (confirmed as a mechanism); per-match own goals are not in the file, so not checked match by match.
- Handling: flag; rows kept.

## DQ-103 · xG null before 2019-20

- Symptom: no xG in 2000-01..2017-18; 2018-19 has xG for 197 of 380 matches (183 null).
- Count: 7,023 matches.
- Impact: BQ-1 variant B and BQ-3 xG difference cannot use these seasons.
- Cause: the source has no xG for those seasons (confirmed: the columns are empty, not zero).
- Handling: flag; xG stays NULL, never 0.

## DQ-104 · attendance > 0 behind closed doors

- Symptom: crowds of up to 63,328 recorded for matches played behind closed doors.
- Count: 86 matches, all 2019-20 (86 of its 92 closed-doors matches).
- Impact: BQ-4 if crowd status were read from Attendance; it is not.
- Cause: the source filled Attendance for the June-July 2020 restart (confirmed against the crowd calendar, `docs/data-card.md`).
- Handling: flag; crowd status taken from the date calendar (`calendar.crowd_regime`); Attendance used by no BQ (L-07).

## DQ-106 · attendance copied from the previous row

- Symptom: the same non-zero crowd as the previous row of the file, at another ground.
- Count: 521 matches (2009-10: 3, 2019-20: 172, 2020-21: 7, 2021-22: 34, 2023-24: 83, 2024-25: 110, 2025-26: 112).
- Impact: none; Attendance is used by no BQ.
- Cause: values carried down during the source's data entry (hypothesis).
- Handling: flag; Attendance not used (L-07).

## DQ-107 · 3 or more red cards for one team

- Symptom: one team with 3 red cards in a match.
- Count: 1 match (2004-05).
- Impact: BQ-1 (cards axis) and BQ-2 red cards: one large value for one referee.
- Cause: plausibly a real event (hypothesis); not yet checked against a match report.
- Handling: flag; row kept until a match report says otherwise.

## DQ-108 · kickoff time not HH:MM

- Symptom: kickoff written `18:30:` in the file.
- Count: 1 match (2012-13).
- Impact: without repair DQ-004 blocks the run.
- Cause: typing error in the source (confirmed: trailing colon).
- Handling: fix in silver (`18:30`, `kickoff_repaired = true`) and count.

## WeekDay and Time belong to other matches from 2019-20 (no rule)

- Symptom: `WeekDay` is not the weekday of Year/Month/Day; the offset is spread over 1..6 days, so it is not a time-zone slip.
- Count: 1,849 matches: 1,843 from 2019-20 (229..300 per season), 6 before.
- Second source, checked once (football-data.co.uk `E0.csv`, 2019-20..2025-26): dates and scores agree for all 2,660 matches; `Time` agrees for only 10-24 % of the matches of a season (2022-23: 37 of 380), with no common offset.
- Cause: from 2019-20 `WeekDay` and `Time` belong to other matches, like xG (DQ-301); why is unknown.
- Impact: no BQ reads `WeekDay` or the order of matches within a date. BQ-4 checks its boundaries after each match date; a team plays at most once a day, so BQ-3 needs only the date.
- Handling: none in the pipeline; no BQ reads the two columns, and football-data.co.uk is not a pipeline source. Silver keeps `kickoff_ts` only for display.

## DQ-201 · manager change in season: Zenodo disagrees with Wikipedia

- Symptom: team-seasons where the Zenodo manager columns and Wikipedia disagree on "changed manager in season".
- Count: 137 of 520 team-seasons. Wikipedia: 195 in-season events, 18 found in Zenodo. Zenodo: 168 changes, all at the first match of a calendar year, 18 confirmed by Wikipedia.
- Impact: BQ-3 manager events.
- Cause: Zenodo appears to update manager names once per calendar year, not on the real date (hypothesis, consistent with 168 of 168 changes at a new year).
- Handling: flag; BQ-3 uses Wikipedia dates only (`silver.manager_events`); Wikipedia coverage limits in L-04.

## DQ-301 · xG not plausible per season

- Symptom: xG present for every match from 2019-20, but it does not track the match.
- Count: 2,660 matches = 7 seasons x 380 (2019-20..2025-26).
- Evidence: r(xG, goals) 0.009..0.090 and r(xG, shots on target) 0.002..0.068 per season, team-match level, against 0.558 and 0.647 in 2018-19.
- Evidence: 162..311 distinct (xG home, xG away) pairs per season of 380 matches (`results/eda/xg_by_season.csv`).
- Impact: BQ-1 variant B and BQ-3 xG difference have no usable season; "high xG" in BQ-1 is answered with shots on target (L-08).
- Cause: confirmed that xG pairs do not belong to their match (repeated or swapped across matches); why is unknown (hypothesis: a join or ordering error in the source).
- Handling: quarantine column: the run continues to gold; xG is dropped in failing seasons. 2018-19 is plausible but below 95 % coverage, so it is not used either.
- Follow-up: report to the dataset author; a second xG source would re-enable variant B (add it as a new source).

## Observed in EDA, no rule yet

- Shots on target step: per-match total 14.24 in 2012-13, 8.92 in 2013-14, 8.37..9.87 since; shots rise across the same step (`docs/eda-findings.md`).
- Impact: BQ-1 shots-on-target axis; absorbed by robust z within season, but raw values must not be pooled across 2013-14.
- Cause: change of definition or supplier in the source (hypothesis).
- Handling: none yet; candidate warn rule on the season mean of shots on target / shots.

- `Round` is not a matchweek from 2019-20 (24..35 distinct values per season, a team up to 5 times in one Round): ordering uses the date, never Round.
- Season* columns of 2024-25 hold the 2023-24 final table; end-of-season columns disagree with the file's own results in 21 club-seasons: silver drops them (leakage and wrong).
