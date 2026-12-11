# 🧩 DL-03 · Data Model (Medallion + Star Schema)

> **Catalog:** Polaris `epl_lakehouse` (Iceberg V2 on `s3://epl-warehouse/`) · **Sources:** `DS-01` Zenodo `22055597` (`9,880` matches · `85` cols · `26` seasons `2000-01`..`2025-26` · `46` teams · `85` referees; manager columns unusable for tenures: `DQI-007`) and `DS-08` Wikipedia "Managerial changes" (`278` change rows · `26` of `26` season pages · `42` clubs, pinned by revision id).
>
> Every count below comes from a DuckDB query on the real Zenodo CSV or on the parsed `DS-08` rows. Evidence and one query per defect: [`issues.md`](issues.md), by `DQI-xxx` id. The tenure reference SQL is in [Manager tenure](#-manager-tenure-from-ds-08-dqi-007).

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
```

## 📦 Tables by Layer

| Layer | Table | Grain / PK | Partition | Core Columns / Role |
|---|---|---|---|---|
| **Bronze** | `bronze.zenodo_epl_matches_raw` *(primary)* | Raw row (`9,880`) | `Season` | `DS-01`: all `85` raw CSV cols + provenance. Invalid rows → `quarantine/`. |
| **Bronze** | `bronze.wiki_manager_changes` | Parsed change row per load (`278`); key (`_revision_id`, `_source_row_num`) | — | `DS-08`: `season_id`, `team_wiki`, `outgoing`, `manner`, `vacancy_date`, `position`, `incoming`, `appointment_date`, `team` (Zenodo club name), `incoming_interim`, `outgoing_interim` + provenance incl. `_revision_id`, `_source_row_num`, `_page_title`, `_fetched_at` (`DL-04`). Contract: `contracts/schemas/wiki_manager_changes.schema.json`. |
| **Bronze** | `bronze.{football_data_odds,vaastav_fpl_gw,fpl_bootstrap,fpl_fixtures,statsbomb_matches,espn_teams,espn_scoreboard}_raw` | Source row | Season / `ingest_date` | `DS-02`..`DS-06`: multi-source Lakehouse landing (odds, player GWs, FPL/ESPN APIs, StatsBomb JSON). `DS-07` stream is schema-only in Phase 1. |
| **Silver** | `silver.dim_season` | `season_id` (`26`) | — | `season_id` (`'2000-01'`), `has_xg_era` (`>= 2018-19`), `has_var_era` (`>= 2019-20`), `is_covid_season`, `era_label` |
| **Silver** | `silver.dim_team` | `team_id` (`46`) | — | Canonical slug, `team_name_canonical`, `city`, `region` (`stadium_name` stays on `fact_match`) |
| **Silver** | `silver.dim_referee` | `referee_id` (`85`) | — | `referee_id`, `referee_name_canonical` |
| **Silver** | `silver.bridge_referee_name` | `raw_referee_name` | — | Maps raw names → `referee_id` (`0` near-duplicate pairs, `DQ-028`) |
| **Silver** | `silver.dim_manager` | `manager_id` (`211` = `209` named + `unknown` + `unlisted_caretaker`) | — | **From `DS-08`**: `manager_id` (slug of the page name without "(caretaker)"/"(interim)", accents stripped), `manager_name_canonical` (page spelling with the parenthesised marker removed; NULL for the two placeholder ids), `name_source = 'DS-08'` |
| **Silver** | `silver.int_team_match_base` | `(match_id, team_id)` (`19,760`) | — | Intermediate: `staging.stg_zenodo_epl_matches` unpivoted (`match_id`, `team_id`, `season_id`, `match_date`, `kickoff_ts`); input of the tenure assignment, so `dim_manager_tenure` does not depend on `fact_match` / `fact_team_match` |
| **Silver** | `silver.int_team_match_tenure` | `(match_id, team_id)` (`19,760`) | — | Intermediate: tenure assignment per team-match ([spec](#-manager-tenure-from-ds-08-dqi-007)): `match_id`, `team_id`, `tenure_id`, `manager_id`, `is_caretaker`, `is_manager_change`; input of `dim_manager_tenure` and `fact_team_match` |
| **Silver** | `silver.dim_manager_tenure` | `tenure_id` (`406`) | — | **From `DS-08`** ([spec](#-manager-tenure-from-ds-08-dqi-007)): `team_id`, `manager_id`, `tenure_seq`, `tenure_start_date`, `tenure_end_date`, `start_source`, `is_caretaker`, `first_match_date`, `last_match_date`, `matches_managed`, `start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num` for **BQ-3** |
| **Silver** | `silver.fact_match` | `match_id` (`9,880`) | `season_id` | `{season_id}_{home}_{away}`, `_source_row_num`, `match_date`, `kickoff_ts` (tie-break only from `2019-20`), `round_num` (raw, not a matchweek: `DQI-010`), FKs (`home_tenure_id`/`away_tenure_id`, `home_manager_id`/`away_manager_id` = `DS-08` `manager_id`), `stadium_name`, `attendance` (raw, no BQ reads it: `DQI-012`), **`crowd_regime`** (a `CASE` on `match_date` per Hygiene Rules), `is_closed_doors` (from `crowd_regime`), `is_derby`, `is_var_era`, goals/HT/shots/SOT/fouls/corners/cards, `xg_home`/`xg_away` (nullable, raw, not read by any BQ), provenance |
| **Silver** | `silver.fact_team_match` | `(match_id, team_id)` (`19,760`) | `season_id` | Unpivoted H/A view (`is_home`, **`team_match_no`** (1..38 within season), `team_match_seq`, `manager_id` (`DS-08`), `tenure_id`, **`is_caretaker`**, `is_manager_change`, `goals_for/against`, `goal_diff`, `points_earned`, `shot_conversion` (goals / shots), `xg_for/against`, cards) for **BQ-3** |
| **Silver** | `silver.fact_match_odds` | `match_id` (`9,880`) | `season_id` | **From `DS-02`**: pre-match bookmaker consensus odds (`Avg > BbAv > B365 > WH > IW > ...`), vig-normalized `implied_prob_{home,draw,away,actual}`, Shannon `upset_surprisal` (`-log2(p_actual)`), `is_underdog_win`, `score_matches_ds01`, `date_matches_ds01` (`DQ-031`) |
| **Gold** | `gold.bq1_match_outliers` | `match_id` | `season_id` | **BQ-1 (`DS-01` + `DS-02`):** preserves 4-axis within-season Z-score + IQR flags (`goals`, `shots_on_target`, `cards`, `fouls`; no xG per `DQI-008`) and adds `DS-02` market upset axis (`z_upset`, `is_upset_outlier`, `axes_flagged_5`, `is_multi_axis_5`, `multi_axis_score_5`, `outlier_rank_5`) plus `scoreline`, `referee_name`, `is_derby`, `crowd_regime` |
| **Gold** | `gold.bq2_referee_anom` | `(referee_id, scope_key)` | — | **BQ-2:** per-match card/foul rates, `eligible_min_sample` (`>= 20`), league mean, ANOM `ldl`/`udl`, `anom_status` |
| **Gold** | `gold.bq3_team_cusum` | `(team_id, match_id)` | `season_id` | **BQ-3:** chronological `cusum_pos/neg` on goal diff & shot conversion, `rolling_5_*`, `is_manager_change`, `is_caretaker`, `tenure_start_source`, `start_ds08_revision_id` (from `DS-08` tenures), break flags |
| **Gold** | `gold.bq4_home_advantage_sprt` | `(season_id, sprt_mode, match_seq)` | `season_id` | **BQ-4:** both `decisive_only` (`exclude_draws=true`) & `all_matches` modes: `llr_step`, `cum_llr`, `bound_a/b`, `sprt_decision`, `home_advantage_index`, `crowd_regime` |
| **Gold** | `gold.dataset_meta` | `table_name` | — | Freshness, row counts, seasons covered, `xg_non_null_pct`, active `L-xx` / `DQI-xxx` caveats |
| **Ops** | `ops.{pipeline_runs,dq_results,system_metrics}` | `(run_id, step)` | `run_date` | Dagster runs, `dbt test` results, container stats (`DL-06`) |

## 🛠️ Hygiene Rules

- **Typing:** `'0001'` → `'2000-01'`; `Year/Month/Day/Time` → `match_date` & `kickoff_ts`; float counts → `INT`; `'Yes'`/`'No'` → `BOOL`; drop opaque `HomeForm`/`AwayForm`/`H2HForm` from Silver.
- **xG:** keep `xg_home` (`7,022` nulls) & `xg_away` (`7,023` nulls) as loaded, never impute. `0` of `26` seasons have usable xG (`DQI-008`), so no BQ-1 score uses xG (`DQ-016`, `REQ-01`).
- **BQ-1 standardisation:** every z-score and IQR of BQ-1 is computed within `season_id`, never pooled across seasons: the shots-on-target series breaks at `2013-14` (`DQI-014`, `DQ-027`, `REQ-02`).
- **Closed doors:** `is_closed_doors = (crowd_regime = 'closed_doors')`. `crowd_regime` comes from the match date only, never from `attendance`: `limited` in the December window `2020-12-02`..`2021-01-03` and the May window `2021-05-17`..`2021-05-23` (`85`); `closed_doors` in `2020-06-17`..`2021-05-23` outside those windows (`387` = `92` `2019-20` restart + `295` `2020-21`); `normal` otherwise (`9,408`). The rule `attendance = 0` misses `86` closed-doors matches with `Attendance > 0` and flags `62` `limited` matches (`148`; `DQI-013`, `DQI-004`, `REQ-07`). `limited` follows Q-03.
- **Match order:** BQ-3 and BQ-4 order by `match_date`, `kickoff_ts`, `match_id`; never by `round_num` (`DQI-010`) or `week_day` (`DQI-011`).
- **Not served:** raw `Season*` end-of-season columns (`DQI-009`) and `attendance` (`DQI-012`) are read by no BQ.
- **Iceberg writes:** Avoid `CREATE OR REPLACE` on DuckDB-attached Polaris tables; use `DROP` + `CREATE` or staging swap.
- **Flag, never impute:** raw values stay in Silver unchanged.

## 👔 Manager tenure from DS-08 (DQI-007)

Zenodo `HomeManager`/`AwayManager` change only at a club's first match of a calendar year and never in `2024-25`/`2025-26` (evidence: [`issues.md`](issues.md) `DQI-007`). `silver.dim_manager`, `silver.dim_manager_tenure` and every `manager_id` in Silver and Gold therefore come from `bronze.wiki_manager_changes` (`DS-08`) only. Zenodo manager names stay in Bronze; no Silver or Gold column reads them.

**Fallback.** If 01 rejects `DS-08` as a second source (Q-08), drop the manager overlay from BQ-3 (`manager_*`, `tenure_*`, `is_caretaker`, `is_manager_change`, `break_near_manager_change`); team CUSUM runs unchanged.

**Grain and keys**

| Table | Grain | Key | Rows |
|---|---|---|---|
| `silver.dim_manager` | one manager name as written on the `DS-08` pages | `manager_id` = slug of the name with any parenthesised marker removed, accents stripped | `209` holding ≥ `1` match + `unknown` + `unlisted_caretaker` = `211` |
| `silver.dim_manager_tenure` | one uninterrupted spell of one manager (or caretaker gap) at one club | `tenure_id = {team_id}_{manager_id}_{tenure_seq}` (CLAUDE.md convention; `tenure_seq` counts that manager's spells at that club, max `4`) | `406` |
| `silver.int_team_match_base` | one team in one match | (`match_id`, `team_id`) | `19,760` |
| `silver.int_team_match_tenure` | one team in one match with its tenure: `tenure_id`, `manager_id`, `is_caretaker`, `is_manager_change` | (`match_id`, `team_id`) | `19,760` |
| `silver.fact_team_match` | one team in one match | (`match_id`, `team_id`) → exactly one `tenure_id` | `19,760` (all assigned) |

**Build order (no cycle):** `staging.stg_zenodo_epl_matches` → `silver.int_team_match_base` → `silver.int_team_match_tenure` → `silver.dim_manager_tenure` → `silver.fact_match` → `silver.fact_team_match`. The tenure assignment never reads `fact_match` or `fact_team_match`.

**Input.** `278` `DS-08` rows, all `278` placed on a club-season of the EPL (`team_id` = slug of the parsed `team` column; `42` clubs). NULL handling: `contracts/sources.yaml` DS-08 `parse_rules.nulls` (`0` such rows today); the reference SQL follows it (a NULL-`team` row drops out of the join, a NULL `appointment_date` gives an `unlisted_caretaker` gap with `tenure_end_date` NULL).

**Placing a change on the team timeline** (input `silver.int_team_match_base`; a spell = consecutive EPL seasons of a club, `95` spells)

1. A team match belongs to the latest `DS-08` row of the same club and the same spell whose `vacancy_date` is **strictly before** `match_date`. A match on the vacancy date stays with the outgoing manager.
2. If `match_date >= appointment_date` of that row → the row's `incoming` manager. Otherwise the match falls in the gap between vacancy and appointment → `manager_id = 'unlisted_caretaker'`, `is_caretaker = TRUE`.
3. No such row → the spell's first `DS-08` row's `outgoing` manager (`start_source = 'spell_start'`, `tenure_start_date = NULL`: the real start lies before `2000-01` or outside the EPL). A spell with no `DS-08` row at all → `manager_id = 'unknown'` (`28` spells, `1,596` team-matches); never fill these from Zenodo.
4. A new tenure starts whenever the segment changes, except when the same named manager continues (a caretaker made permanent, or the same manager across a relegation and return). `unknown` and `unlisted_caretaker` never merge.
5. `is_manager_change` = first match of a new tenure **and** the club's previous team-match is in the same season or the immediately previous season. The first match of a club returning to the EPL is not a change (no previous EPL match in the same spell). FALSE (never NULL) at a club's first team-match. Result: `315` team-matches = `239` inside a season + `76` at a season boundary (the rule without the return-spell clause would give `360`; the `45` removed are all return-spell starts).

**Columns of `silver.dim_manager_tenure`** (`406` rows)

| Column | Rule | Count |
|---|---|---|
| `tenure_start_date` | `appointment_date` of the `DS-08` row (`start_source = 'ds08_appointment'`); `vacancy_date` for an `unlisted_caretaker` gap; `NULL` for `spell_start` | `273` / `47` / `86` tenures |
| `tenure_end_date` | gap: `appointment_date` of its own `DS-08` row; any other tenure: `vacancy_date` of the `DS-08` row that opens the next tenure of the club in the same spell; `NULL` when there is none (open at end of scope, or the club left the EPL first) | `316` set, `90` NULL; `0` with `tenure_end_date < last_match_date` |
| `first_match_date`, `last_match_date`, `matches_managed` | min, max, count of the team-matches assigned above (EPL league matches only) | `matches_managed` sums to `19,760` |
| `start_source` | `start_source` of the tenure's first team-match | as `tenure_start_date` |
| `is_caretaker` | `is_caretaker` of the tenure's first team-match (`fact_team_match.is_caretaker` is per team-match from `int_team_match_tenure`, not inherited from the tenure: `375` team-matches; inheriting would give `686`): incoming name marked interim/caretaker/acting on the page, or an `unlisted_caretaker` gap | `86` tenures (`39` named + `47` gaps) |
| `start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num` | `_revision_id`, `season_id`, `_source_row_num` of the `DS-08` row that opened the tenure; NULL for `spell_start` (trace-back `DL-04`, `DQ-018`) | `320` set, `86` NULL |

`fact_team_match.manager_id`, `fact_match.home_manager_id` / `away_manager_id` = `manager_id` of the assigned tenure (`DS-08` slug); `pipelines/analytics/bq3_cusum.py` keeps joining `silver.dim_manager` on it (`19,760` of `19,760` match a `dim_manager` row).

**Reference SQL** (DuckDB; `bronze.wiki_manager_changes` keyed by `_revision_id`, `_source_row_num`). On the real data: `406` tenures, `315` changes (`239` in season), `47` caretaker gaps over `97` team-matches, `28` unknown spells over `1,596` team-matches; `DQ-018` `0` over `239` in-season tenure starts.

```sql
CREATE OR REPLACE TEMP MACRO mslug(x) AS trim(lower(regexp_replace(strip_accents(regexp_replace(x, '\(.*?\)', '', 'g')), '[^a-zA-Z0-9]+', '_', 'g')), '_');
CREATE OR REPLACE TEMP TABLE int_team_match_base AS                   -- staging unpivoted; no dependency on fact_match / fact_team_match
SELECT match_id, season_id, match_date, kickoff_ts, home_team_id AS team_id FROM staging.stg_zenodo_epl_matches
UNION ALL
SELECT match_id, season_id, match_date, kickoff_ts, away_team_id FROM staging.stg_zenodo_epl_matches;
CREATE OR REPLACE TEMP TABLE ts AS                                    -- contiguous EPL spells of a club
SELECT team_id, season_id,
       dense_rank() OVER (ORDER BY season_id) - row_number() OVER (PARTITION BY team_id ORDER BY season_id) AS spell_key
FROM (SELECT DISTINCT team_id, season_id FROM int_team_match_base);
CREATE OR REPLACE TEMP TABLE ev AS                                    -- DS-08 rows placed in a spell, keyed by (_revision_id, _source_row_num)
SELECT w._revision_id, w._source_row_num, w.season_id AS ds08_season_id, ts.team_id, ts.spell_key,
       w.vacancy_date::DATE AS vacancy_date, w.appointment_date::DATE AS appointment_date,
       mslug(w.outgoing) AS out_id, mslug(w.incoming) AS in_id, w.incoming_interim AS is_caretaker
FROM bronze.wiki_manager_changes w
JOIN ts ON ts.team_id = trim(lower(regexp_replace(w.team, '[^a-zA-Z0-9]+', '_', 'g')), '_') AND ts.season_id = w.season_id;
CREATE OR REPLACE TEMP TABLE seg AS                                   -- each team-match -> manager segment
WITH m AS (SELECT b.*, ts.spell_key FROM int_team_match_base b JOIN ts USING (team_id, season_id)),
last_ev AS (SELECT m.match_id, m.team_id,
                   arg_max((e._revision_id, e._source_row_num), (e.vacancy_date, e.appointment_date, e.ds08_season_id, e._source_row_num)) AS k
            FROM m JOIN ev e ON e.team_id = m.team_id AND e.spell_key = m.spell_key AND e.vacancy_date < m.match_date
            GROUP BY ALL),
spell_first AS (SELECT team_id, spell_key, arg_min(out_id, (vacancy_date, appointment_date, ds08_season_id, _source_row_num)) AS out_id
                FROM ev GROUP BY ALL)
SELECT m.match_id, m.team_id, m.season_id, m.spell_key, m.match_date, m.kickoff_ts, e._revision_id, e._source_row_num, e.ds08_season_id,
  CASE WHEN e._revision_id IS NULL THEN coalesce(sf.out_id, 'unknown')
       WHEN m.match_date >= e.appointment_date THEN e.in_id ELSE 'unlisted_caretaker' END AS manager_id,
  CASE WHEN e._revision_id IS NULL THEN 'spell_start'
       WHEN m.match_date >= e.appointment_date THEN 'ds08_appointment' ELSE 'unlisted_caretaker' END AS start_source,
  CASE WHEN e._revision_id IS NULL THEN FALSE
       WHEN m.match_date >= e.appointment_date THEN e.is_caretaker ELSE TRUE END AS is_caretaker,
  CASE WHEN e._revision_id IS NULL THEN NULL WHEN m.match_date >= e.appointment_date THEN e.appointment_date
       ELSE e.vacancy_date END AS segment_start_date,
  CASE WHEN e._revision_id IS NOT NULL AND m.match_date < e.appointment_date THEN e.appointment_date END AS gap_end_date,
  coalesce(e._revision_id || '#' || e._source_row_num || CASE WHEN m.match_date >= e.appointment_date THEN '#in' ELSE '#gap' END,
           'start#' || m.spell_key) AS seg_key
FROM m LEFT JOIN last_ev le USING (match_id, team_id)
LEFT JOIN ev e ON (e._revision_id, e._source_row_num) = le.k
LEFT JOIN spell_first sf ON sf.team_id = m.team_id AND sf.spell_key = m.spell_key;
CREATE OR REPLACE TEMP TABLE int_team_match_tenure AS                 -- silver.int_team_match_tenure
WITH o AS (SELECT *, lag(seg_key) OVER w AS prev_seg, lag(manager_id) OVER w AS prev_mgr, lag(season_id) OVER w AS prev_season
           FROM seg WINDOW w AS (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id)),
b AS (SELECT *, (prev_seg IS NULL OR (seg_key <> prev_seg AND NOT (manager_id = prev_mgr
          AND manager_id NOT IN ('unknown', 'unlisted_caretaker')))) AS is_new FROM o),
g AS (SELECT *, sum(is_new::INT) OVER (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id) AS tenure_no FROM b)
SELECT *, team_id || '_' || manager_id || '_' || dense_rank() OVER (PARTITION BY team_id, manager_id ORDER BY tenure_no) AS tenure_id,
       -- return-spell rule: a change only when the previous team-match is in the same or the immediately previous season
       coalesce(is_new AND prev_season IN (season_id, (left(season_id, 4)::INT - 1) || '-' || right(left(season_id, 4), 2)), FALSE) AS is_manager_change
FROM g;
CREATE OR REPLACE TEMP TABLE dim_manager_tenure AS                    -- one row per tenure
WITH t AS (SELECT tenure_id, team_id, manager_id, tenure_no,
                  split_part(tenure_id, '_', -1)::INT AS tenure_seq,
                  arg_min(segment_start_date, (match_date, kickoff_ts, match_id)) AS tenure_start_date,
                  arg_min(start_source, (match_date, kickoff_ts, match_id)) AS start_source,
                  arg_min(is_caretaker, (match_date, kickoff_ts, match_id)) AS is_caretaker,
                  arg_min(_revision_id, (match_date, kickoff_ts, match_id)) AS start_ds08_revision_id,
                  arg_min(ds08_season_id, (match_date, kickoff_ts, match_id)) AS start_ds08_season_id,
                  arg_min(_source_row_num, (match_date, kickoff_ts, match_id)) AS start_ds08_row_num,
                  arg_min(gap_end_date, (match_date, kickoff_ts, match_id)) AS gap_end_date,
                  min(spell_key) AS first_spell, max(spell_key) AS last_spell,
                  min(match_date) AS first_match_date, max(match_date) AS last_match_date, count(*) AS matches_managed
           FROM int_team_match_tenure GROUP BY tenure_id, team_id, manager_id, tenure_no),
nt AS (SELECT *, lead(start_ds08_revision_id) OVER s AS next_rev, lead(start_ds08_row_num) OVER s AS next_row,
              lead(first_spell) OVER s AS next_spell
       FROM t WINDOW s AS (PARTITION BY team_id ORDER BY tenure_no))
SELECT nt.tenure_id, nt.team_id, nt.manager_id, nt.tenure_seq, nt.tenure_start_date,
       CASE WHEN nt.manager_id = 'unlisted_caretaker' THEN nt.gap_end_date
            WHEN nt.next_spell = nt.last_spell THEN nx.vacancy_date::DATE END AS tenure_end_date,
       nt.start_source, nt.is_caretaker, nt.first_match_date, nt.last_match_date, nt.matches_managed,
       nt.start_ds08_revision_id, nt.start_ds08_season_id, nt.start_ds08_row_num
FROM nt LEFT JOIN bronze.wiki_manager_changes nx ON nx._revision_id = nt.next_rev AND nx._source_row_num = nt.next_row;

-- expected counts
SELECT count(DISTINCT tenure_id), count(*) FILTER (WHERE is_manager_change),
       count(*) FILTER (WHERE is_manager_change AND season_id = prev_season), count(*) FILTER (WHERE is_caretaker)
FROM int_team_match_tenure;                                                          -- 406, 315, 239, 375
SELECT start_source, count(*), count(tenure_end_date), sum(matches_managed)
FROM dim_manager_tenure GROUP BY 1 ORDER BY 1;  -- ds08_appointment 273, 211, 13329 | spell_start 86, 58, 6334 | unlisted_caretaker 47, 47, 97
```

## 🔗 BQ → data traceability

| BQ | Question (one line) | Silver tables / columns | DQ gate | `serving.yaml` fields fed |
|---|---|---|---|---|
| BQ-1 | Which matches are anomalous on several dimensions at once? | `fact_match` goals, `home/away_shots`, `*_shots_on_target`, `*_fouls`, `*_yellow`, `*_red`, `is_derby`, `crowd_regime`, `season_id`; `fact_match_odds` (`DS-02` vig-normalized odds & `upset_surprisal`); `dim_season.era_label`; `dim_team`; `dim_referee`. No xG | `DQ-001`..`DQ-004`, `DQ-010`, `DQ-013`; no xG `DQ-016` (`DQI-008`); shots-on-target break `DQ-027` (`DQI-014`); `DS-02` coverage & parity `DQ-031` | `gold.bq1_match_outliers`: preserves all 4-axis `REQ-01`/`REQ-02` fields and adds `DS-02` market-upset 5th axis (`z_upset`, `is_multi_axis_5`, `multi_axis_score_5`, `outlier_rank_5`) + match context |
| BQ-2 | Do referees card at rates different from the league mean? | `fact_match.referee_id`, `*_yellow`, `*_red`, `*_fouls`, `season_id`/`is_var_era`; `dim_referee`, `bridge_referee_name` | `DQ-001`, `DQ-002` (`referee_id` not null), `DQ-007`, `DQ-028` (referee name variants: `0`) | `gold.bq2_referee_anom`: all fields supported |
| BQ-3 | When did a team's performance shift, and did it coincide with a manager change? | `fact_team_match` (`team_match_seq`, `team_match_no`, `goal_diff`, `shot_conversion`, `manager_id`, `tenure_id`, `is_caretaker`, `is_manager_change`); `dim_manager_tenure`, `dim_manager` (both from `DS-08`) | `DQ-007`, `DQ-008`, `DQ-011`, `DQ-018` (`DQI-007`), `DQ-030`; `DS-08` schema | `gold.bq3_team_cusum`: all fields supported; manager fields from `DS-08` (REQ-03..REQ-05), incl. `is_caretaker`, `tenure_start_source`, `start_ds08_revision_id`. Fallback without `DS-08`: Q-08 |
| BQ-4 | Is home advantage real, and did it vanish in the fanless season? | `fact_match.result`, `match_date`, `kickoff_ts`, `crowd_regime`, `is_closed_doors`, `is_derby`; `dim_season.era_label` | `DQ-001`, `DQ-004`, `DQ-012`, `DQ-030`; `DQ-026` (`DQI-013`) | `gold.bq4_home_advantage_sprt`: `crowd_regime`, `is_closed_doors` per REQ-07; `sprt_decision` see REQ-10 (advisory); `attendance` is not a BQ-4 input (`DQI-012`); others supported |
| all | Header badges | `gold.dataset_meta` | — | `xg_non_null_pct` (`28.93 %`) is true but BQ-1 uses no xG; caveats: REQ-13 |

## 📌 Required changes

The one numbered requirement list for BE and dashboard (data requirements first, then the advisory group). `issues.md`, `acceptance-checks.md`, and `telemetry-spec.md` cite these ids. Owners: `03` = `03-architecture` (BE), `04` = `04-dashboard`, `01` = `01-problem-framing`; `03 → 04` = BE builds it, dashboard shows it. The data role implemented the data requirements in v0.6.0 (`dbt/`, `pipelines/`, `contracts/serving.yaml`, `contracts/datasets.yaml`); status per row: `done`, `advisory`, `pending 01`. Done = the listed AC turns `pass` and the listed DQ rules give the expected value.

**Order of work:** REQ-03 → REQ-04 + REQ-14 → REQ-05 → REQ-08; REQ-07 → REQ-13; REQ-01/02 → REQ-13; REQ-11, REQ-16, REQ-17 last.

| ID | Owner | Status | Change | Closes | Expected after fix |
|---|---|---|---|---|---|
| REQ-01 | 03 | done | BQ-1 uses no xG (`0` of `26` seasons usable, `DQI-008`): in `gold.bq1_match_outliers` set `xg_total` NULL and `has_xg_data` FALSE on every row, and drop xG from every score; the axis list is REQ-02. Raw `xg_home`/`xg_away` stay in Silver, never imputed. | DQI-008, DQI-001 · DQ-016 · AC-12 | `DQ-016` `0` |
| REQ-02 | 03 | done | BQ-1 scores the Part 1 axes: goals, shots on target, cards, fouls (xG excluded, `DQI-008`; Q-04 default). `z_shots_xg` is computed from shots on target (name kept for `serving.yaml`) and a fouls axis `z_fouls` is added (new `serving.yaml` field). Every mean, standard deviation and quartile of the z-scores and IQR flags is computed within `season_id`, never pooled across seasons. | DQI-014 · DQ-027 · AC-13 | `4` axes, each partitioned by `season_id`; `DQ-027` stays `1` (warn, source) |
| REQ-03 | 03 | done | Ingest `DS-08` to `bronze.wiki_manager_changes`, validated by `contracts/schemas/wiki_manager_changes.schema.json`, with `_revision_id`, `_source_row_num`, `_page_title`, `_fetched_at` on every row (`DL-04`). Parse, map clubs and touch files as `contracts/sources.yaml` DS-08 `parse_rules`, `team_map` and `be_notes` state; User-Agent from env var `WIKI_USER_AGENT`. | DQI-007, DQI-003 (input) · AC-15 (input) · TB-3 | `278` rows, `26` seasons, `42` clubs, `0` NULL `team` / `vacancy_date` / `appointment_date`; `26` of `26` revision ids equal `DS-08.pinning` |
| REQ-04 | 03 | done | Add `silver.int_team_match_base` and `silver.int_team_match_tenure` and rebuild `silver.dim_manager` and `silver.dim_manager_tenure` from `DS-08` per [the spec and reference SQL](#-manager-tenure-from-ds-08-dqi-007), build order staging → `int_team_match_base` → `int_team_match_tenure` → `dim_manager_tenure` → `fact_match` → `fact_team_match`. From that assignment: `fact_match.home/away_tenure_id` and `home/away_manager_id`; `fact_team_match.tenure_id`, `manager_id` (= `DS-08` `manager_id`, replacing the Zenodo slug), `is_caretaker` (per team-match), `is_manager_change` (return-spell rule). | DQI-007, DQI-003 · DQ-018 · AC-15 | `406` tenures (`273` / `47` / `86` by `start_source`); `dim_manager` `211`; `int_team_match_tenure` `19,760` rows, all assigned; `is_caretaker` TRUE on `375`; `is_manager_change` `315` (`239` inside a season); `DQ-018` `0` over `239` in-season tenure starts |
| REQ-05 | 03 → 04 | done | `gold.bq3_team_cusum` keeps the builder logic on the REQ-04 Silver: `tenure_start_date` from `dim_manager_tenure` (NULL for `spell_start`, so `break_near_manager_change` never fires at a team's first tenure or a return spell). Add three output columns and list them as `fields` of `gold.bq3_team_cusum` in `serving.yaml`: `is_caretaker` (from `fact_team_match`), `tenure_start_source` (= `dim_manager_tenure.start_source`), `start_ds08_revision_id` (revision-link column). Dashboard shows CC BY-SA attribution and the link `https://en.wikipedia.org/w/index.php?oldid={start_ds08_revision_id}` on the BQ-3 page. | DQI-007 · AC-16 | `99` of `1,500` breaks flagged: `0` at a team's first tenure, `0` at a `spell_start` tenure, `93` within `35` days of a `DS-08` date of the club, `6` at the first match after an earlier `DS-08` appointment; `is_caretaker` TRUE on `375` rows; `tenure_start_source` set on `19,760`; `start_ds08_revision_id` set on `13,426` |
| REQ-07 | 03 → 04 | done | Add `crowd_regime` (`closed_doors` / `limited` / `normal`) to `silver.fact_match` per the closed-doors rule in Hygiene Rules (dated windows, match date only); `is_closed_doors = (crowd_regime = 'closed_doors')`; BQ-4 reads only these. `limited` follows Q-03 (default: own group, excluded from the fanless test). | DQI-013, DQI-004 · DQ-026 · AC-21 | `closed_doors` `387`, `limited` `85`, `normal` `9,408`; `DQ-026` `0` |
| REQ-08 | 03 | done | Add `team_match_no = ROW_NUMBER() OVER (PARTITION BY season_id, team_id ORDER BY match_date, kickoff_ts, match_id)` to `silver.fact_team_match`. No model orders, partitions, or windows by `round_num`. | DQI-010 | `team_match_no` `1..38` for `520` of `520` club-seasons |
| REQ-11 | 03 | done | Run every kept catalog rule in the gate with its `DQ-xxx` id in the test's `meta.dq_id`. New tests: `DQ-009`, `DQ-016`, `DQ-018`, `DQ-026`, `DQ-027`, `DQ-028`, `DQ-030`. Complete: `DQ-008` (add `unique(match_id, team_id)`), `DQ-012` (add monotonic `match_seq`). Id fix: `DQ-013` (its test header says `DQ-003`); `DQ-001`, `DQ-002`, `DQ-007` (`schema.yml` tests without the id in `meta`; `DQ-002` also lacks `not_null(match_date)`). `DQ-011` is the Python test `tests/analytics/test_bq3_cusum.py::test_cusum_anti_leakage_future_mutation`, marked `dq_id("DQ-011")` and run by `make test-analytics`, not in the WAP gate. | AC-26 | every kept id (`DQ-001`..`DQ-013`, `DQ-016`, `DQ-018`, `DQ-026`, `DQ-027`, `DQ-028`, `DQ-030`) has a test; `error` rules pass with `0`; `warn` rules report their `expected_violations` |
| REQ-13 | 03 → 04 | done | `gold.dataset_meta`: one row per `gold.bq1`..`bq4` in every target; `active_caveats` names `DQI-007`, `DQI-008`, `DQI-013`. The header badge does not present `xg_non_null_pct` as xG used by BQ-1. | DQI-007, DQI-008 · AC-28 | `4` rows; caveats name the three ids |
| REQ-14 | 03 | done | Carry `_source_row_num` from staging into `silver.fact_match`, and `start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num` into `dim_manager_tenure` (reference SQL above). | DL-04 TB-1 · DQ-018 | TB-1 `9,880` / `9,880` / `0`; `start_ds08_*` set on `320` tenures, NULL on the `86` `spell_start`; `DQ-018` `0` |
| REQ-16 | 03 | done | `ops.dq_results`: after `dbt test`, one row per test with `check_id` = `DQ-xxx`, `status`, `severity`, plus new nullable columns `rows_checked` (= `count(*)` of the tested model) and `rows_failed`. | `telemetry-spec.md` G-4, G-5 · DL-07 | one row per kept DQ id per run; `DQ-006` `rows_failed = 1`, `DQ-013` `3` |
| REQ-17 | 03 | done | `ops.pipeline_runs`: one row per silver table after `dbt run`, one per `gold.<table>` at promote, one for the bq3 build, and a `failed` row with `error_message` for every stage that raises. | `telemetry-spec.md` G-2, G-3, G-6 | row-flow table of `telemetry-spec.md` (e.g. `silver.fact_team_match` `9,880` → `19,760`, `0` rejected) |

**Advisory (no BQ effect; BE may skip).** They do not block the data DoD.

| ID | Owner | Status | Change | Closes | Expected after fix |
|---|---|---|---|---|---|
| REQ-06 | 03 | advisory | Do not serve the raw `Season*` columns (`DQI-009`); if `fact_team_season_summary` is served, compute it from `fact_team_match`. | DQI-009 | — |
| REQ-09 | 03 | advisory | Store `kickoff_ts` in UTC (convert from `Europe/London`) and keep the local time in its own column (`CLAUDE.md` §4); from `2019-20` use it only as a tie-break after `match_date` (`DQI-011`). | AC-14 | AC-14 `0` rows where `kickoff_ts` ≠ the UTC conversion (today `4,559` BST rows) |
| REQ-10 | 01 → 03 | advisory · pending 01 | Make the BQ-4 SPRT absorbing: freeze `sprt_decision` at the first bound crossing and record `decision_match_seq`; 01 confirms the stopping rule. | AC-24 | `0` of `52` (season, mode) runs return to `continue` after a crossing (today `40`) |
| REQ-12 | 03 | advisory | Make `bq1_match_outliers.outlier_rank` deterministic: round `multi_axis_score` before ranking, tie-break by `match_id`. | AC-27 | `0` rank differences between two fresh builds (AC-27: `0` today; BQ-1 z-scores still differ in the last float digit, at most `4.4e-15`) |
| REQ-15 | 03 | done | Git-ignore `dbt/target/`, `dbt/logs/`, `dbt/dbt_packages/`, and local `*.duckdb`. | `acceptance-checks.md` re-run | `git status` clean after a local `dbt build` |
| REQ-18 | 03 | advisory | Create `ops.*` with the contracted partitions (`run_date`, `metric_date`); list the columns of the three `ops.*` views as `fields` in `serving.yaml`; wrap telemetry writes so a failed ops write never masks the stage result. | `telemetry-spec.md` | three partitioned tables; BI smoke test checks the `ops.*` fields |
| REQ-19 | 03 | advisory | Write `ops.system_metrics` (CPU, memory, disk per container), or drop the view and the container chart from `DL-07`. | `telemetry-spec.md` G-1 | at least one sample per container at job start and end, every `30 s` while a job runs |
