# 🩺 DL-08 · DQ Issue Log
> Record confirmed vs. hypothesized root causes; promote structural caveats to `docs/01-problem-framing/limitations.md` (`L-xx`).
> Counts are measured on DS-01 `EPL_Match_Data_2000_2026.csv` (`9,880` rows, `85` cols). Each new DQI has a query in [Reproduce](#-reproduce). `REQ-xx` = requirement for `03-architecture` (and `04-dashboard`), defined once in [`data-model.md` → Required changes](data-model.md#-required-changes); the `DQ-xxx` rule in `contracts/dq-rules.yaml` checks it.

| ID | Date | Dataset | Symptom | Impact | Root Cause | Status | Owner |
|---|---|---|---|---|---|---|---|
| DQI-001 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | `XGHome` has `7,022` nulls (`71.1%`), `XGAway` has `7,023` nulls (`182–183` nulls inside `2018-19`..`2025-26`, all of them in `2018-19`; `2019-20`..`2025-26` have `0` nulls; including `1` asymmetric row `2018-19_cardiff_arsenal` where `XGHome` is present and `XGAway` is null) | Naive averaging or imputation biases `BQ-1` Z-scores and era comparisons | confirmed: pre-`2018-19` nullable epoch (`6,840` rows) plus `183` missing matches inside `2018-19` (coverage `395/760` team-matches); keep `NULL` (`DQ-005`, `DQ-006`). Corrected 2026-12-06: `has_xg_data` is not a sufficient gate because the non-null xG is not usable either (`DQI-008`); gate `BQ-1` on season-level usability (`REQ-01`; `DQ-015`, `DQ-016`) | open | 02-data-layer |
| DQI-002 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Columns `32–51` (`SeasonPos*..QualificationOrRelegation*`) and `66–85` (trophy flags) contain end-of-season outcomes repeated on every match row (`0` nulls in `9,880` rows) | Including these in `fact_match` duplicates season data `38×` and leaks future outcomes into match analytics | confirmed: upstream Zenodo CSV joins season-end standings onto every match row; mitigated by isolating into `silver.fact_team_season_summary`. The W/D/L/GF/GA values themselves contradict the results in `25` club-seasons (raw home or away side): see `DQI-009` | mitigated | 02-data-layer |
| DQI-003 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Raw CSV lacks `ManagerStartDate`, `HomeAdvantageIndex`, and `var_incidents`/`var_outcome` (`VAR` is only `'Yes'`/`'No'`) | Part 1 column names do not exist verbatim in raw file | confirmed: verified against Zenodo CSV header (`85` cols); compute `home_advantage_index` in `gold.bq4_home_advantage_sprt`. Corrected 2026-12-06: manager start dates cannot be derived from Zenodo `HomeManager`/`AwayManager` (`DQI-007`); take them from `DS-08` Wikipedia managerial changes into `silver.dim_manager_tenure` (`REQ-03`, `REQ-04`; `DQ-017`, `DQ-018`) | open | 02-data-layer → 03-architecture |
| DQI-004 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | `Attendance == 0` occurs in `6` matches of `2019-20` and `357` of `380` matches in `2020-21` (`23` matches in `2020-21` had partial crowds) | `BQ-4` fanless sample. Against `crowd_regime = 'closed_doors'` (`387` matches, rule in `DQI-013`) neither proxy works: `season_id = '2020-21'` misclassifies `177` matches (`92` restart matches missed, `85` `limited` matches included); `attendance == 0` misclassifies `148` (`86` restart matches missed, `62` `limited` matches recorded as `0` included, at least `6` of which had crowds) | confirmed: Project Restart (`2019-20`) and limited-crowd windows (`2020-21`). Corrected 2026-12-06: `attendance == 0` is not a closed-doors rule; all `92` restart matches of `2019-20` were behind closed doors but `86` carry `Attendance > 0`. Fix: `crowd_regime` from a dated calendar (`DQI-013`, `REQ-07`; `DQ-025`, `DQ-026`) | open | 02-data-layer → 03-architecture |
| DQI-005 | 2026-12-02 | `bronze.zenodo_epl_matches_raw` | Row `4838` (`2012-13`, `2013-03-02 Southampton vs QPR`) has trailing colon `'18:30:'` in `Time` | Strict `HH:MM` regex quarantines a valid match, leaving `2012-13` with `379` instead of `380` rows | confirmed: upstream Zenodo CSV punctuation typo; Bronze schema accepts `HH:MM:?` to preserve raw record and `silver.fact_match` normalizes with `RTRIM(Time, ':')` (`DQ-032`) | mitigated | 02-data-layer |
| DQI-006 | 2026-12-03 | `silver.fact_match` | `3` matches (`2000-01_coventry_tottenham`, `2000-01_bradford_charlton`, `2021-22_newcastle_west_ham`) have `shots_on_target > shots` in raw CSV | Hard `severity: error` check blocks Gold WAP promotion on valid historical matches | confirmed: upstream Zenodo CSV shot-stat anomaly; split into `severity: warn` test (`dbt/tests/test_shots_on_target_exceed_shots.sql`, rule `DQ-013`) while keeping core validity checks as `error` | mitigated | 02-data-layer |
| DQI-007 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`HomeManager`, `AwayManager`) | A team's manager name changes `199` times; `199/199` changes fall on the team's first PL match of a calendar year (`168` in-season changes, all in January; `31` in August/September, all promoted teams returning). Continuing clubs never change manager name at a season boundary: `0` of `425` boundaries (returning clubs `31` of `49`). Pre-season appointments at continuing clubs (`DS-08` vacancy after the club's last match of the previous season, appointment before its first match, incoming not interim): `59`, `42` with an incoming name that matches a Zenodo name by last token. In `37` of the `59` Zenodo already shows the incoming manager before the appointment: `36` from the previous season's first January match (`164` days before the appointment on average, `133..217`) and `1` from a combined name; `5` switch in January of the new season; `0` at the club's first match. Zenodo names behave like a calendar-year snapshot back-dated to January. `0` in-season changes in `2024-25` and `2025-26`. Against `DS-08` Wikipedia (in-season event = `vacancy_date` after the team's first and on or before its last match of the season): `195` events vs `168` Zenodo changes. Exact placement: `4` of the `168` Zenodo changes fall on the team's first match on or after a `DS-08` `appointment_date`. ±14 days: `21` of the `195` `DS-08` events have a Zenodo change within `14` days of their vacancy or appointment date (`21` of the `168` Zenodo changes have such an event). Per club-season the two disagree on "changed manager in season" for `137` of `520` (`76` Zenodo only, `61` `DS-08` only). Wikipedia lists `22` in-season events in `13` team-seasons of `2024-25`/`2025-26`, Zenodo none | `BQ-3`: `silver.dim_manager_tenure` derives `tenure_start_date` from these columns, so every in-season manager event is placed at the team's first January match or is missing; CUSUM-break-vs-manager-change overlay is wrong | confirmed (pattern `199/199`); cause hypothesis: the source refreshes manager names once per calendar year. Fix: `REQ-03` (ingest `DS-08`, pinned by `revision_id`), `REQ-04` (tenures and in-season manager events from `DS-08`; Zenodo names only as a cross-check), `REQ-05` (`gold.bq3_team_cusum`); flag the disagreement (`DQ-017` warn) and gate tenure boundaries on `DS-08` (`DQ-018` error) | open | 03-architecture (fix) · 02-data-layer (DS-08, rules) |
| DQI-008 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`XGHome`, `XGAway`) | From `2019-20` xG is present for every match (`760/760` team-matches per season) but is not attributable to its match: team-match `corr(xG, goals)` = `0.009..0.090` and `corr(xG, shots on target)` = `0.002..0.068` per season in `2019-20`..`2025-26`, against `0.558` and `0.647` in `2018-19`. No tested alternative pairing explains the values either (home xG vs home goals, `2019-20`..`2025-26`): own match `0.012`, file-order neighbours ±1..12 rows `abs(r) <= 0.039`, home/away swap `−0.022`, reverse fixture `−0.000`, same fixture previous / next season `−0.014` / `−0.047`; even team-season averages give only `0.185` (`0.882` in `2018-19`). `122..206` matches per season in `2019-20`..`2023-24` share their exact (xG home, xG away) pair with another match on the same date (`2` in `2018-19`). `2018-19` is plausible but covers `395/760` team-matches (`0.520`) | `BQ-1`: `gold.bq1_match_outliers` (BE build `d3fff27`) uses `xg_total` whenever `has_xg_data` (both xG non-null), i.e. on `2,857` matches = `197` in `2018-19` (`52 %` coverage) + `2,660` in `2019-20`..`2025-26` (`7 × 380`, not attributable to their match), all of them unusable; xG axis of `BQ-1` has no usable season | confirmed: values present but not attributable to their match (r ≈ 0 against the own match and every tested alternative pairing); not a missing-data problem; origin unknown. Fix: `REQ-01` (season-level gate columns on `silver.dim_season`: `xg_team_matches`, `xg_coverage`, `r_xg_goals`, `r_xg_sot`, `xg_usable` = coverage `>= 0.95` AND both correlations `>= 0.3`; `BQ-1` uses xG only where `xg_usable`, today no season), `REQ-02` ("high xG" answered with shots on target, Q-04), `REQ-13` (`dataset_meta`); keep raw xG in silver, never impute. Rules `DQ-015` warn, `DQ-016` error | open | 03-architecture (fix) · 02-data-layer (rules) |
| DQI-009 | 2026-12-06 | `silver.fact_team_season_summary` (raw `Season{Win,Draw,Loss,GF,GA,Pos,Points}{Home,Away}`) | Raw home side = `Season*Home` on a club's `19` home rows; raw away side = `Season*Away` on its `19` away rows. W/D/L/GF/GA contradict the club's own results on the raw home side in `22` club-seasons (`2024-25` all `20`: `285` of the `380` rows equal the club's own `2023-24` line, the other `95` are `3` promoted clubs and `2` clubs matching neither season; `2002-03`, `2003-04` one club each) and on the raw away side in `3` (`2001-02` one club; `2009-10` two clubs with each other's line): `25` club-seasons, `0` with both sides, `475` side-rows. Raw positions are also wrong for `2` more club-seasons (`2005-06` home side, `2008-09` away side). BE published `silver.fact_team_season_summary` (latest row per club-season) is wrong on W/D/L/GF/GA for `13` club-seasons (`10` in `2024-25`) and differs on P/W/D/L/GF/GA/Pts/Pos for `20` (`AC-18`: the `13`, the `2` position errors, `5` rows from `2` official deductions) | Any table, chart, or context feature built on season standings (dashboard league context, `BQ-3` season arc annotation) shows the wrong table; `2024-25` shows the `2023-24` table | confirmed (computed from `HomeGoal`/`AwayGoal`); cause hypothesis: stale merge of the season table in the source. Points deductions, not defects: raw points differ from `3W+D` for `2` club-seasons (`2009-10` both sides `−9`; `2023-24` one club, home side `−8`), and `4` raw positions of `2023-24` (both sides) follow the official table after that one deduction: the deducted club plus `3` other clubs shifted one place. Fix: `REQ-06` (compute `played`, `won`, `drawn`, `lost`, `goals_for`, `goals_against`, `points_from_results`, `position_from_results` from `silver.fact_team_match`; raw columns only as `raw_home_*`/`raw_away_*`; deductions wait for Q-05); `DQ-019` warn, `DQ-020` error | open | 03-architecture (fix) · 02-data-layer (rules) |
| DQI-010 | 2026-12-06 | `silver.fact_match` (`round_num` ← `Round`) | From `2019-20` `Round` is not a matchweek: `24..35` distinct values per season (`38` expected) and one team plays up to `5` matches in one `Round` (`2..4` before, one `37`-value season `2005-06`). No season is a clean matchweek: all `26` have a team twice in one `Round` (`2,316` team-round pairs, `593` before `2019-20`) | `BQ-3`, `BQ-4`: ordering or bucketing matches by `round_num` scrambles the sequence that CUSUM and SPRT need | confirmed; cause unknown. Fix: `REQ-08` (no silver/gold model orders, partitions or windows by `round_num`; order by `(match_date, kickoff_ts, match_id)`; add `team_match_no` per team-season); `DQ-021` warn | open | 03-architecture (fix) · 02-data-layer (rule) |
| DQI-011 | 2026-12-06 | `silver.fact_match` (`week_day` ← `WeekDay`, `kickoff_ts` ← `Time`) | `WeekDay` disagrees with the date in `1,849` rows: `6` before `2019-20`, `1,843` in `2019-20`..`2025-26` (`229..300` per season); the offset spreads over `1..6` days (not a time zone). `Time` follows `WeekDay`, not the date: Tue–Thu kickoffs before `17:00` outside holiday dates = `200` by date in `2019-20`..`2025-26` vs `3` in the `19` seasons before; by `WeekDay` only `5` in `2019-20`..`2025-26` | `BQ-4` (and `BQ-3`) order matches within a date by `kickoff_ts`; from `2019-20` that kickoff may belong to another match. Dates themselves pass all checks (`0` same-day or next-day matches for a team) | confirmed: `WeekDay` and `Time` disagree with `match_date` from `2019-20`; hypothesis: same source error as `DQI-008`. Fix: `REQ-08` (`week_day_derived` from `match_date`, `is_week_day_mismatch`), `REQ-09` (keep raw `Time`, `kickoff_ts` in UTC, a tie-break only after `match_date` from `2019-20`); `DQ-022`, `DQ-023` warn | open | 03-architecture (fix) · 02-data-layer (rules) |
| DQI-012 | 2026-12-06 | `bronze.zenodo_epl_matches_raw` (`Attendance`) | `521` rows repeat the non-zero `Attendance` of the previous file row for another home club (`0` at the same stadium): `2009-10` `3`, `2019-20` `172`, `2020-21` `7`, `2021-22` `34`, `2023-24` `83`, `2024-25` `110`, `2025-26` `112`. The `7` in `2020-21` are official cap values (`2,000`, `10,000`) in the `limited` windows and are real; `514` remain | `BQ-4` reads `Attendance`; crowd size is wrong for `514` matches (`40` of them inside the closed-doors restart, see `DQI-013`) | confirmed (`0` repeats inside the same stadium); cause hypothesis: values carried down during data entry. Fix: `REQ-08` (`is_attendance_repeated`; no `BQ` metric or chart uses a flagged `Attendance` as a crowd size), `REQ-07` (crowd status from the crowd calendar, `DQI-013`), `REQ-14` (`_source_row_num` on `fact_match`); flag copies with `DQ-024` warn | open | 03-architecture (fix) · 02-data-layer (rule) |
| DQI-013 | 2026-12-06 | `silver.fact_match` (`is_closed_doors` ← `Attendance`) | All `92` matches from `2020-06-17` to `2020-07-26` (`2019-20` restart) were played behind closed doors, but `86` carry `Attendance > 0` (max `63,328`). In `2020-21` outside the two crowd windows: `295` matches, all `0`. December window `2020-12-02..2021-01-03`: `65` matches, `5` with `2,000` (all `2020-12-05..07`), `60` with `0` (every match from `2020-12-11` on); at least `4` of those `0` had crowds, so a `0` inside the window does not mean closed doors. May window `2021-05-17..2021-05-23`: `20` matches, `18` with `5,371..10,000`, `2` with `0` that had crowds. Sources: fans returned from Matchweek 11 with a cap of `2,000` home fans ([Premier League news](https://www.premierleague.com/news/1924351)); official records list crowds of `2,000` at `4` December matches the file records as `0`: everton v chelsea `2020-12-12` ([match page](https://premierleague.com/match/59008)), liverpool v tottenham `2020-12-16` ([11v11](https://www.11v11.com/matches/liverpool-v-tottenham-hotspur-16-december-2020-368427/)), everton v arsenal `2020-12-19` ([match page](https://premierleague.com/match/59030)), liverpool v west_brom `2020-12-27` ([lfchistory](https://www.lfchistory.net/SeasonArchive/Game/5781)); May crowds recorded as `0`: burnley v liverpool `2021-05-19` ([ESPN](https://www.espn.com/soccer/match/_/gameId/578296)), sheffield_united v burnley `2021-05-23` ([match page](https://premierleague.com/match/59273)) | `BQ-4`: `is_closed_doors = (attendance == 0)` flags `363` matches; against `crowd_regime` it misses `86` closed-doors restart matches and flags `62` `limited` matches (`148` disagreements, `DQ-026` current build), so the fanless SPRT sample is wrong | confirmed for the restart and for the `6` window matches with cited records; the window dates are a reference, not yet a pinned source (Q-02). The file cannot tell a real `0` from an unrecorded crowd inside the windows. Fix: `REQ-07` (`crowd_regime` on `silver.fact_match` from the match date only: `limited` in both windows (crowds allowed at some grounds, per-match status not reliable from the file), `closed_doors` for the `2019-20` restart and the rest of `2020-21`, `normal` otherwise; gives `closed_doors` `387`, `limited` `85`, `normal` `9,408`; `is_closed_doors = (crowd_regime = 'closed_doors')`; `limited` in `BQ-4`: Q-03); `DQ-025` warn, `DQ-026` error | open | 03-architecture (fix) · 02-data-layer (calendar seed, rules) |
| DQI-014 | 2026-12-06 | `silver.fact_match` (`*_shots_on_target`) | Shots on target drop by a step between `2012-13` and `2013-14`: `14.24` → `8.92` per match while shots stay at `25.14` → `26.88`; share on target `0.566` → `0.332` (every other season-to-season change `<= 0.057`) | `BQ-1` (shots-on-target axis) and `BQ-3` (`shot_conversion`) pooled across seasons: pre-`2013-14` matches look anomalous and every team gets a spurious CUSUM shift at `2013-14` | confirmed discontinuity; cause hypothesis: change of definition or data supplier in the source. Fix: `REQ-02` (standardize shots on target and conversion within season, or within era `<= 2012-13` / `>= 2013-14`, never on raw values pooled across `2013-14`); `DQ-027` warn | open | 03-architecture (fix) · 02-data-layer (rule) |

## 🔁 Corrections to DQI-001..006 (2026-12-06)

- DQI-001: the `182–183` later-season nulls are all in `2018-19`; non-null xG from `2019-20` is not attributable to its match (`DQI-008`), so `has_xg_data` is not a usability gate.
- DQI-002: the season columns are repeated on every match row, not only Round 1 rows (`0` nulls in `SeasonPosHome`, `SeasonPointsAway`, `PremierLeagueHome`, `HomeTrophies`).
- DQI-003: start dates move from "derived from Zenodo" to `DS-08`, because Zenodo manager names change only at a new calendar year (`DQI-007`); status `mitigated` → `open`.
- DQI-004: counts confirmed (`6`, `357`, `23`); the mitigation `is_closed_doors = (attendance == 0)` is wrong: it misses `86` restart matches and flags `62` `limited` matches (`DQI-013`, `REQ-07`); the old impact count `29` assumed `Attendance = 0` was the truth and is replaced by `177` / `148` against `crowd_regime`; status `mitigated` → `open`.
- DQI-005, DQI-006: re-measured, unchanged (`row_num 4838`; the same `3` `match_id`s). `DQ-003` in `contracts/dq-rules.yaml` no longer lists the shots-on-target clause; it lives in `DQ-013` (`warn`), as implemented.
- Checked with no defect found: score vs `Result` (`0`), half-time score vs `Result-HalfTime` (`0`), half-time goals > full-time (`0`), duplicate fixtures (`0`), `380` matches per season and `19` home + `19` away per club-season (`0` violations), dates inside 1 Jul..31 Aug of the season (`0`), referee spelling variants (`85` distinct names, `0` pairs with similarity `>= 0.85`, `0` collapsed by the bridge normalisation; answers `Q-01`), manager and team name variants (`0` pairs).

## 🧪 Reproduce

DuckDB, raw column names, every value read as text. Run the setup once, then any query.

```sql
-- setup: one view over the CSV, file order kept as row_num (1-based data row)
CREATE OR REPLACE VIEW raw AS
SELECT *, row_number() OVER () AS row_num,
       make_date(Year::INT, Month::INT, Day::INT) AS d
FROM read_csv_auto('EPL_Match_Data_2000_2026.csv', all_varchar = true);
-- DS-08 parsed rows (bronze.wiki_manager_changes, column team = Zenodo club name), used only by the DQI-007 cross-source query
CREATE OR REPLACE VIEW ds08 AS SELECT * FROM read_parquet('wiki_manager_changes.parquet');
```

DQI-007 · manager changes per season (totals `199` / `199` / `168`; `2425`, `2526` in-season `0`):

```sql
WITH tm AS (
  SELECT Season, d, Time, row_num, HomeTeam AS team, HomeManager AS mgr FROM raw
  UNION ALL SELECT Season, d, Time, row_num, AwayTeam, AwayManager FROM raw),
s AS (
  SELECT *, lag(mgr) OVER w AS prev_mgr, lag(Season) OVER w AS prev_season,
         d = min(d) OVER (PARTITION BY team, year(d)) AS first_match_of_year
  FROM tm WINDOW w AS (PARTITION BY team ORDER BY d, Time, row_num))
SELECT Season, count(*) AS changes,
       count(*) FILTER (WHERE first_match_of_year) AS at_first_match_of_year,
       count(*) FILTER (WHERE Season = prev_season) AS in_season
FROM s WHERE mgr <> prev_mgr GROUP BY ALL ORDER BY Season;
```

DQI-007 · season boundaries (continuing clubs `425` boundaries / `0` name changes; returning clubs `49` / `31`):

```sql
WITH tm AS (
  SELECT Season, d, Time, row_num, HomeTeam AS team, HomeManager AS mgr FROM raw
  UNION ALL SELECT Season, d, Time, row_num, AwayTeam, AwayManager FROM raw),
s AS (
  SELECT *, lag(mgr) OVER w AS prev_mgr, lag(Season) OVER w AS prev_season
  FROM tm WINDOW w AS (PARTITION BY team ORDER BY d, Time, row_num)),
sn AS (SELECT Season, row_number() OVER (ORDER BY Season) AS k FROM (SELECT DISTINCT Season FROM raw)),
b AS (
  SELECT s.*, a.k - p.k AS season_gap FROM s
  JOIN sn a ON a.Season = s.Season JOIN sn p ON p.Season = s.prev_season
  WHERE s.Season <> s.prev_season)
SELECT season_gap = 1 AS continuing, count(*) AS boundaries,
       count(*) FILTER (WHERE mgr <> prev_mgr) AS name_changes
FROM b GROUP BY ALL ORDER BY ALL;
```

DQI-007 · pre-season appointments at continuing clubs (`59` events, `42` matchable, `37` shown before the appointment, `36` of them from January, `164` days early on average, `5` switch in January):

```sql
CREATE OR REPLACE TEMP MACRO last_token(x) AS split_part(trim(lower(regexp_replace(strip_accents(
  regexp_replace(x, '\(.*?\)', '', 'g')), '[^a-zA-Z0-9]+', '_', 'g')), '_'), '_', -1);
WITH tm AS (
  SELECT Season, d, HomeTeam AS team, HomeManager AS mgr FROM raw
  UNION ALL SELECT Season, d, AwayTeam, AwayManager FROM raw),
sn AS (
  SELECT Season, '20' || substr(Season, 1, 2) || '-' || substr(Season, 3, 2) AS season_id,
         row_number() OVER (ORDER BY Season) AS k
  FROM (SELECT DISTINCT Season FROM raw)),
cs AS (SELECT team, season_id, k, min(d) AS first_d, max(d) AS last_d FROM tm JOIN sn USING (Season) GROUP BY ALL),
ev AS (
  SELECT x.team, x.incoming, x.appointment_date::DATE AS app, c.first_d, p.first_d AS prev_first_d
  FROM ds08 x
  JOIN cs c ON c.team = x.team AND c.season_id = x.season_id
  JOIN cs p ON p.team = c.team AND p.k = c.k - 1
  WHERE x.vacancy_date::DATE > p.last_d AND x.vacancy_date::DATE < c.first_d
    AND x.appointment_date::DATE < c.first_d AND NOT coalesce(x.incoming_interim, FALSE)),
hit AS (
  SELECT ev.*, (SELECT min(t.d) FROM tm t WHERE t.team = ev.team AND t.d >= ev.prev_first_d
                  AND last_token(t.mgr) = last_token(ev.incoming)) AS first_seen
  FROM ev)
SELECT count(*) AS events, count(first_seen) AS matchable,
       count(*) FILTER (WHERE first_seen < app) AS shown_before_appointment,
       count(*) FILTER (WHERE first_seen < app AND month(first_seen) = 1) AS from_january,
       round(avg(app - first_seen) FILTER (WHERE first_seen < app AND month(first_seen) = 1)) AS avg_days_early,
       count(*) FILTER (WHERE first_seen = first_d) AS at_first_match,
       count(*) FILTER (WHERE first_seen > first_d AND month(first_seen) = 1) AS switch_in_january
FROM hit;
```

DQI-007 · Zenodo vs `DS-08` (`168`, `195`, exact `4`, ±14 days `21` / `21`, club-seasons disagreeing `137`):

```sql
WITH tm AS (
  SELECT Season, d, Time, row_num, HomeTeam AS team, HomeManager AS mgr FROM raw
  UNION ALL SELECT Season, d, Time, row_num, AwayTeam, AwayManager FROM raw),
cs AS (SELECT Season, team, min(d) AS first_d, max(d) AS last_d FROM tm GROUP BY ALL),
zch AS (SELECT Season, team, d FROM (
          SELECT *, lag(mgr) OVER w AS prev_mgr, lag(Season) OVER w AS prev_season
          FROM tm WINDOW w AS (PARTITION BY team ORDER BY d, Time, row_num))
        WHERE mgr <> prev_mgr AND Season = prev_season),
ev AS (SELECT cs.Season, w.team, w.vacancy_date::DATE AS vac, w.appointment_date::DATE AS app
       FROM ds08 w JOIN cs ON cs.team = w.team AND cs.Season = w.season_id[3:4] || w.season_id[6:7]
       WHERE w.vacancy_date::DATE > cs.first_d AND w.vacancy_date::DATE <= cs.last_d),
first_on_or_after_app AS (
  SELECT w.team, min(t.d) AS d FROM ds08 w JOIN tm t ON t.team = w.team AND t.d >= w.appointment_date::DATE
  GROUP BY w.team, w.appointment_date)
SELECT (SELECT count(*) FROM zch) AS zenodo_in_season_changes,
       (SELECT count(*) FROM ev) AS ds08_in_season_events,
       (SELECT count(*) FROM zch z WHERE EXISTS (
          SELECT 1 FROM first_on_or_after_app f WHERE f.team = z.team AND f.d = z.d)) AS exact_placement,
       (SELECT count(*) FROM ev e WHERE EXISTS (SELECT 1 FROM zch z WHERE z.team = e.team
          AND least(abs(date_diff('day', e.vac, z.d)), abs(date_diff('day', e.app, z.d))) <= 14)) AS ds08_events_within_14d,
       (SELECT count(*) FROM zch z WHERE EXISTS (SELECT 1 FROM ev e WHERE z.team = e.team
          AND least(abs(date_diff('day', e.vac, z.d)), abs(date_diff('day', e.app, z.d))) <= 14)) AS zenodo_changes_within_14d,
       (SELECT count(*) FROM cs
         WHERE (EXISTS (SELECT 1 FROM zch WHERE zch.Season = cs.Season AND zch.team = cs.team))
            <> (EXISTS (SELECT 1 FROM ev WHERE ev.Season = cs.Season AND ev.team = cs.team))) AS club_seasons_disagree;
```

DQI-008 · xG usability per season (`is_xg_usable` false for every season). Thresholds: coverage `>= 0.95` so a season is not a partial, self-selected sample (`2018-19` covers `0.520`); correlations `>= 0.3`, about half of what the one season with credible xG shows (`2018-19`: `0.558` with goals, `0.647` with shots on target) and far above the `0.002..0.090` of `2019-20`..`2025-26`. `0.95 × 760 = 722` team-matches, so no separate minimum count is needed.

```sql
WITH tm AS (
  SELECT Season, XGHome::DOUBLE AS xg, HomeGoal::DOUBLE AS g, HomeOnTargetShot::DOUBLE AS sot FROM raw
  UNION ALL SELECT Season, XGAway::DOUBLE, AwayGoal::DOUBLE, AwayOnTargetShot::DOUBLE FROM raw)
SELECT Season, count(*) AS team_matches, count(xg) AS with_xg,
       round(count(xg) / count(*), 3) AS coverage,
       round(corr(xg, g), 3) AS r_xg_goals, round(corr(xg, sot), 3) AS r_xg_sot,
       coalesce(count(xg) / count(*) >= 0.95 AND corr(xg, g) >= 0.3 AND corr(xg, sot) >= 0.3, false) AS is_xg_usable
FROM tm WHERE Season >= '1718' GROUP BY 1 ORDER BY 1;
```

DQI-008 · xG against alternative pairings, `2019-20`..`2025-26` (own `0.012`, swap `−0.022`, reverse `−0.000`, previous / next season `−0.014` / `−0.047`, file-order shift max `0.039`, team-season averages `0.185`):

```sql
WITH x AS (SELECT row_num, Season, HomeTeam, AwayTeam, XGHome::DOUBLE AS xh, XGAway::DOUBLE AS xa,
                  HomeGoal::DOUBLE AS hg, AwayGoal::DOUBLE AS ag FROM raw WHERE Season >= '1920'),
a AS (SELECT row_num, Season, HomeTeam, AwayTeam, HomeGoal::DOUBLE AS hg, AwayGoal::DOUBLE AS ag FROM raw),
p AS (
  SELECT 'own match' AS pairing, corr(xh, hg) AS r FROM x
  UNION ALL SELECT 'home/away swap', corr(xh, ag) FROM x
  UNION ALL SELECT 'reverse fixture', corr(x.xh, a.ag) FROM x JOIN a
    ON a.Season = x.Season AND a.HomeTeam = x.AwayTeam AND a.AwayTeam = x.HomeTeam
  UNION ALL SELECT 'same fixture, previous season', corr(x.xh, a.hg) FROM x JOIN a
    ON a.HomeTeam = x.HomeTeam AND a.AwayTeam = x.AwayTeam AND a.Season[1:2]::INT = x.Season[1:2]::INT - 1
  UNION ALL SELECT 'same fixture, next season', corr(x.xh, a.hg) FROM x JOIN a
    ON a.HomeTeam = x.HomeTeam AND a.AwayTeam = x.AwayTeam AND a.Season[1:2]::INT = x.Season[1:2]::INT + 1
  UNION ALL SELECT 'file-order shift, max |r| over -12..+12', max(abs(r)) FROM (
    SELECT t.k, corr(x.xh, a.hg) AS r FROM x CROSS JOIN range(-12, 13) t(k)
    JOIN a ON a.row_num = x.row_num + t.k WHERE t.k <> 0 GROUP BY t.k)
  UNION ALL SELECT 'team-season averages', corr(mx, mg) FROM (
    SELECT Season, team, avg(xg) AS mx, avg(g) AS mg FROM (
      SELECT Season, HomeTeam AS team, xh AS xg, hg AS g FROM x UNION ALL SELECT Season, AwayTeam, xa, ag FROM x) GROUP BY ALL))
SELECT pairing, round(r, 3) AS r_xg_home_goals FROM p;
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

DQI-009 · per side with points and positions, and the BE "latest row" table (W/D/L/GF/GA: home `22`, away `3`; points: away `1`, home `2` = `2` club-seasons; positions: `5` per side = `6` club-seasons; latest row: W/D/L/GF/GA `13`, full tuple `20`):

```sql
WITH side AS (
  SELECT Season, HomeTeam AS team, 'home' AS side, d, SeasonPlayedHome::DOUBLE::INT AS p, SeasonWinHome::DOUBLE::INT AS w,
         SeasonDrawHome::DOUBLE::INT AS dr, SeasonLossHome::DOUBLE::INT AS l, SeasonGFHome::DOUBLE::INT AS gf,
         SeasonGAHome::DOUBLE::INT AS ga, SeasonPointsHome::DOUBLE::INT AS pts, SeasonPosHome::DOUBLE::INT AS pos FROM raw
  UNION ALL
  SELECT Season, AwayTeam, 'away', d, SeasonPlayedAway::DOUBLE::INT, SeasonWinAway::DOUBLE::INT, SeasonDrawAway::DOUBLE::INT,
         SeasonLossAway::DOUBLE::INT, SeasonGFAway::DOUBLE::INT, SeasonGAAway::DOUBLE::INT,
         SeasonPointsAway::DOUBLE::INT, SeasonPosAway::DOUBLE::INT FROM raw),
res AS (
  SELECT Season, team, count(*) AS p, sum((gf > ga)::INT)::INT AS w, sum((gf = ga)::INT)::INT AS dr, sum((gf < ga)::INT)::INT AS l,
         sum(gf)::INT AS gf, sum(ga)::INT AS ga, (3 * sum((gf > ga)::INT) + sum((gf = ga)::INT))::INT AS pts
  FROM (SELECT Season, HomeTeam AS team, HomeGoal::INT AS gf, AwayGoal::INT AS ga FROM raw
        UNION ALL SELECT Season, AwayTeam, AwayGoal::INT, HomeGoal::INT FROM raw) GROUP BY ALL),
rk AS (SELECT *, rank() OVER (PARTITION BY Season ORDER BY pts DESC, gf - ga DESC, gf DESC) AS pos FROM res),
sd AS (SELECT DISTINCT Season, team, side, p, w, dr, l, gf, ga, pts, pos FROM side),
latest AS (SELECT * FROM side QUALIFY row_number() OVER (PARTITION BY Season, team ORDER BY d DESC) = 1)
SELECT 'raw side' AS what, sd.side, count(*) FILTER (WHERE (sd.w, sd.dr, sd.l, sd.gf, sd.ga) <> (r.w, r.dr, r.l, r.gf, r.ga)) AS wdl_gf_ga_wrong,
       count(*) FILTER (WHERE (sd.w, sd.dr, sd.l) = (r.w, r.dr, r.l) AND sd.pts <> r.pts) AS points_differ,
       count(*) FILTER (WHERE (sd.w, sd.dr, sd.l, sd.gf, sd.ga) = (r.w, r.dr, r.l, r.gf, r.ga) AND sd.pos <> r.pos) AS position_differs,
       NULL AS full_tuple_differs
FROM sd JOIN rk r USING (Season, team) GROUP BY ALL
UNION ALL
SELECT 'latest row', NULL, count(*) FILTER (WHERE (x.w, x.dr, x.l, x.gf, x.ga) <> (r.w, r.dr, r.l, r.gf, r.ga)), NULL, NULL,
       count(*) FILTER (WHERE (x.p, x.w, x.dr, x.l, x.gf, x.ga, x.pts, x.pos) <> (r.p, r.w, r.dr, r.l, r.gf, r.ga, r.pts, r.pos))
FROM latest x JOIN rk r USING (Season, team)
ORDER BY 1 DESC, 2;
```

DQI-010 · `Round` per season (`38` distinct and `0` team-round repeats expected; repeats sum to `2,316`):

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

DQI-013 · attendance inside the crowd windows, then `crowd_regime` (`closed_doors` `387` / `limited` `85` / `normal` `9,408`; disagreements with `attendance == 0`: `86` + `62` = `148`):

```sql
SELECT CASE WHEN d BETWEEN DATE '2020-06-17' AND DATE '2020-07-26' THEN '1 restart 2019-20 (closed)'
            WHEN d BETWEEN DATE '2020-12-02' AND DATE '2021-01-03' THEN '3 December window 2020-21'
            WHEN d BETWEEN DATE '2021-05-17' AND DATE '2021-05-23' THEN '4 May window 2020-21'
            ELSE '2 closed 2020-21' END AS crowd_window,
       count(*) AS matches, count(*) FILTER (WHERE Attendance::DOUBLE = 0) AS attendance_zero,
       count(*) FILTER (WHERE Attendance::DOUBLE > 0) AS attendance_positive,
       max(Attendance::DOUBLE) AS max_attendance, max(d) FILTER (WHERE Attendance::DOUBLE > 0) AS last_date_with_crowd
FROM raw WHERE d BETWEEN DATE '2020-06-17' AND DATE '2021-05-23'
GROUP BY 1 ORDER BY 1;
WITH r AS (
  SELECT *, CASE WHEN d BETWEEN DATE '2020-12-02' AND DATE '2021-01-03'
                   OR d BETWEEN DATE '2021-05-17' AND DATE '2021-05-23' THEN 'limited'
                 WHEN d BETWEEN DATE '2020-06-17' AND DATE '2021-05-23' THEN 'closed_doors'
                 ELSE 'normal' END AS crowd_regime
  FROM raw)
SELECT crowd_regime, count(*) AS matches,
       count(*) FILTER (WHERE (crowd_regime = 'closed_doors') <> (Attendance::DOUBLE = 0)) AS disagree_with_attendance_zero
FROM r GROUP BY 1 ORDER BY 1;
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
