---
domain: 02-data-layer
artifact: DL-03 companion
---
# 📖 Data Dictionary · DS-01 Zenodo match CSV

> One row per raw column of `EPL_Match_Data_2000_2026.csv`, in file order. Measured on the real file; no values are copied from it.

## 🧾 How this was produced
- File: `EPL_Match_Data_2000_2026.csv`, ingest date `2026-12-01`, SHA-256 `ad2fd638047e4c7fe4a46ff19e9ac8d841096acbb6d7e412336fec30996b79b3` (from the `.sha256` next to the CSV).
- Shape: `9,880` rows × `85` columns, seasons `2000-01`..`2025-26` (`26`).
- Method: DuckDB `read_csv(..., all_varchar=true)`; a value is null when it is empty or one of `nan/none/null/na/n/a` (the null tokens of `pipelines/ingestion/base.py`). Both rules give the same counts here.
- Reproduce one row: `SELECT COUNT(*) FROM read_csv('<csv>', all_varchar=true) WHERE "<col>" IS NULL OR TRIM("<col>") = ''`.
- Schema: `contracts/schemas/zenodo_epl_matches.schema.json` lists `41` of `85` raw columns. The other `44` are extra fields: `additionalProperties` is open, so ingestion logs `BRONZE_SCHEMA_DRIFT` (warn) in `ops.dq_results`. "observed ok" means every value in the file satisfies the schema type, range, enum or pattern.
- Staging: `dbt/models/staging/stg_zenodo_epl_matches.sql` maps `70` of `85` columns (`not used`: the rest). Columns of `silver.fact_match` come from this staging model.
- Ids: `DQI-xxx` in `docs/02-data-layer/issues.md`; BQ usage from `EPL Part 1 Problem Statement.md` and the fields of `contracts/serving.yaml`.
- Person names: `Referee` (`85` distinct), `HomeManager` and `AwayManager` (`157` distinct each) are shown as counts only.

## 🗺️ Part 1 names that are not the CSV names
| Part 1 name | CSV column | Note |
|---|---|---|
| `FTHG` / `FTAG` | `HomeGoal` / `AwayGoal` | |
| `HS` / `AS` | `HomeShot` / `AwayShot` | |
| `HST` / `AST` | `HomeOnTargetShot` / `AwayOnTargetShot` | |
| `HY` / `AY`, `HR` / `AR`, `HF` / `AF` | `HomeYellow` / `AwayYellow`, `HomeRed` / `AwayRed`, `HomeFoul` / `AwayFoul` | |
| `xGH` / `xGA` | `XGHome` / `XGAway` | DQI-001, DQI-008 |
| `FTR` | `Result` | |
| `ManagerStartDate`, `HomeAdvantageIndex` | not in the file | DQI-003, DQI-007: `tenure_start_date` from `DS-08` in `silver.dim_manager_tenure`; `home_advantage_index` in `gold.bq4_home_advantage_sprt` |
| `var_incidents`, `var_outcome` | not in the file (`VAR` is Yes/No) | DQI-003 |
| "65 columns" (Part 1 header) | `85` columns in the file | columns 66-85 are the trophy flags (DQI-002) |

## 📋 Columns
| # | Raw column | Schema type (`zenodo_epl_matches.schema.json`) | Silver (staging) column | Nulls | Null % | Min..max or distinct | Used by | Defect | Meaning and note |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `Season` | string pattern; observed ok | `season_id` | 0 | 0.0 | 26 distinct ('0001'..'2526') | all (`season_id`, `era_label`) | - | Season code, start and end year two digits each (`0001` = 2000-01). Keep as text; as a number `0001` becomes `1`. Mapped to `season_id` `YYYY-YY`. |
| 2 | `Year` | integer [2000,2026]; observed ok | `match_year` | 0 | 0.0 | 2000..2026 | all (`match_date`) | - | Calendar year of the match date. Combined with Month, Day into `match_date`. |
| 3 | `Month` | integer [1,12]; observed ok | `match_month` | 0 | 0.0 | 1..12 | all (`match_date`) | - | Month of the match date. |
| 4 | `Day` | integer [1,31]; observed ok | `match_day` | 0 | 0.0 | 1..31 | all (`match_date`) | - | Day of the month of the match date. |
| 5 | `WeekDay` | string enum; observed ok | `week_day` | 0 | 0.0 | 7 distinct | none | DQI-011 | Day of the week as written in the file. Disagrees with the date in part of the rows; silver keeps it, no BQ reads it. |
| 6 | `Time` | string pattern; observed ok | `match_time` | 0 | 0.0 | 46 distinct | BQ-3, BQ-4 (kickoff order) | DQI-005, DQI-011 | Kickoff time, UK clock `HH:MM`. One row ends with a colon; staging applies `RTRIM(Time, ':')`. From 2019-20 it follows `WeekDay`, not the date, so it is a tie-break only after the date. |
| 7 | `Round` | number [1,38]; observed ok | `round_num` | 0 | 0.0 | 1..38 | none (not in `match_id`) | DQI-010 | Round number as recorded, 1-38. Not a matchweek from 2019-20; match order comes from the date, then kickoff time. |
| 8 | `HomeTeam` | string; observed ok | `home_team_raw` | 0 | 0.0 | 46 distinct | all (`home_team_id`, `match_id`) | - | Home club, short name. 46 clubs; `slugify` makes `team_id`. |
| 9 | `AwayTeam` | string; observed ok | `away_team_raw` | 0 | 0.0 | 46 distinct | all (`away_team_id`, `match_id`) | - | Away club, same names as HomeTeam. |
| 10 | `HomeGoal` | integer [0,20]; observed ok | `home_goals` | 0 | 0.0 | 0..9 | BQ-1, BQ-3 | - | Full-time goals, home. FTHG in Part 1. |
| 11 | `AwayGoal` | integer [0,20]; observed ok | `away_goals` | 0 | 0.0 | 0..9 | BQ-1, BQ-3 | - | Full-time goals, away. FTAG in Part 1. |
| 12 | `Result` | string enum; observed ok | `result` | 0 | 0.0 | H 4512, A 2917, D 2451 | BQ-4 (`is_home_win`, `is_draw`) | - | Full-time result H/D/A. FTR in Part 1; cross-checked by DQ-004. |
| 13 | `HomeGoal-HalfTime` | number [0,20]; observed ok | `home_goals_ht` | 0 | 0.0 | 0..5 | none | - | Half-time goals, home. |
| 14 | `AwayGoal-HalfTime` | number [0,20]; observed ok | `away_goals_ht` | 0 | 0.0 | 0..5 | none | - | Half-time goals, away. |
| 15 | `Result-HalfTime` | string enum; observed ok | `result_ht` | 0 | 0.0 | D 4023, H 3480, A 2377 | none | - | Half-time result H/D/A. |
| 16 | `Attendance` | number [0,100000]; observed ok | `attendance` | 0 | 0.0 | 0..83014 | BQ-4 (`attendance`) | DQI-004, DQI-012, DQI-013 | Reported crowd. Not a closed-doors flag: 86 restart matches of 2019-20 played behind closed doors carry a crowd above 0 (DQI-013); closed doors come from `crowd_regime` (match date only); inside the December 2020 and May 2021 `limited` windows a 0 is not reliable (at least 6 matches with cited crowds carry 0, DQI-013). Some values repeat the previous row (DQI-012). |
| 17 | `Referee` | string; observed ok | `raw_referee_name` | 0 | 0.0 | 85 distinct | BQ-2 (`referee_id` via `bridge_referee_name`) | - | Referee of the match (name text, never printed here). Spelling variants normalised in silver; 85 raw names give 85 `referee_id`, no variants (DQ-028, Q-01 closed in `AGENTS.md`). |
| 18 | `HomeShot` | number [0,]; observed ok | `home_shots` | 0 | 0.0 | 0..43 | BQ-1, BQ-3 (`shot_conversion`) | DQI-006 | Shots, home. HS in Part 1. |
| 19 | `AwayShot` | number [0,]; observed ok | `away_shots` | 0 | 0.0 | 0..37 | BQ-1, BQ-3 | DQI-006 | Shots, away. AS in Part 1. |
| 20 | `HomeOnTargetShot` | number [0,]; observed ok | `home_shots_on_target` | 0 | 0.0 | 0..24 | BQ-1 (`total_sot`), BQ-3 | DQI-006, DQI-014 | Shots on target, home. HST in Part 1; exceeds shots in 3 matches (any side). Share on target drops by a step at 2013-14: standardise within season. |
| 21 | `AwayOnTargetShot` | number [0,]; observed ok | `away_shots_on_target` | 0 | 0.0 | 0..20 | BQ-1 (`total_sot`), BQ-3 | DQI-006, DQI-014 | Shots on target, away. AST in Part 1. Same 2013-14 step as the home column. |
| 22 | `HomeFoul` | number [0,]; observed ok | `home_fouls` | 0 | 0.0 | 0..33 | BQ-1, BQ-2 | - | Fouls committed, home. HF in Part 1. |
| 23 | `AwayFoul` | number [0,]; observed ok | `away_fouls` | 0 | 0.0 | 1..29 | BQ-1, BQ-2 | - | Fouls committed, away. AF in Part 1. |
| 24 | `HomeCorner` | number [0,]; observed ok | `home_corners` | 0 | 0.0 | 0..20 | none | - | Corners, home. |
| 25 | `AwayCorner` | number [0,]; observed ok | `away_corners` | 0 | 0.0 | 0..19 | none | - | Corners, away. |
| 26 | `HomeYellow` | number [0,15]; observed ok | `home_yellow` | 0 | 0.0 | 0..7 | BQ-1, BQ-2 | - | Yellow cards, home. HY in Part 1. |
| 27 | `AwayYellow` | number [0,15]; observed ok | `away_yellow` | 0 | 0.0 | 0..9 | BQ-1, BQ-2 | - | Yellow cards, away. AY in Part 1. |
| 28 | `HomeRed` | number [0,6]; observed ok | `home_red` | 0 | 0.0 | 0..3 | BQ-1, BQ-2 | - | Red cards, home. HR in Part 1. |
| 29 | `AwayRed` | number [0,6]; observed ok | `away_red` | 0 | 0.0 | 0..2 | BQ-1, BQ-2 | - | Red cards, away. AR in Part 1. |
| 30 | `XGHome` | number or null [0,]; observed ok | `xg_home` | 7,022 | 71.1 | 0..5.9 | BQ-1 (`xg_total`, `has_xg_data`) | DQI-001, DQI-008 | Expected goals, home. NULL before 2018-19 (never impute); from 2019-20 values are not attributable to their match (DQI-008). |
| 31 | `XGAway` | number or null [0,]; observed ok | `xg_away` | 7,023 | 71.1 | 0..5.9 | BQ-1 (`xg_total`, `has_xg_data`) | DQI-001, DQI-008 | Expected goals, away. 1 row has XGHome present and XGAway null (DQ-006). |
| 32 | `SeasonPosHome` | not in schema (drift field) | `season_pos_home` | 0 | 0.0 | 1..20 | none | DQI-002, DQI-009 | End-of-season column `SeasonPosHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 33 | `SeasonPlayedHome` | not in schema (drift field) | `season_played_home` | 0 | 0.0 | 38..38 | none | DQI-002, DQI-009 | End-of-season column `SeasonPlayedHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 34 | `SeasonWinHome` | not in schema (drift field) | `season_win_home` | 0 | 0.0 | 1..32 | none | DQI-002, DQI-009 | End-of-season column `SeasonWinHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 35 | `SeasonDrawHome` | not in schema (drift field) | `season_draw_home` | 0 | 0.0 | 2..18 | none | DQI-002, DQI-009 | End-of-season column `SeasonDrawHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 36 | `SeasonLossHome` | not in schema (drift field) | `season_loss_home` | 0 | 0.0 | 0..29 | none | DQI-002, DQI-009 | End-of-season column `SeasonLossHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 37 | `SeasonGFHome` | not in schema (drift field) | `season_gf_home` | 0 | 0.0 | 20..106 | none | DQI-002, DQI-009 | End-of-season column `SeasonGFHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 38 | `SeasonGAHome` | not in schema (drift field) | `season_ga_home` | 0 | 0.0 | 15..104 | none | DQI-002, DQI-009 | End-of-season column `SeasonGAHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 39 | `SeasonGDHome` | not in schema (drift field) | `season_gd_home` | 0 | 0.0 | -69..79 | none | DQI-002, DQI-009 | End-of-season column `SeasonGDHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 40 | `SeasonPointsHome` | not in schema (drift field) | `season_points_home` | 0 | 0.0 | 11..100 | none | DQI-002, DQI-009 | End-of-season column `SeasonPointsHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 41 | `QualificationOrRelegationHome` | not in schema (drift field) | `qual_rel_home` | 0 | 0.0 | 22 distinct | none | DQI-002, DQI-009 | End-of-season column `QualificationOrRelegationHome` (home club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 42 | `SeasonPosAway` | not in schema (drift field) | `season_pos_away` | 0 | 0.0 | 1..20 | none | DQI-002, DQI-009 | End-of-season column `SeasonPosAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 43 | `SeasonPlayedAway` | not in schema (drift field) | `season_played_away` | 0 | 0.0 | 38..38 | none | DQI-002, DQI-009 | End-of-season column `SeasonPlayedAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 44 | `SeasonWinAway` | not in schema (drift field) | `season_win_away` | 0 | 0.0 | 1..32 | none | DQI-002, DQI-009 | End-of-season column `SeasonWinAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 45 | `SeasonDrawAway` | not in schema (drift field) | `season_draw_away` | 0 | 0.0 | 2..18 | none | DQI-002, DQI-009 | End-of-season column `SeasonDrawAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 46 | `SeasonLossAway` | not in schema (drift field) | `season_loss_away` | 0 | 0.0 | 0..30 | none | DQI-002, DQI-009 | End-of-season column `SeasonLossAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 47 | `SeasonGFAway` | not in schema (drift field) | `season_gf_away` | 0 | 0.0 | 20..106 | none | DQI-002, DQI-009 | End-of-season column `SeasonGFAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 48 | `SeasonGAAway` | not in schema (drift field) | `season_ga_away` | 0 | 0.0 | 15..104 | none | DQI-002, DQI-009 | End-of-season column `SeasonGAAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 49 | `SeasonGDAway` | not in schema (drift field) | `season_gd_away` | 0 | 0.0 | -69..79 | none | DQI-002, DQI-009 | End-of-season column `SeasonGDAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 50 | `SeasonPointsAway` | not in schema (drift field) | `season_points_away` | 0 | 0.0 | 11..100 | none | DQI-002, DQI-009 | End-of-season column `SeasonPointsAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 51 | `QualificationOrRelegationAway` | not in schema (drift field) | `qual_rel_away` | 0 | 0.0 | 22 distinct | none | DQI-002, DQI-009 | End-of-season column `QualificationOrRelegationAway` (away club). End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 52 | `HomeCity` | not in schema (drift field) | `home_city` | 0 | 0.0 | 35 distinct | none | - | City of the home club. |
| 53 | `HomeRegion` | string enum; observed ok | `home_region` | 0 | 0.0 | North 3952, South 3838, Midlands 969, West 836, East 285 | none | - | Region of the home club (5-way grouping). |
| 54 | `AwayCity` | not in schema (drift field) | `away_city` | 0 | 0.0 | 35 distinct | none | - | City of the away club. |
| 55 | `AwayRegion` | string enum; observed ok | `away_region` | 0 | 0.0 | North 3952, South 3838, Midlands 969, West 836, East 285 | none | - | Region of the away club. |
| 56 | `IsDerby` | string enum; observed ok | `is_derby` | 0 | 0.0 | No 9046, Yes 834 | BQ-4 (`is_derby`) | - | Yes when both clubs share a city. Precomputed by the dataset author. |
| 57 | `HomeStadium` | string; observed ok | `stadium_name` | 0 | 0.0 | 53 distinct | none | - | Ground of the home club. |
| 58 | `HomeManager` | string; observed ok | `home_manager_raw` | 0 | 0.0 | 157 distinct | BQ-3 | DQI-007 | Home manager as recorded in the file (name text, never printed here). Not the manager at kickoff after an in-season change; BQ-3 needs DS-08. |
| 59 | `AwayManager` | string; observed ok | `away_manager_raw` | 0 | 0.0 | 157 distinct | BQ-3 | DQI-007 | Away manager as recorded in the file. |
| 60 | `HomeTrophies` | not in schema (drift field) | `home_trophies` | 0 | 0.0 | 0..4 | none | DQI-002 | Count of trophies won by the club in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 61 | `AwayTrophies` | not in schema (drift field) | `away_trophies` | 0 | 0.0 | 0..4 | none | DQI-002 | Count of trophies won by the club in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 62 | `HomeForm` | string or null; observed ok | not used | 20 | 0.2 | 286 distinct | none | - | Last results string of the home club before the match. Empty at a club's first match in the file. |
| 63 | `AwayForm` | string or null; observed ok | not used | 26 | 0.3 | 292 distinct | none | - | Last results string of the away club before the match. |
| 64 | `H2HForm` | string or null; observed ok | not used | 797 | 8.1 | 361 distinct | none | - | Last meetings string of the two clubs before the match. Empty when the clubs have not met before in the file. |
| 65 | `VAR` | string enum; observed ok | `is_var_match` | 0 | 0.0 | No 7220, Yes 2660 | none directly (era from `season_id`) | DQI-003 | Yes when VAR was in use. Only Yes/No; no `var_incidents` or `var_outcome` columns. |
| 66 | `PremierLeagueHome` | not in schema (drift field) | `pl_winner_home` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 67 | `PremierLeagueAway` | not in schema (drift field) | `pl_winner_away` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 68 | `FACupHome` | not in schema (drift field) | `fa_cup_winner_home` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 69 | `FACupAway` | not in schema (drift field) | `fa_cup_winner_away` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 70 | `CarabaoCupHome` | not in schema (drift field) | `carabao_winner_home` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 71 | `CarabaoCupAway` | not in schema (drift field) | `carabao_winner_away` | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 72 | `CommunityShieldHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 73 | `CommunityShieldAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9386, Yes 494 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 74 | `ChampionsLeagueHome` | not in schema (drift field) | `ucl_winner_home` | 0 | 0.0 | No 9766, Yes 114 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 75 | `ChampionsLeagueAway` | not in schema (drift field) | `ucl_winner_away` | 0 | 0.0 | No 9766, Yes 114 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 76 | `EuropaLeagueHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9766, Yes 114 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 77 | `EuropaLeagueAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9766, Yes 114 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 78 | `ConferenceLeagueHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9823, Yes 57 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 79 | `ConferenceLeagueAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9823, Yes 57 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 80 | `SuperCupHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9785, Yes 95 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 81 | `SuperCupAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9785, Yes 95 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 82 | `ClubWorldCupHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9804, Yes 76 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 83 | `ClubWorldCupAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9804, Yes 76 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 84 | `IntercontinentalCupHome` | not in schema (drift field) | not used | 0 | 0.0 | No 9880 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |
| 85 | `IntercontinentalCupAway` | not in schema (drift field) | not used | 0 | 0.0 | No 9880 | none | DQI-002 | Yes/No: club won this competition in the season. End-of-season value repeated on every match row; isolated in `silver.fact_team_season_summary`. |

## 🔎 Reading the table
- Null counts are non-zero only for `XGHome` (`7,022`), `XGAway` (`7,023`), `HomeForm` (`20`), `AwayForm` (`26`), `H2HForm` (`797`). Every other column is complete.
- Columns used by at least one BQ: `27` of `85`. Columns used by no BQ: `58`.
- Columns in the schema whose observed values all conform: `41` of `41`.
- Quick checks behind defect ids (DuckDB over the same file): `Attendance = 0` in `363` rows (DQI-004; not the closed-doors count, which is `387` by `crowd_regime`, DQI-013); `Time` ends with a colon in `1` row (DQI-005); shots on target above shots in `3` rows (DQI-006); first `VAR = 'Yes'` season `2019-20`; first non-null `XGHome` season `2018-19` (DQI-001).
- Defect ids DQI-007..014 are measured and logged in `issues.md`; this file only points at the column they hit.
