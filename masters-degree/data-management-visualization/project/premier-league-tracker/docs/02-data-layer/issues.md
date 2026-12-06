# 🩺 DL-08 · DQ Issue Log
> Record confirmed vs. hypothesized root causes; promote structural caveats to `docs/01-problem-framing/limitations.md` (`L-xx`).
> Counts are measured on DS-01 `EPL_Match_Data_2000_2026.csv` (`9,880` rows, `85` cols). Each new DQI has one query in [Reproduce](#-reproduce) for its headline counts. `REQ-xx` = requirement for `03-architecture` (and `04-dashboard`), defined once in [`data-model.md` → Required changes](data-model.md#-required-changes); the `DQ-xxx` rule in `contracts/dq-rules.yaml` checks it.

| ID | Date | Dataset | Symptom | Impact | Root Cause | Status | Owner |
|---|---|---|---|---|---|---|---|
| DQI-001 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | `XGHome` has `7,022` nulls (`71.1%`), `XGAway` has `7,023` nulls (`182–183` nulls inside `2018-19`..`2025-26`, all of them in `2018-19`; `2019-20`..`2025-26` have `0` nulls; including `1` asymmetric row `2018-19_cardiff_arsenal` where `XGHome` is present and `XGAway` is null) | Naive averaging or imputation biases `BQ-1` Z-scores and era comparisons | confirmed: pre-`2018-19` nullable epoch (`6,840` rows) plus `183` missing matches inside `2018-19` (coverage `395/760` team-matches); keep `NULL` (`DQ-005`, `DQ-006`). Corrected 2026-12-06: the non-null xG is not usable either (`DQI-008`), so `BQ-1` does not use xG (`REQ-01`, `DQ-016`) | open | 02-data-layer |
| DQI-002 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Columns `32–51` (`SeasonPos*..QualificationOrRelegation*`) and `66–85` (trophy flags) contain end-of-season outcomes repeated on every match row (`0` nulls in `9,880` rows) | Including these in `fact_match` duplicates season data `38×` and leaks future outcomes into match analytics | confirmed: upstream Zenodo CSV joins season-end standings onto every match row; mitigated by isolating into `silver.fact_team_season_summary`. The W/D/L/GF/GA values themselves contradict the results in `25` club-seasons: see `DQI-009` | mitigated | 02-data-layer |
| DQI-003 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Raw CSV lacks `ManagerStartDate`, `HomeAdvantageIndex`, and `var_incidents`/`var_outcome` (`VAR` is only `'Yes'`/`'No'`) | Part 1 column names do not exist verbatim in raw file | confirmed: verified against Zenodo CSV header (`85` cols); compute `home_advantage_index` in `gold.bq4_home_advantage_sprt`. Corrected 2026-12-06: manager start dates cannot be derived from Zenodo `HomeManager`/`AwayManager` (`DQI-007`); take them from `DS-08` Wikipedia managerial changes into `silver.dim_manager_tenure` (`REQ-03`, `REQ-04`; `DQ-018`) | mitigated | 02-data-layer → 03-architecture |
| DQI-004 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | `Attendance == 0` occurs in `6` matches of `2019-20` and `357` of `380` matches in `2020-21` (`23` matches in `2020-21` had partial crowds) | `BQ-4` fanless sample: `attendance == 0` is not a closed-doors rule; against `crowd_regime` it misclassifies `148` matches (`DQI-013`) | confirmed: Project Restart (`2019-20`) and limited-crowd windows (`2020-21`). Corrected 2026-12-06: all `92` restart matches of `2019-20` were behind closed doors but `86` carry `Attendance > 0`. Fix: `crowd_regime` from a dated calendar (`DQI-013`, `REQ-07`; `DQ-026`) | mitigated | 02-data-layer → 03-architecture |
| DQI-005 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Row `4838` (`2012-13`, `2013-03-02 Southampton vs QPR`) has trailing colon `'18:30:'` in `Time` | Strict `HH:MM` regex quarantines a valid match, leaving `2012-13` with `379` instead of `380` rows | confirmed: upstream Zenodo CSV punctuation typo; Bronze schema accepts `HH:MM:?` to preserve raw record and `silver.fact_match` normalizes with `RTRIM(Time, ':')` | mitigated | 02-data-layer |
| DQI-006 | 2026-12-03 | `silver.fact_match` | `3` matches (`2000-01_coventry_tottenham`, `2000-01_bradford_charlton`, `2021-22_newcastle_west_ham`) have `shots_on_target > shots` in raw CSV | Hard `severity: error` check blocks Gold WAP promotion on valid historical matches | confirmed: upstream Zenodo CSV shot-stat anomaly; split into `severity: warn` test (`dbt/tests/test_shots_on_target_exceed_shots.sql`, rule `DQ-013`) while keeping core validity checks as `error` | mitigated | 02-data-layer |
| DQI-007 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`HomeManager`, `AwayManager`) | A team's manager name changes `199` times, and `199/199` changes fall on the team's first PL match of a calendar year: `168` in-season changes (all in January) and `31` at a club's return to the league (`0` at a season boundary of a continuing club). `0` in-season changes in `2024-25` and `2025-26`. Pre-season appointments are back-dated too: Zenodo often shows the incoming manager from the previous January. Against `DS-08` Wikipedia (in-season event = `vacancy_date` after the team's first and on or before its last match of the season): `195` events; only `4` of the `168` Zenodo changes fall on the team's first match on or after a `DS-08` `appointment_date` | `BQ-3`: `silver.dim_manager_tenure` derives `tenure_start_date` from these columns, so every in-season manager event is placed at the team's first January match or is missing; the CUSUM-break-vs-manager-change overlay is wrong | confirmed (pattern `199/199`); cause hypothesis: the source refreshes manager names once per calendar year. Fix: `REQ-03` (ingest `DS-08`, pinned by `revision_id`), `REQ-04` (tenures and manager changes from `DS-08`; BQ-3 reads no Zenodo manager column), `REQ-05` (`gold.bq3_team_cusum`); tenure boundaries gated by `DQ-018` (error). If 01 rejects `DS-08` as a second source (Q-08), BQ-3 drops the manager overlay | mitigated | 03-architecture (fix) · 02-data-layer (DS-08, rules) |
| DQI-008 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`XGHome`, `XGAway`) | From `2019-20` xG is present for every match (`760/760` team-matches per season) but is not attributable to its match: team-match `corr(xG, goals)` = `0.009..0.090` and `corr(xG, shots on target)` = `0.002..0.068` per season in `2019-20`..`2025-26`, against `0.558` and `0.647` in `2018-19`. No other pairing tested (other matches by file order, reverse fixture, home/away swap, same fixture in the next or previous season) explains the values either. `2018-19` is plausible but covers `395/760` team-matches (`0.520`). `0` of `26` seasons pass the usability test (coverage `>= 0.95` and both correlations `>= 0.3`) | `BQ-1`: `gold.bq1_match_outliers` uses `xg_total` whenever `has_xg_data` (both xG non-null), i.e. on `2,857` matches = `197` in `2018-19` + `2,660` in `2019-20`..`2025-26`, none of them usable | confirmed: values present but not attributable to their match; not a missing-data problem; origin unknown. Fix: `REQ-01` (`BQ-1` does not use xG in any season; keep raw xG in silver, never impute), `REQ-13` (`dataset_meta` badge); `DQ-016` (error). Shots on target as a replacement axis: Q-04 | mitigated | 03-architecture (fix) · 02-data-layer (rules) |
| DQI-009 | 2026-12-06 | `silver.fact_team_season_summary` (raw `Season{Win,Draw,Loss,GF,GA,Pos,Points}{Home,Away}`) | W/D/L/GF/GA contradict the club's own results in `25` club-seasons: `2024-25` all `20` (raw home side; most rows hold the club's `2023-24` line), `2001-02`, `2002-03`, `2003-04` one each, `2009-10` two | No BQ reads these columns. Any standings table built on them is wrong; `2024-25` shows the `2023-24` table | confirmed (computed from `HomeGoal`/`AwayGoal`); cause hypothesis: stale merge of the season table in the source. Do not serve the raw `Season*` columns; if `fact_team_season_summary` is served, compute it from `fact_team_match` (`REQ-06`, advisory) | open | 03-architecture (advisory) |
| DQI-010 | 2026-12-06 | `silver.fact_match` (`round_num` ← `Round`) | From `2019-20` `Round` is not a matchweek: `24..35` distinct values per season (`38` expected) and one team plays up to `5` matches in one `Round`; all `26` seasons have a team twice in one `Round` | No BQ reads `round_num`. Ordering or bucketing by it would scramble the `BQ-3` / `BQ-4` sequences | confirmed; cause unknown. Do not order, partition or bucket by `round_num`; order by `(match_date, kickoff_ts, match_id)` and number a team's matches with `team_match_no` (`REQ-08`) | mitigated | 03-architecture |
| DQI-011 | 2026-12-06 | `silver.fact_match` (`week_day` ← `WeekDay`, `kickoff_ts` ← `Time`) | `WeekDay` disagrees with the date in `1,849` rows (`6` before `2019-20`). From `2019-20` `Time` follows `WeekDay`, not the date: Tue–Thu kickoffs before `17:00` outside holiday dates = `200` by date vs `5` by `WeekDay` (`3` by date in the `19` seasons before) | No BQ reads `week_day`. Dates pass all checks; from `2019-20` a kickoff time may belong to another match | confirmed; hypothesis: same source error as `DQI-008`. Do not serve `week_day` or order by it; `kickoff_ts` only as a tie-break after `match_date` (`REQ-09`, advisory) | open | 03-architecture (advisory) |
| DQI-012 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`Attendance`) | `521` rows repeat the non-zero `Attendance` of the previous file row for another home club; `7` of them (`2020-21`) are official cap values in the `limited` windows and are real; `514` remain | No BQ reads `Attendance` as a crowd size (`BQ-4` uses `crowd_regime`, `DQI-013`) | confirmed (`0` repeats at the same stadium); cause hypothesis: values carried down during data entry. Do not serve `Attendance` as a crowd size | open | 03-architecture (advisory) |
| DQI-013 | 2026-12-06 | `silver.fact_match` (`is_closed_doors` ← `Attendance`) | All `92` matches from `2020-06-17` to `2020-07-26` (`2019-20` restart) were played behind closed doors, but `86` carry `Attendance > 0`. In `2020-21` outside the two crowd windows: `295` matches, all `0`. Inside the December window `2020-12-02..2021-01-03` (`65` matches, `60` with `0`) and the May window `2021-05-17..2021-05-23` (`20` matches, `2` with `0`) a `0` does not mean closed doors: the official record shows `2,000` fans at a December match the file records as `0` ([everton v chelsea 2020-12-12](https://premierleague.com/match/59008)), and fans at a May match recorded as `0` ([sheffield_united v burnley 2021-05-23](https://premierleague.com/match/59273)) | `BQ-4`: `is_closed_doors = (attendance == 0)` misses `86` closed-doors restart matches and flags `62` `limited` matches (`148` disagreements), so the fanless SPRT sample is wrong | confirmed. The file cannot tell a real `0` from an unrecorded crowd inside the windows. Fix: `REQ-07` (`crowd_regime` on `silver.fact_match` from the match date only: `limited` in both windows, `closed_doors` for the `2019-20` restart and the rest of `2020-21`, `normal` otherwise; gives `closed_doors` `387`, `limited` `85`, `normal` `9,408`; `is_closed_doors = (crowd_regime = 'closed_doors')`; `limited` in `BQ-4`: Q-03); `DQ-026` (error) | mitigated | 03-architecture (fix) · 02-data-layer (calendar windows, rules) |
| DQI-014 | 2026-12-06 | `silver.fact_match` (`*_shots_on_target`) | Shots on target drop by a step between `2012-13` and `2013-14`: `14.24` → `8.92` per match while shots stay at `25.14` → `26.88`; share on target `0.566` → `0.332` (every other season-to-season change `<= 0.057`) | `BQ-1` scores goals, shots on target, cards and fouls (Part 1; xG excluded, `DQI-008`). Shots on target pooled across seasons would make pre-`2013-14` matches look anomalous | confirmed discontinuity; cause hypothesis: change of definition or data supplier in the source. Fix: `REQ-02` (add the shots-on-target and fouls axes to `gold.bq1_match_outliers`, every axis standardised by z/IQR within season, never pooled across `2013-14`); `DQ-027` (warn) | mitigated | 03-architecture (fix) · 02-data-layer (rule) |

## 🔁 Corrections to DQI-001..006 (2026-12-06)

- DQI-001: the `182–183` later-season nulls are all in `2018-19`; non-null xG from `2019-20` is not attributable to its match (`DQI-008`), so `has_xg_data` is not a usability gate.
- DQI-002: the season columns are repeated on every match row, not only Round 1 rows (`0` nulls in `SeasonPosHome`, `SeasonPointsAway`, `PremierLeagueHome`, `HomeTrophies`).
- DQI-003: start dates move from "derived from Zenodo" to `DS-08`, because Zenodo manager names change only at a new calendar year (`DQI-007`); mitigated by `REQ-03`/`REQ-04` (`DQ-018`).
- DQI-004: counts confirmed (`6`, `357`, `23`); the mitigation `is_closed_doors = (attendance == 0)` is wrong: it misses `86` restart matches and flags `62` `limited` matches (`148`, `DQI-013`); mitigated by `crowd_regime` (`REQ-07`, `DQ-026`).
- DQI-005, DQI-006: re-measured, unchanged (`row_num 4838`; the same `3` `match_id`s). `DQ-003` in `contracts/dq-rules.yaml` no longer lists the shots-on-target clause; it lives in `DQ-013` (`warn`), as implemented.
- Checked with no defect found: score vs `Result` (`0`), half-time score vs `Result-HalfTime` (`0`), half-time goals > full-time (`0`), duplicate fixtures (`0`), `380` matches per season and `19` home + `19` away per club-season (`0` violations), referee spelling variants (`85` distinct names, `0` pairs within `2` edits, `DQ-028`), manager and team name variants (`0` pairs).

## 🧪 Reproduce

DuckDB, raw column names, every value read as text. Run the setup once, then any query.

```sql
-- setup: one view over the CSV, file order kept as row_num (1-based data row)
CREATE OR REPLACE VIEW raw AS
SELECT *, row_number() OVER () AS row_num,
       make_date(Year::INT, Month::INT, Day::INT) AS d
FROM read_csv_auto('EPL_Match_Data_2000_2026.csv', all_varchar = true);
-- DS-08 parsed rows (bronze.wiki_manager_changes; column team = Zenodo club name via contracts/sources.yaml team_map), used only by the DQI-007 query
CREATE OR REPLACE VIEW ds08 AS SELECT * FROM read_parquet('wiki_manager_changes.parquet');
```

DQI-007 · Zenodo manager changes, and against `DS-08` (`199`, `199`, `168`, `168` in January, `0` in `2024-25`/`2025-26`, `0` at a continuing club's season boundary, `31` at a return, `195` `DS-08` events, exact placement `4`):

```sql
WITH tm AS (
  SELECT Season, d, Time, row_num, HomeTeam AS team, HomeManager AS mgr FROM raw
  UNION ALL SELECT Season, d, Time, row_num, AwayTeam, AwayManager FROM raw),
sn AS (SELECT Season, row_number() OVER (ORDER BY Season) AS k FROM (SELECT DISTINCT Season FROM raw)),
s AS (
  SELECT tm.*, sn.k, lag(mgr) OVER w AS prev_mgr, lag(sn.k) OVER w AS prev_k,
         d = min(d) OVER (PARTITION BY team, year(d)) AS first_match_of_year
  FROM tm JOIN sn USING (Season) WINDOW w AS (PARTITION BY team ORDER BY d, Time, row_num)),
zch AS (SELECT * FROM s WHERE mgr <> prev_mgr),
cs AS (SELECT Season, team, min(d) AS first_d, max(d) AS last_d FROM tm GROUP BY ALL),
ev AS (SELECT w.* FROM ds08 w JOIN cs ON cs.team = w.team AND cs.Season = w.season_id[3:4] || w.season_id[6:7]
       WHERE w.vacancy_date::DATE > cs.first_d AND w.vacancy_date::DATE <= cs.last_d),
first_on_or_after_app AS (
  SELECT w.team, min(t.d) AS d FROM ds08 w JOIN tm t ON t.team = w.team AND t.d >= w.appointment_date::DATE
  GROUP BY w.team, w.appointment_date)
SELECT count(*) AS changes,
       count(*) FILTER (WHERE first_match_of_year) AS at_first_match_of_year,
       count(*) FILTER (WHERE k = prev_k) AS in_season,
       count(*) FILTER (WHERE k = prev_k AND month(d) = 1) AS in_season_in_january,
       count(*) FILTER (WHERE k = prev_k AND Season IN ('2425', '2526')) AS in_season_2024_26,
       count(*) FILTER (WHERE k = prev_k + 1) AS at_boundary_continuing_club,
       count(*) FILTER (WHERE k > prev_k + 1) AS at_return_to_league,
       (SELECT count(*) FROM ev) AS ds08_in_season_events,
       count(*) FILTER (WHERE k = prev_k AND EXISTS (
          SELECT 1 FROM first_on_or_after_app f WHERE f.team = zch.team AND f.d = zch.d)) AS exact_placement
FROM zch;
```

DQI-008 · xG usability per season (`is_xg_usable` false for every season; matches with both xG `197` in `2018-19`, `380` per season after). Coverage `>= 0.95` keeps a partial, self-selected season out; `0.3` is about half the `2018-19` correlations.

```sql
WITH tm AS (
  SELECT Season, XGHome::DOUBLE AS xg, HomeGoal::DOUBLE AS g, HomeOnTargetShot::DOUBLE AS sot FROM raw
  UNION ALL SELECT Season, XGAway::DOUBLE, AwayGoal::DOUBLE, AwayOnTargetShot::DOUBLE FROM raw),
m AS (SELECT Season, count(*) FILTER (WHERE XGHome IS NOT NULL AND XGAway IS NOT NULL) AS matches_with_both_xg FROM raw GROUP BY 1)
SELECT Season, count(*) AS team_matches, count(xg) AS with_xg,
       round(count(xg) / count(*), 3) AS coverage,
       round(corr(xg, g), 3) AS r_xg_goals, round(corr(xg, sot), 3) AS r_xg_sot,
       coalesce(count(xg) / count(*) >= 0.95 AND corr(xg, g) >= 0.3 AND corr(xg, sot) >= 0.3, false) AS is_xg_usable,
       any_value(m.matches_with_both_xg) AS matches_with_both_xg
FROM tm JOIN m USING (Season) WHERE Season >= '1718' GROUP BY 1 ORDER BY 1;
```

DQI-009 · end-of-season columns vs own results (`0102` 1, `0203` 1, `0304` 1, `0910` 2, `2425` 20 club-seasons):

```sql
WITH side AS (
  SELECT Season, HomeTeam AS team, 'home' AS side, SeasonWinHome::DOUBLE::INT AS w, SeasonDrawHome::DOUBLE::INT AS dr,
         SeasonLossHome::DOUBLE::INT AS l, SeasonGFHome::DOUBLE::INT AS gf, SeasonGAHome::DOUBLE::INT AS ga FROM raw
  UNION ALL
  SELECT Season, AwayTeam, 'away', SeasonWinAway::DOUBLE::INT, SeasonDrawAway::DOUBLE::INT,
         SeasonLossAway::DOUBLE::INT, SeasonGFAway::DOUBLE::INT, SeasonGAAway::DOUBLE::INT FROM raw),
res AS (
  SELECT Season, team, sum((gf > ga)::INT)::INT AS w, sum((gf = ga)::INT)::INT AS dr, sum((gf < ga)::INT)::INT AS l,
         sum(gf)::INT AS gf, sum(ga)::INT AS ga
  FROM (SELECT Season, HomeTeam AS team, HomeGoal::INT AS gf, AwayGoal::INT AS ga FROM raw
        UNION ALL SELECT Season, AwayTeam, AwayGoal::INT, HomeGoal::INT FROM raw) GROUP BY ALL)
SELECT s.Season, count(DISTINCT s.team) AS club_seasons, count(*) AS side_rows,
       string_agg(DISTINCT s.side, ',') AS sides,
       count(*) FILTER (WHERE (s.w, s.dr, s.l, s.gf, s.ga) = (p.w, p.dr, p.l, p.gf, p.ga)) AS equal_to_previous_season
FROM side s
JOIN res r USING (Season, team)
LEFT JOIN res p ON p.team = s.team
     AND p.Season = lpad((s.Season[1:2]::INT - 1)::VARCHAR, 2, '0') || s.Season[1:2]
WHERE (s.w, s.dr, s.l, s.gf, s.ga) IS DISTINCT FROM (r.w, r.dr, r.l, r.gf, r.ga)
GROUP BY 1 ORDER BY 1;
```

DQI-010 · `Round` per season (`38` distinct and `0` team-round repeats expected):

```sql
WITH t AS (
  SELECT Season, Round::DOUBLE::INT AS rnd, HomeTeam AS team FROM raw
  UNION ALL SELECT Season, Round::DOUBLE::INT, AwayTeam FROM raw),
k AS (SELECT Season, rnd, team, count(*) AS n FROM t GROUP BY ALL)
SELECT Season, count(DISTINCT rnd) AS distinct_rounds, max(n) AS max_matches_of_one_team_in_one_round,
       count(*) FILTER (WHERE n > 1) AS team_round_repeats
FROM k GROUP BY 1 ORDER BY 1;
```

DQI-011 · `WeekDay` and `Time` vs the date:

```sql
SELECT Season,
       count(*) FILTER (WHERE WeekDay <> strftime(d, '%a')) AS weekday_mismatch,
       count(*) FILTER (WHERE strftime(d, '%a') IN ('Tue', 'Wed', 'Thu') AND rtrim(Time, ':') < '17:00'
                          AND NOT (month(d) = 12 AND day(d) >= 26) AND NOT (month(d) = 1 AND day(d) <= 3)
                          AND NOT (year(d) = 2020 AND month(d) IN (6, 7))) AS midweek_daytime_by_date,
       count(*) FILTER (WHERE WeekDay IN ('Tue', 'Wed', 'Thu') AND rtrim(Time, ':') < '17:00'
                          AND NOT (month(d) = 12 AND day(d) >= 26) AND NOT (month(d) = 1 AND day(d) <= 3)
                          AND NOT (year(d) = 2020 AND month(d) IN (6, 7))) AS midweek_daytime_by_weekday
FROM raw GROUP BY 1 ORDER BY 1;
```

DQI-012 · attendance repeated from the previous row:

```sql
WITH a AS (
  SELECT Season, d, HomeTeam, Attendance::DOUBLE AS att,
         lag(Attendance::DOUBLE) OVER (ORDER BY row_num) AS prev_att,
         lag(HomeTeam) OVER (ORDER BY row_num) AS prev_home
  FROM raw)
SELECT Season, count(*) AS same_as_previous_row,
       count(*) FILTER (WHERE d BETWEEN DATE '2020-12-02' AND DATE '2021-01-03'
                           OR d BETWEEN DATE '2021-05-17' AND DATE '2021-05-23') AS official_cap_value
FROM a WHERE att > 0 AND att = prev_att AND HomeTeam <> prev_home
GROUP BY 1 ORDER BY 1;
```

DQI-013 · attendance per crowd window and `crowd_regime` (`closed_doors` `92` + `295` = `387`, `limited` `65` + `20` = `85`, `normal` `9,408`; disagreements with `attendance == 0`: `86` + `60` + `2` = `148`):

```sql
WITH r AS (
  SELECT *, CASE WHEN d BETWEEN DATE '2020-06-17' AND DATE '2020-07-26' THEN '1 restart 2019-20'
                 WHEN d BETWEEN DATE '2020-12-02' AND DATE '2021-01-03' THEN '3 December window'
                 WHEN d BETWEEN DATE '2021-05-17' AND DATE '2021-05-23' THEN '4 May window'
                 WHEN d BETWEEN DATE '2020-06-17' AND DATE '2021-05-23' THEN '2 rest of 2020-21'
                 ELSE '5 other' END AS crowd_window
  FROM raw),
c AS (
  SELECT *, CASE WHEN crowd_window IN ('3 December window', '4 May window') THEN 'limited'
                 WHEN crowd_window = '5 other' THEN 'normal' ELSE 'closed_doors' END AS crowd_regime
  FROM r)
SELECT crowd_window, crowd_regime, count(*) AS matches,
       count(*) FILTER (WHERE Attendance::DOUBLE = 0) AS attendance_zero,
       count(*) FILTER (WHERE Attendance::DOUBLE > 0) AS attendance_positive,
       count(*) FILTER (WHERE (crowd_regime = 'closed_doors') <> (Attendance::DOUBLE = 0)) AS disagree_with_attendance_zero
FROM c GROUP BY ALL ORDER BY 1;
```

DQI-014 · shots on target per season:

```sql
SELECT Season,
       round(avg(HomeOnTargetShot::DOUBLE + AwayOnTargetShot::DOUBLE), 2) AS sot_per_match,
       round(avg(HomeShot::DOUBLE + AwayShot::DOUBLE), 2) AS shots_per_match,
       round(sum(HomeOnTargetShot::DOUBLE + AwayOnTargetShot::DOUBLE)
             / sum(HomeShot::DOUBLE + AwayShot::DOUBLE), 3) AS sot_share
FROM raw GROUP BY 1 ORDER BY 1;
```
