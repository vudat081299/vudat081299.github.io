# 🧩 DL-03 · Data Model (Medallion + Star Schema)

> **Catalog:** Polaris `epl_lakehouse` (Iceberg V2 on `s3://epl-warehouse/`) · **Sources:** `DS-01` Zenodo `22055597` (`9,880` matches · `85` cols · `26` seasons `2000-01`..`2025-26` · `46` teams · `85` referees · `157` manager spellings, not used for tenures: `DQI-007`) and `DS-08` Wikipedia "Managerial changes" (`278` change rows · `26` of `26` season pages · `42` clubs, pinned by revision id).
>
> Every count below comes from a DuckDB query on the real Zenodo CSV or on the parsed `DS-08` rows; the queries are in [🧪 Reproduce](#-reproduce).

## 🌟 Silver Star Schema

```mermaid
erDiagram
  DIM_SEASON ||--o{ FACT_MATCH : season_id
  DIM_TEAM ||--o{ FACT_MATCH : "home / away"
  DIM_REFEREE ||--o{ FACT_MATCH : referee_id
  DIM_REFEREE ||--o{ BRIDGE_REFEREE_NAME : referee_id
  DIM_MANAGER ||--o{ DIM_MANAGER_TENURE : manager_id
  DIM_TEAM ||--o{ DIM_MANAGER_TENURE : team_id
  DIM_MANAGER_TENURE ||--o{ FACT_MATCH : "home / away tenure"
  DIM_MANAGER_TENURE ||--o{ FACT_TEAM_MATCH : tenure_id
  FACT_MATCH ||--|{ FACT_TEAM_MATCH : "match_id (H & A)"
  DIM_SEASON ||--o{ FACT_TEAM_SEASON_SUMMARY : season_id
  DIM_TEAM ||--o{ FACT_TEAM_SEASON_SUMMARY : team_id
```

## 📦 Tables by Layer

| Layer | Table | Grain / PK | Partition | Core Columns / Role |
|---|---|---|---|---|
| **Bronze** | `bronze.zenodo_epl_matches_raw` *(primary)* | Raw row (`9,880`) | `Season` | `DS-01`: all `85` raw CSV cols + provenance. Invalid rows → `quarantine/`. |
| **Bronze** | `bronze.wiki_manager_changes` | Parsed change row per load (`278`); key (`_revision_id`, `_source_row_num`) | `season_id` | `DS-08`: `season_id`, `team_wiki`, `outgoing`, `manner`, `vacancy_date`, `position`, `incoming`, `appointment_date`, `team` (Zenodo club name), `incoming_interim`, `outgoing_interim` + provenance incl. `_revision_id`, `_page_title`, `_fetched_at` (`DL-04`). Contract: `contracts/schemas/wiki_manager_changes.schema.json`. |
| **Bronze** | `bronze.{football_data_odds,vaastav_fpl_gw,fpl_bootstrap,fpl_fixtures,statsbomb_matches,espn_teams,espn_scoreboard}_raw` | Source row | Season / `ingest_date` | `DS-02`..`DS-06`: multi-source Lakehouse landing (odds, player GWs, FPL/ESPN APIs, StatsBomb JSON). `DS-07` stream is schema-only in Phase 1. |
| **Silver** | `silver.dim_season` | `season_id` (`26`) | — | `season_id` (`'2000-01'`), `has_xg_era` (`>= 2018-19`), `has_var_era` (`>= 2019-20`), `is_covid_season`, `era_label`, **`xg_coverage`, `r_xg_goals`, `r_xg_sot`, `xg_usable`** (season-level xG gate, [DQI-008](#-xg-usability-dqi-008)) |
| **Silver** | `silver.dim_team` | `team_id` (`46`) | — | Canonical slug, `team_name_canonical`, `city`, `region` (`stadium_name` stays on `fact_match`) |
| **Silver** | `silver.dim_referee` | `referee_id` (`<= 85`) | — | `referee_id`, `referee_name_canonical` |
| **Silver** | `silver.bridge_referee_name` | `raw_referee_name` | — | Maps raw spelling variants → `referee_id` |
| **Silver** | `silver.dim_manager` | `manager_id` (`209` named + `unknown` + `unlisted_caretaker`) | — | **From `DS-08`**: `manager_id` (slug of the page name without "(caretaker)"/"(interim)"), `manager_name_canonical` (page spelling; NULL for the two placeholder ids), `name_source = 'DS-08'` |
| **Silver** | `silver.dim_manager_tenure` | `tenure_id` (`406`) | — | **From `DS-08`** ([spec](#-manager-tenure-from-ds-08-dqi-007)): `team_id`, `manager_id`, `tenure_seq`, `tenure_start_date`, `tenure_end_date`, `start_source`, `is_caretaker`, `first_match_date`, `last_match_date`, `matches_managed` for **BQ-3** |
| **Silver** | `silver.fact_match` | `match_id` (`9,880`) | `season_id` | `{season_id}_{home}_{away}`, `match_date`, `kickoff_ts`, `round_num` (raw, not a matchweek), **`week_day_derived`, `is_week_day_mismatch`, `season_week_num`**, FKs (`home_tenure_id`/`away_tenure_id` from `DS-08`), `stadium_name`, `attendance`, **`is_attendance_repeated`**, `is_closed_doors`, `is_derby`, `is_var_era`, goals/HT/shots/SOT/fouls/corners/cards, `xg_home`/`xg_away` (nullable, raw), provenance |
| **Silver** | `silver.fact_team_match` | `(match_id, team_id)` (`19,760`) | `season_id` | Unpivoted H/A view (`is_home`, **`team_match_no`** (1..38 within season), `team_match_seq`, `tenure_id`, `is_caretaker`, `is_manager_change`, `goals_for/against`, `goal_diff`, `points_earned`, `shot_conversion`, `xg_for/against`, cards) for **BQ-3** |
| **Silver** | `silver.fact_team_season_summary` | `(season_id, team_id)` (`520`) | — | **Standings computed from `fact_team_match`** (`played`, `won`, `drawn`, `lost`, `goals_for`, `goals_against`, `goal_diff`, `points_from_results`, `position_from_results`); raw `Season*` (`cols 32–51`) & trophy flags (`cols 60–61`, `66–85`) kept only as a flagged cross-check ([DQI-009](#-season-standings-dqi-009)) |
| **Gold** | `gold.bq1_match_outliers` | `match_id` | `season_id` | **BQ-1:** 3-axis Z-scores + IQR flags, `has_xg_data` (**gated by `dim_season.xg_usable`**), multivariate score over non-null axes, `is_multi_axis_outlier` |
| **Gold** | `gold.bq2_referee_anom` | `(referee_id, scope_key)` | — | **BQ-2:** per-match card/foul rates, `eligible_min_sample` (`>= 20`), league mean, ANOM `ldl`/`udl`, `anom_status` |
| **Gold** | `gold.bq3_team_cusum` | `(team_id, match_id)` | `season_id` | **BQ-3:** chronological `cusum_pos/neg` on goal diff & shot conversion, `rolling_5_*`, `is_manager_change` (from `DS-08` tenures), break flags |
| **Gold** | `gold.bq4_home_advantage_sprt` | `(season_id, sprt_mode, match_seq)` | `season_id` | **BQ-4:** both `decisive_only` (`exclude_draws=true`) & `all_matches` modes: `llr_step`, `cum_llr`, `bound_a/b`, `sprt_decision`, `home_advantage_index` |
| **Gold** | `gold.dataset_meta` | `table_name` | — | Freshness, row counts, seasons covered, `xg_non_null_pct`, active `L-xx` caveats |
| **Ops** | `ops.{pipeline_runs,dq_results,system_metrics}` | `(run_id, step)` | `run_date` | Dagster runs, `dbt test` results, container stats (`DL-06`) |

## 🛠️ Hygiene Rules

- **Typing:** `'0001'` → `'2000-01'`; `Year/Month/Day/Time` → `match_date` & `kickoff_ts`; float counts → `INT`; `'Yes'`/`'No'` → `BOOL`; drop opaque `HomeForm`/`AwayForm`/`H2HForm` from Silver.
- **Nullable epochs:** Keep `xg_home` (`7,022` nulls) & `xg_away` (`7,023` nulls) as `NULL` — never impute. Non-null xG is still not usable in any season ([DQI-008](#-xg-usability-dqi-008)).
- **Closed doors:** Flag `is_closed_doors = (attendance == 0)` (`6` in `2019-20`, `357` in `2020-21`) instead of relying solely on season. Correction (measured): the `2019-20` restart from `2020-06-17` has `92` matches played behind closed doors, of which only `6` carry `Attendance = 0`; `86` carry a crowd `> 0`. `attendance == 0` therefore under-counts closed-doors matches for **BQ-4** (required change R-07 below).
- **Iceberg writes:** Avoid `CREATE OR REPLACE` on DuckDB-attached Polaris tables; use `DROP` + `CREATE` or staging swap.
- **Flag, never impute:** every defect below adds a boolean or a season-level gate; raw values stay in Silver unchanged.

## 👔 Manager tenure from DS-08 (DQI-007)

Zenodo `HomeManager`/`AwayManager` cannot place a manager change in time: within a team-season the name changes `168` times, all `168` at the team's first match of a calendar year, and never in `2024-25` or `2025-26`. Only `18` of `195` in-season `DS-08` changes have a Zenodo change within [`vacancy_date − 3 d`, `appointment_date + 21 d`]; the two sources disagree on "changed manager in season" for `137` of `520` team-seasons. `silver.dim_manager` and `silver.dim_manager_tenure` are therefore built from `bronze.wiki_manager_changes` (`DS-08`) only.

**Grain and keys**

| Table | Grain | Key | Rows |
|---|---|---|---|
| `silver.dim_manager` | one manager name as written on the `DS-08` pages | `manager_id` = slug of the name with any parenthesised marker removed, accents stripped | `209` holding ≥ `1` match + `unknown` + `unlisted_caretaker` |
| `silver.dim_manager_tenure` | one uninterrupted spell of one manager (or caretaker gap) at one club | `tenure_id = {team_id}_{manager_id}_{tenure_seq}` (CLAUDE.md convention; `tenure_seq` counts that manager's spells at that club, max `4`) | `406` |
| `silver.fact_team_match` | one team in one match | (`match_id`, `team_id`) → exactly one `tenure_id` | `19,760` (all assigned) |

**Placing a change on the team timeline** (`team_id` = slug of the parsed `team` column; all `42` `DS-08` clubs map to a `DS-01` `team_id`)

1. A team match belongs to the latest `DS-08` row of the same club and the same contiguous EPL spell whose `vacancy_date` is **strictly before** `match_date`. A match on the vacancy date stays with the outgoing manager.
2. If `match_date >= appointment_date` of that row → the row's `incoming` manager. Otherwise the match falls in the gap between vacancy and appointment → `manager_id = 'unlisted_caretaker'`, `is_caretaker = TRUE`.
3. No such row → the spell's first `DS-08` row's `outgoing` manager (`start_source = 'spell_start'`, `tenure_start_date = NULL`: the real start lies before 2000-01 or outside the EPL). A spell with no `DS-08` row at all → `manager_id = 'unknown'`.
4. A new tenure starts whenever the segment changes, except when the same named manager continues (a caretaker made permanent: `3`; the same manager across a relegation and return: `4`). `unknown` and `unlisted_caretaker` never merge.
5. `is_manager_change` = first match of a tenure, except a club's first match in scope: `360` team-matches, `239` of them inside a season (`team_match_no > 1`).

**Columns of `silver.dim_manager_tenure`**

| Column | Rule |
|---|---|
| `tenure_start_date` | `appointment_date` of the `DS-08` row (`start_source = 'ds08_appointment'`, `273` tenures); `vacancy_date` for an `unlisted_caretaker` gap (`47`); `NULL` for `spell_start` (`86`) |
| `tenure_end_date` | `vacancy_date` of the next `DS-08` row of the club whose `outgoing` ends this tenure; `NULL` when still open at the end of scope or when the club left the EPL first |
| `first_match_date`, `last_match_date`, `matches_managed` | from the team matches assigned above (EPL league matches only) |
| `is_caretaker` | `TRUE` for incoming names marked interim/caretaker/acting on the page (`39` tenures) and for every `unlisted_caretaker` gap (`47` tenures, `97` team-matches) |
| `start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num` | `_revision_id`, `season_id`, `_source_row_num` of the `DS-08` row that opened the tenure (`320` tenures); NULL for `spell_start` and `unknown` (trace-back, `DL-04`) |

**Caveats (Observation, not defects of our code)**

- `DS-08` lists changes only while the club is in the EPL: `21` consecutive rows of a club break the name chain (next `outgoing` ≠ previous `incoming`), and all `21` straddle a non-EPL season; `0` breaks inside a continuous EPL spell. The rule in step 3 starts a new tenure at the return season for those.
- `28` spells (`1,596` team-matches; `21` clubs, e.g. `blackpool`, `coventry`, `ipswich`, `luton` with no row at all) have no `DS-08` row, so `manager_id = 'unknown'`. Do not fill them from Zenodo: `9` of these `28` spells show two Zenodo names although `DS-08` lists no change.

**Zenodo columns as cross-check only.** `home_manager_id`/`away_manager_id` stay in `silver.fact_match` (raw slug) for one warn-level comparison (rule for `DQI-007` in `contracts/dq-rules.yaml`): per team-match the last name token of the Zenodo slug equals the `DS-08` `manager_id` in `13,360` of `18,067` team-matches with a named `DS-08` manager (`73.9 %`). No Silver/Gold column may take a manager, tenure, or change date from Zenodo.

## 📈 xG usability (DQI-008)

`silver.dim_season.xg_usable = (xg_coverage >= 0.95 AND r_xg_goals >= 0.3 AND r_xg_sot >= 0.3)`, where `xg_coverage` = share of matches with both `xg_home` and `xg_away`, and `r_*` are Pearson correlations at team-match level (`xg_for` vs `goals_for`, `xg_for` vs `shots_on_target_for`).

| Season | Coverage | r(xG, goals) | r(xG, SOT) | `xg_usable` |
|---|---|---|---|---|
| `2000-01`..`2017-18` | `0` | — | — | false |
| `2018-19` | `197 / 380` | `0.558` | `0.647` | false (coverage) |
| `2019-20` | `380 / 380` | `0.051` | `0.068` | false |
| `2020-21` | `380 / 380` | `0.015` | `0.049` | false |
| `2021-22` | `380 / 380` | `0.090` | `0.068` | false |
| `2022-23` | `380 / 380` | `0.014` | `0.044` | false |
| `2023-24` | `380 / 380` | `0.038` | `0.002` | false |
| `2024-25` | `380 / 380` | `0.020` | `0.019` | false |
| `2025-26` | `380 / 380` | `0.009` | `0.034` | false |

- From `2019-20` xG is present for every match but belongs to other matches (only `162`..`311` distinct (`xg_home`, `xg_away`) pairs per `380` matches). Result: `0` usable seasons.
- `gold.bq1_match_outliers.has_xg_data` must be `xg_home IS NOT NULL AND xg_away IS NOT NULL AND dim_season.xg_usable`. Today it is `TRUE` for `2,857` matches; with the gate it is `TRUE` for `0`, so the xG axis falls back to the non-xG axis for every match. `xg_total` is `NULL` whenever `has_xg_data` is false.
- `silver.fact_match.xg_home`/`xg_away` keep the raw values (no imputation, no deletion); only consumers apply the gate.

## 🏆 Season standings (DQI-009)

`silver.fact_team_season_summary` computes the table from `silver.fact_team_match`: `played`, `won`, `drawn`, `lost`, `goals_for`, `goals_against`, `goal_diff`, `points_from_results` (3/1/0), `position_from_results` = `RANK()` by points, goal difference, goals for. Raw `Season*` columns are kept as `raw_home_*` (from the club's home rows) and `raw_away_*` (from its away rows) with flags; no consumer reads them as the standing.

| Flag | Rule | Count |
|---|---|---|
| `raw_sides_disagree` | home-row and away-row `Season*` tuples differ | `28` team-seasons |
| `raw_home_contradicts_results` | home-row W/D/L/GF/GA ≠ computed | `22` (all `20` of `2024-25` + `2002-03 bolton`, `2003-04 birmingham`) |
| `raw_away_contradicts_results` | away-row W/D/L/GF/GA ≠ computed | `3` (`2001-02 bolton`; `2009-10 birmingham` and `bolton`, values swapped between the two clubs) |
| `raw_points_differ` | raw points ≠ `points_from_results` with equal W/D/L | `2` (`2009-10 portsmouth` both sides `−9`; `2023-24 everton` home side `−8`) |

- `2024-25` home rows carry the `2023-24` table: `15` of the `17` clubs present in both seasons have exactly their `2023-24` W/D/L/GF/GA there; away rows match `2024-25` results for `20` of `20`.
- Points deductions are not modelled: the file shows two, not every one (`2023-24 nottingham_forest` raw `36` = results). `position_from_results` is a results table, not the official table.
- Picking "the row with the latest `match_date`" (current dbt model) returns the home or away version depending on the last fixture; replace with the computed columns.

## 🗓️ Matchweek and weekday (DQI-010, DQI-011)

- Raw `Round` → `fact_match.round_num` is stored as delivered and must not be read as a matchweek. From `2019-20` a season has `24`..`35` distinct `Round` values and a team appears up to `5` times in one `Round` (`1,723` team-round pairs with a repeat); before `2019-20` there are `37`..`38` values but still `593` team-round repeats.
- Match order (BQ-3, BQ-4) uses `match_date`, `kickoff_ts`, `match_id`. The derived per-team matchweek is `fact_team_match.team_match_no = ROW_NUMBER() OVER (PARTITION BY season_id, team_id ORDER BY match_date, kickoff_ts, match_id)` (1..38 for every team-season). `team_match_seq` (across seasons) stays for BQ-3.
- `fact_match.season_week_num = DATE_DIFF('week', DATE_TRUNC('week', first match date of the season), DATE_TRUNC('week', match_date)) + 1` is a calendar week for grouping/display only, not the official matchweek.
- `fact_match.week_day_derived = STRFTIME(match_date, '%a')`; `is_week_day_mismatch = (week_day <> week_day_derived)`: `1,849` rows (`1,843` from `2019-20`, `229`..`300` per season; `6` before). Any weekday shown or grouped uses `week_day_derived`.

## 🎟️ Attendance (DQI-012)

- `fact_match.is_attendance_repeated = (attendance > 0 AND attendance = LAG(attendance) over file order (_source_row_num) AND stadium_name <> LAG(stadium_name))`: `521` matches (`2009-10` `3`, `2019-20` `172`, `2020-21` `7`, `2021-22` `34`, `2023-24` `83`, `2024-25` `110`, `2025-26` `112`).
- Flag only: `attendance` keeps the raw value; no imputation, no NULLing. Any attendance metric excludes flagged rows or shows them as such.

## 🔗 BQ → data traceability

| BQ | Question (one line) | Silver tables / columns | DQ gate | `serving.yaml` fields fed |
|---|---|---|---|---|
| BQ-1 | Which matches are anomalous on several dimensions at once? | `fact_match` goals, `home/away_shots`, `*_shots_on_target`, `*_fouls`, `*_yellow`, `*_red`, `xg_home/xg_away`; `dim_season.xg_usable`, `era_label`; `dim_team` names | `DQ-001`..`DQ-004`, `DQ-005`/`DQ-006` (xG nulls), `DQ-010`; season xG gate (`DQI-008`) | `gold.bq1_match_outliers`: all fields; `has_xg_data`, `xg_total`, `z_shots_xg` require R-01 |
| BQ-2 | Do referees card at rates different from the league mean? | `fact_match.referee_id`, `*_yellow`, `*_red`, `*_fouls`, `season_id`/`is_var_era`; `dim_referee`, `bridge_referee_name` | `DQ-001`, `DQ-002` (`referee_id` not null), `DQ-007` | `gold.bq2_referee_anom`: all fields supported |
| BQ-3 | When did a team's performance shift, and did it coincide with a manager change? | `fact_team_match` (`team_match_seq`, `team_match_no`, `goal_diff`, `shot_conversion`, `tenure_id`, `is_caretaker`, `is_manager_change`); `dim_manager_tenure`, `dim_manager` (both from `DS-08`) | `DQ-007`, `DQ-008`, `DQ-011`; `DS-08` schema + DQI-007 cross-check rule | `gold.bq3_team_cusum`: `manager_id`, `manager_name_canonical`, `tenure_id`, `tenure_start_date`, `is_manager_change`, `break_near_manager_change` require R-02..R-04; others supported |
| BQ-4 | Is home advantage real, and did it vanish in the fanless season? | `fact_match.result`, `match_date`, `kickoff_ts`, `is_closed_doors`, `is_derby`, `attendance`, `is_attendance_repeated`; `dim_season.era_label` | `DQ-001`, `DQ-004`, `DQ-012` | `gold.bq4_home_advantage_sprt`: `is_closed_doors` requires R-07, `attendance` requires R-08; others supported |
| all | Header badges | `dim_season.xg_usable` | — | `gold.dataset_meta.xg_non_null_pct` (`28.93 %`) is true but misleading; R-05 |

**Required changes (owners `03-architecture` = BE, `04-dashboard`); data layer does not edit `dbt/`, `pipelines/`, or `serving.yaml`.**

| ID | Owner | Change |
|---|---|---|
| R-01 | 03 | `bq1_match_outliers.has_xg_data` = both xG non-null **AND** `dim_season.xg_usable`; `xg_total` NULL when false; `z_shots_xg` then uses the non-xG axis for all `9,880` matches. Add `xg_coverage`, `r_xg_goals`, `r_xg_sot`, `xg_usable` to `dim_season`. |
| R-02 | 03 | Ingest `DS-08` to `bronze.wiki_manager_changes` validated by `wiki_manager_changes.schema.json`, with `_revision_id`, `_page_title`, `_fetched_at` on every row. |
| R-03 | 03 | Rebuild `dim_manager`, `dim_manager_tenure` from `DS-08` per [the spec](#-manager-tenure-from-ds-08-dqi-007) (expect `406` tenures, `19,760` assigned team-matches, `360` changes); `fact_match` `home/away_tenure_id` and `fact_team_match.tenure_id`/`is_manager_change` from that assignment, not from Zenodo names. |
| R-04 | 03 → 04 | `gold.bq3_team_cusum`: `tenure_start_date` means the `DS-08` appointment date (NULL for `spell_start`); add `is_caretaker` and `tenure_start_source` to the view so caretaker spells and unknown managers are not shown as real changes or names. Dashboard shows CC BY-SA attribution with the revision link on the BQ-3 page. |
| R-05 | 03 → 04 | `gold.dataset_meta`: add `xg_usable_seasons` (`0` today) next to `xg_non_null_pct`; header badge must not imply xG is used. |
| R-06 | 03 | `fact_team_season_summary`: computed standings + flagged raw cross-check (table above), not "latest row". |
| R-07 | 03 → 04 | `is_closed_doors` from a date calendar (restart `2020-06-17` onward and the restricted windows of `2020-21`), not `attendance == 0` (misses `86` closed-doors matches of `2019-20`). The calendar dates need a cited reference source; see open question in the issue log. |
| R-08 | 03 → 04 | Add `is_attendance_repeated`, `week_day_derived`, `is_week_day_mismatch`, `team_match_no`, `season_week_num` to Silver; dashboard never labels `round_num` as matchweek and filters/flags repeated attendance. |
| R-09 | 03 | Carry `_source_row_num` from staging into `silver.fact_match` (it stops at staging today) and the `start_ds08_*` columns into `dim_manager_tenure`, so the trace-back checks of `DL-04` can run. |

## 🧪 Reproduce

DuckDB, on Silver as built today (`fact_match`, `fact_team_match`) and on `bronze.wiki_manager_changes`.

```sql
-- DQI-007: Zenodo manager changes inside a team-season, and how many fall on a new calendar year
-- (today's fact_team_match.manager_id is the Zenodo slug; after R-03 use fact_match.home/away_manager_id)
WITH t AS (SELECT team_id, season_id, match_date, manager_id,
             LAG(manager_id) OVER w AS prev_m, LAG(match_date) OVER w AS prev_d
           FROM silver.fact_team_match WINDOW w AS (PARTITION BY season_id, team_id ORDER BY match_date, kickoff_ts, match_id))
SELECT count(*), count(*) FILTER (WHERE year(prev_d) < year(match_date)),
       count(*) FILTER (WHERE season_id >= '2024-25')
FROM t WHERE prev_m IS NOT NULL AND prev_m <> manager_id;                     -- 168, 168, 0

-- DQI-008: per-season xG gate inputs
SELECT season_id, count(*) FILTER (WHERE xg_for IS NOT NULL AND xg_against IS NOT NULL) / 2 AS matches_with_xg,
       corr(xg_for, goals_for) AS r_xg_goals, corr(xg_for, shots_on_target_for) AS r_xg_sot
FROM silver.fact_team_match GROUP BY 1 ORDER BY 1;

-- DQI-009: raw Season* vs results (one side shown; repeat with the Away columns)
WITH c AS (SELECT season_id, team_id, sum((goals_for > goals_against)::INT) w, sum((goals_for = goals_against)::INT) d,
                  sum((goals_for < goals_against)::INT) l, sum(goals_for) gf, sum(goals_against) ga
           FROM silver.fact_team_match GROUP BY ALL),
h AS (SELECT DISTINCT season_id, home_team_id AS team_id, season_win_home w, season_draw_home d, season_loss_home l,
             season_gf_home gf, season_ga_home ga FROM staging.stg_zenodo_epl_matches)
SELECT count(*) FILTER (WHERE (h.w, h.d, h.l, h.gf, h.ga) <> (c.w, c.d, c.l, c.gf, c.ga)) FROM h JOIN c USING (season_id, team_id);  -- 22

-- DQI-010 / DQI-011
SELECT season_id >= '2019-20' AS from_2019, min(r), max(r), sum(rep), max(mx) FROM (
  SELECT season_id, count(DISTINCT round_num) r, count(*) FILTER (WHERE c > 1) rep, max(c) mx FROM (
    SELECT season_id, round_num, team_id, count(*) c FROM silver.fact_team_match GROUP BY ALL) GROUP BY 1) GROUP BY 1;
                                                                              -- false: 37, 38, 593, 4 | true: 24, 35, 1723, 5
SELECT count(*), count(*) FILTER (WHERE season_id >= '2019-20')
FROM silver.fact_match WHERE week_day <> strftime(match_date, '%a');         -- 1849, 1843

-- DQI-012 (file order)
SELECT count(*) FROM (SELECT attendance a, stadium_name s, LAG(attendance) OVER o pa, LAG(stadium_name) OVER o ps
                      FROM staging.stg_zenodo_epl_matches WINDOW o AS (ORDER BY _source_row_num))
WHERE a > 0 AND a = pa AND s <> ps;                                          -- 521

-- Closed doors: 2019-20 restart
SELECT count(*), count(*) FILTER (WHERE attendance = 0) FROM silver.fact_match
WHERE season_id = '2019-20' AND match_date >= DATE '2020-06-17';             -- 92, 6
```

Tenure assignment (reference implementation of the spec above; on the real data it returns `406` distinct `tenure_id`, `360` changes, `47` caretaker gaps over `97` team-matches, `28` unknown spells over `1,596` team-matches):

```sql
CREATE MACRO mslug(x) AS trim(lower(regexp_replace(strip_accents(regexp_replace(x, '\(.*?\)', '', 'g')), '[^a-zA-Z0-9]+', '_', 'g')), '_');
CREATE TEMP TABLE ts AS                                   -- contiguous EPL spells of a club
SELECT team_id, season_id,
       dense_rank() OVER (ORDER BY season_id) - row_number() OVER (PARTITION BY team_id ORDER BY season_id) AS spell_key
FROM (SELECT DISTINCT team_id, season_id FROM silver.fact_team_match);
CREATE TEMP TABLE ev AS                                   -- DS-08 rows placed in a spell
SELECT row_number() OVER (ORDER BY w.season_id, w._source_row_num) AS ds08_row, ts.team_id, ts.spell_key,
       w.vacancy_date::DATE AS vacancy_date, w.appointment_date::DATE AS appointment_date,
       mslug(w.outgoing) AS out_id, mslug(w.incoming) AS in_id, w.incoming_interim AS is_caretaker
FROM bronze.wiki_manager_changes w
JOIN ts ON ts.team_id = trim(lower(regexp_replace(w.team, '[^a-zA-Z0-9]+', '_', 'g')), '_') AND ts.season_id = w.season_id;
CREATE TEMP TABLE seg AS                                  -- each team-match -> manager segment
WITH m AS (SELECT f.*, ts.spell_key FROM silver.fact_team_match f JOIN ts USING (team_id, season_id)),
last_ev AS (SELECT m.match_id, m.team_id, arg_max(e.ds08_row, (e.vacancy_date, e.appointment_date, e.ds08_row)) AS ds08_row
            FROM m JOIN ev e ON e.team_id = m.team_id AND e.spell_key = m.spell_key AND e.vacancy_date < m.match_date
            GROUP BY ALL),
spell_first AS (SELECT team_id, spell_key, arg_min(out_id, (vacancy_date, appointment_date, ds08_row)) AS out_id
                FROM ev GROUP BY ALL)
SELECT m.match_id, m.team_id, m.season_id, m.match_date, m.kickoff_ts,
  CASE WHEN e.ds08_row IS NULL THEN coalesce(sf.out_id, 'unknown')
       WHEN m.match_date >= e.appointment_date THEN e.in_id ELSE 'unlisted_caretaker' END AS manager_id,
  CASE WHEN e.ds08_row IS NULL THEN 'spell_start'
       WHEN m.match_date >= e.appointment_date THEN 'ds08_appointment' ELSE 'unlisted_caretaker' END AS start_source,
  CASE WHEN e.ds08_row IS NULL THEN FALSE
       WHEN m.match_date >= e.appointment_date THEN e.is_caretaker ELSE TRUE END AS is_caretaker,
  CASE WHEN e.ds08_row IS NULL THEN NULL WHEN m.match_date >= e.appointment_date THEN e.appointment_date
       ELSE e.vacancy_date END AS segment_start_date,
  coalesce(e.ds08_row || CASE WHEN m.match_date >= e.appointment_date THEN 'in' ELSE 'gap' END, 'start' || m.spell_key) AS seg_key
FROM m LEFT JOIN last_ev le USING (match_id, team_id) LEFT JOIN ev e ON e.ds08_row = le.ds08_row
LEFT JOIN spell_first sf ON sf.team_id = m.team_id AND sf.spell_key = m.spell_key;
CREATE TEMP TABLE team_match_tenure AS                    -- new tenure unless the same named manager continues
WITH o AS (SELECT *, lag(seg_key) OVER w AS prev_seg, lag(manager_id) OVER w AS prev_mgr
           FROM seg WINDOW w AS (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id)),
b AS (SELECT *, (prev_seg IS NULL OR (seg_key <> prev_seg AND NOT (manager_id = prev_mgr
          AND manager_id NOT IN ('unknown', 'unlisted_caretaker')))) AS is_new FROM o),
g AS (SELECT *, sum(is_new::INT) OVER (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id) AS tenure_no FROM b)
SELECT *, team_id || '_' || manager_id || '_' || dense_rank() OVER (PARTITION BY team_id, manager_id ORDER BY tenure_no) AS tenure_id,
       (is_new AND prev_seg IS NOT NULL) AS is_manager_change FROM g;
```
