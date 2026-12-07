# Data model

Medallion layers in one Iceberg catalog (`epl_lakehouse`, Polaris), six namespaces: `bronze`, `silver`,
`gold_staging`, `gold`, `quarantine`, `ops`. Lite mode (`make up-lite`, `run_local`) keeps the same tables as Parquet
in `data/<layer>/`. Sources: `orchestration/definitions.py`, `dbt/models/**`, `pipelines/transform/*.py`,
`pipelines/analytics/*.py`. Row counts are from run `4eb91a702b32` (`python -m pipelines.run_local`).

## Lineage

```mermaid
flowchart LR
  DS01["DS-01 Zenodo CSV<br/>SHA-256 pinned"] --> LAND["data/landing/DS-01<br/>byte copy + .sha256"]
  LAND --> BZ["bronze.zenodo_matches_raw"]
  LAND -. rows breaking the contract .-> QZ["quarantine.zenodo_matches_rejected"]
  DS02["DS-02 Wikipedia<br/>26 pages, revision ids"] --> BW["bronze.wiki_manager_changes<br/>bronze.wiki_manager_coverage"]
  REF["REF-01 crowd calendar<br/>calendar.py"] -.-> FM
  BZ --> STG["staging.stg_zenodo_matches<br/>(dbt build file only)"] --> FM["silver.fact_match"]
  FM --> FTM["silver.fact_team_match"]
  FM --> DIM["silver.dim_season, dim_referee"]
  FTM --> DT["silver.dim_team"]
  BW --> ME["silver.manager_events"]
  FTM --> ME
  FTM --> ZM["silver.zenodo_manager_changes"]
  FM --> GSQL["gold_staging.bq1..bq4 SQL inputs (dbt)"]
  FTM --> GSQL
  FM --> DQ["dq_gate -> gold_staging.dq_*"]
  ME --> DQ
  FM --> PY["gold_bq1..gold_bq4 (Python) -> gold_staging.bq*"]
  FTM --> PY
  ME --> PY
  GSQL --> AUD["gold_audit"]
  DQ --> AUD
  PY --> AUD
  AUD --> PROM["promote_gold"] --> GOLD["gold.* (21 tables)"]
  GOLD --> BI["Superset as svc_bi"]
```

- Each asset appends one row to `ops.pipeline_runs`; `bronze_zenodo_matches` also to `ops.ingest_checks`;
  `dq_gate` to `ops.dq_results`. `run_id` (Dagster run id) links `ops.*`, `bronze._run_id` and `quarantine._run_id`.
- A number on a panel traces back as: panel -> `gold.<table>` snapshot -> `gold_staging` -> silver model ->
  `bronze` load (`_run_id`, `_schema_version`) -> landed file SHA-256 -> DS-01 version; DS-02 by revision id.
- Gates: dbt `error` tests (DQ-001..010) stop `silver_matches`; `dq_gate` stops on any blocking rule;
  `gold_audit` stops on a missing staged table or a BQ with no rows. Any stop: `promote_gold` does not run.

## Star schema (silver)

```mermaid
erDiagram
  dim_season ||--o{ fact_match : season_id
  dim_referee ||--o{ fact_match : referee
  dim_team ||--o{ fact_match : "home_team_id, away_team_id"
  fact_match ||--|{ fact_team_match : "match_id (2 rows)"
  dim_team ||--o{ fact_team_match : team_id
  fact_team_match ||--o{ manager_events : "season_id, team"
```

- `fact_match` and `fact_team_match` have different grains: join them only with one side filtered (`is_home`),
  otherwise every total doubles.

## Conventions

- `season_id` text `'YYYY-YY'` (`'2000-01'`); `era` `pre_var` (2000-01..2018-19) or `var` (from 2019-20).
- `match_id` = `season_id` + `_` + round (2 digits) + `_` + home team id + `_` + away team id.
- `team_id` = lowercase slug of the Zenodo club name (`pipelines/common/teams.py:team_id`).
- `kickoff_ts` UTC, from the UK clock time; match order within a team-season = `kickoff_ts`, then `match_id`.
- xG missing stays NULL, never 0; in seasons that fail DQ-301 it is set to NULL in BQ inputs.
- Provenance on bronze and silver.fact_match: `_source_id`, `_ingested_at`, `_run_id`, `_schema_version`, `_row_in_file`.
- In the lake every table written from pandas carries `_row_order`; `LakeStore.read` sorts by it. Tables copied
  from the dbt build do not.

## Bronze (`svc_ingest`, append-only in the lake)

| Table | Grain | Key | Rows | Columns |
|---|---|---|---|---|
| `zenodo_matches_raw` | one CSV row per load | `_run_id`, `_row_in_file` | 9,880 per load | the 85 CSV columns as delivered (`docs/data-dictionary.md`) + 5 provenance columns |
| `wiki_manager_changes` | one row of a "Managerial changes" table, per load | `season_id`, `team_wiki`, `vacancy_date` (unique in this run, not enforced) | 278 | `season_id`, `team_wiki`, `outgoing`, `manner`, `vacancy_date`, `position`, `incoming`, `appointment_date`, `team` (Zenodo name), `incoming_interim`, `outgoing_interim`, `_ingested_at`, `_run_id` |
| `wiki_manager_coverage` | one season page, per load | `season_id`, `_run_id` | 26 | `season_id`, `page_cached`, `revision_id`, `rows`, `vacancy_date_missing`, `appointment_date_missing`, `team_unmapped`, `_ingested_at`, `_run_id` |

- `silver` reads the newest load only (`stg_zenodo_matches`: `_ingested_at = max`; wiki: `latest_batch=True`).
- The same file (SHA-256 unchanged) is not appended again.

## Silver (`svc_transform`)

| Table | Built by | Grain | Key | Rows |
|---|---|---|---|---|
| `fact_match` | dbt `fact_match.sql` (lite: `silver.py:build_fact_match`) | one match | `match_id`; also (`season_id`, `home_team`, `away_team`) | 9,880 |
| `fact_team_match` | dbt `fact_team_match.sql` (lite: `build_team_match`) | one team in one match | (`match_id`, `team`); also (`season_id`, `team`, `team_match_no`) | 19,760 |
| `dim_team` | dbt `dim_team.sql` (lake only) | one club | `team_id` | 46 clubs in the file |
| `dim_season` | dbt `dim_season.sql` (lake only) | one season | `season_id` | 26 |
| `dim_referee` | dbt `dim_referee.sql` (lake only) | one referee spelling | `referee` | 85 spellings in the file |
| `team_name_map` | dbt seed | one Wikipedia spelling | `wiki_name` | seed file |
| `manager_events` | Python `managers.py:build_manager_events` | one Wikipedia change row placed on the match timeline | as `wiki_manager_changes` (rows with a mapped team) | 278; 195 in-season |
| `zenodo_manager_changes` | Python `managers.py:zenodo_manager_changes` | one change of the Zenodo manager name within a team-season | (`season_id`, `team`, `first_match_no`) | 168 |

Columns:

- `fact_match`: `match_id`, `season_id`, `era`, `match_date`, `kickoff_ts`, `round`, `home_team`, `away_team`,
  `kickoff_local`, `kickoff_repaired`, `weekday_mismatch`, `result`, `ht_result`, `referee`, `home_manager_src`, `away_manager_src`,
  `home_team_id`, `away_team_id`, `home_goals`, `away_goals`, `ht_home_goals`, `ht_away_goals`, `home_shots`,
  `away_shots`, `home_sot`, `away_sot`, `home_fouls`, `away_fouls`, `home_corners`, `away_corners`, `home_yellow`,
  `away_yellow`, `home_red`, `away_red`, `xg_home`, `xg_away`, `attendance_reported`, `is_derby`, `var_flag`,
  `crowd_regime` (`normal` / `closed_doors` / `capped`, by date), `fanless_window`, provenance columns.
- `fact_team_match`: `match_id`, `season_id`, `era`, `match_date`, `kickoff_ts`, `round`, `referee`, `crowd_regime`,
  `fanless_window`, `is_derby`, `team`, `opponent`, `is_home`, `team_id`, `goals_for`, `goals_against`, `shots_for`,
  `shots_against`, `sot_for`, `sot_against`, `fouls_for`, `fouls_against`, `corners_for`, `corners_against`,
  `yellow_for`, `yellow_against`, `red_for`, `red_against`, `xg_for`, `xg_against`, `manager_src`, `gd`, `xgd`,
  `outcome` (W/D/L), `points`, `team_match_no`.
- `dim_team`: `team_id`, `team_name`, `wiki_names`, `first_season`, `last_season`, `seasons`.
- `dim_season`: `season_id`, `era`, `start_year`, `first_match_date`, `last_match_date`, `matches`,
  `matches_closed_doors`, `matches_capped`, `matches_with_xg`.
- `dim_referee`: `referee`, `matches`, `first_season`, `last_season`, `matches_pre_var`, `matches_var`.
- `team_name_map`: `wiki_name`, `zenodo_name`, `team_id`.
- `manager_events`: the bronze columns + `first_match`, `last_match`, `in_season`, `event_match_no` (first team match
  after the vacancy), `appoint_match_no`, `permanent_departure`.
- `zenodo_manager_changes`: `season_id`, `team`, `first_match_no`, `first_match_date`, `previous_manager_src`,
  `manager_src`, `at_new_year`.

## Gold staging (`svc_transform`, write side of WAP)

Every table below exists in `gold_staging` first; `promote_gold` copies the list `staged_tables()`
(`orchestration/definitions.py`) to `gold`, one Iceberg commit per table.

SQL half of each BQ (dbt, lake only; found by name `dbt/models/gold_staging/bq*.sql`):

| Table | Grain | Key | Rows | Columns |
|---|---|---|---|---|
| `bq1_match_totals` | one match | `match_id` | 9,880 | `match_id`, `season_id`, `match_date`, `home_team`, `away_team`, `home_goals`, `away_goals`, `goals`, `sot`, `fouls`, `cards`, `xg`, `xg_usable` |
| `bq2_referee_cards` | one match | `match_id` | 9,880 | `match_id`, `season_id`, `era`, `referee`, `yellow`, `red` |
| `bq3_team_signal` | one team match | (`season_id`, `team`, `team_match_no`) | 19,760 | `season_id`, `team`, `team_id`, `team_match_no`, `match_id`, `match_date`, `is_home`, `gd`, `xgd`, `xg_usable`, `points` |
| `bq4_season_results` | one season | `season_id` | 26 | `season_id`, `matches`, `home_wins`, `draws`, `away_wins`, `home_win_pct`, `draw_pct`, `away_win_pct`, `p_home_given_decisive`, `mean_home_goal_diff` |

- dbt also builds `gold_staging.dq_xg_seasons` (DQ-301 in SQL) for its own models; the published
  `dq_xg_seasons` is the Python one written by `dq_gate` (same numbers, `tests/infra/test_dbt_parity.py`).

## Gold (`gold.*`, read by `svc_bi`)

21 tables in the lake: 4 DQ + 13 from `BQS` (`pipelines/analytics/__init__.py`) + the 4 SQL inputs above.
Lite mode promotes 17 (no dbt tables). `gold.match_live` belongs to the stream (below), not to the batch.

| Table | Written by | Grain | Key | Rows |
|---|---|---|---|---|
| `dq_results` | `dq_gate` | one DQ rule | `rule_id` | 21 |
| `dq_rows` | `dq_gate` | one match breaking one row rule | (`match_id`, `rule_id`) | 663 |
| `dq_manager_crosscheck` | `silver_manager_events` | one season | `season_id` | 26 |
| `dq_xg_seasons` | `dq_gate` | one season | `season_id` | 26 |
| `bq1_outliers_a` | `gold_bq1` | one match (variant A, no xG) | `match_id` | 9,880 |
| `bq1_outliers_b` | `gold_bq1` | one match (variant B, with xG) | `match_id` | 0 (no season passes DQ-301) |
| `bq1_summary` | `gold_bq1` | one variant | `variant` | 2 |
| `bq2_referee_anom` | `gold_bq2` | one referee x era x card type | (`era`, `metric`, `referee`) | 130 |
| `bq2_summary` | `gold_bq2` | one era x card type | (`era`, `metric`) | 4 |
| `bq3_cusum_path` | `gold_bq3` | one monitored match of a team-season, per signal | (`season_id`, `team`, `signal`, `team_match_no`) | 18,810 |
| `bq3_alarms` | `gold_bq3` | one alarm | (`season_id`, `team`, `signal`, `alarm_match_no`) | 155 |
| `bq3_manager_vs_change` | `gold_bq3` | one in-season permanent departure (first per team-season), per signal | (`season_id`, `team`, `signal`) | 150 |
| `bq3_summary` | `gold_bq3` | one signal | `signal` | 1 (`gd`) |
| `bq4_home_table` | `gold_bq4` | one season | `season_id` | 26 |
| `bq4_sprt_runs` | `gold_bq4` | one SPRT run | `run` | 30 (26 seasons + 4 windows) |
| `bq4_oc_asn` | `gold_bq4` | one value of p | `p` | 13 |
| `bq4_summary` | `gold_bq4` | one row of run constants | none | 1 |
| `bq1_match_totals`, `bq2_referee_cards`, `bq3_team_signal`, `bq4_season_results` | dbt (above) | as above | as above | as above |

Columns:

- `dq_results`: `rule_id`, `severity`, `dimension`, `description`, `violations`, `by_season`.
- `dq_rows`: `match_id`, `match_date`, `home_team`, `away_team`, `home_goals`, `away_goals`, `home_shots`,
  `away_shots`, `home_sot`, `away_sot`, `attendance_reported`, `crowd_regime`, `rule_id`.
- `dq_manager_crosscheck`: `season_id`, `wiki_events_in_season`, `wiki_events_found_in_zenodo`, `zenodo_changes`,
  `zenodo_changes_confirmed`, `zenodo_changes_at_new_year`, `teams_changed_wiki`, `teams_changed_zenodo`,
  `teams_agree`, `teams`.
- `dq_xg_seasons`: `season_id`, `team_matches`, `with_xg`, `coverage`, `r_xg_goals`, `r_xg_sot`, `plausible`, `usable`.
- `bq1_outliers_a`, `bq1_outliers_b`: `match_id`, `season_id`, `match_date`, `home_team`, `away_team`, `home_goals`,
  `away_goals`, `goals`, `sot`, `fouls`, `cards`, `xg`, `z_goals`, `z_sot`, `z_fouls`, `z_cards`, `d2`, `p_value`,
  `flagged`, `axes_extreme`, `axes_high`, `extreme_dims`, `pattern`, `variant` (+ `z_xg` in variant B).
- `bq1_summary`: `variant`, `matches`, `seasons`, `flagged`, `multi_axis`, `two_axis`, `single_axis`, `joint_only`,
  `multi_axis_all_high`, `d2_threshold`, `share_d2_above_chi2_q99`.
- `bq2_referee_anom`: `referee`, `matches`, `observed`, `expected`, `ratio`, `rate_per_match`, `ldl_poisson`,
  `udl_poisson`, `ldl_normal`, `udl_normal`, `ldl_adjusted`, `udl_adjusted`, `lenient_detectable`, `verdict_poisson`,
  `verdict_normal`, `verdict_adjusted`, `era`, `metric`. Panels show referees by letter, never `referee`.
- `bq2_summary`: `era`, `metric`, `referees_total`, `referees_on_chart`, `matches_on_chart`, `matches_total`,
  `league_rate_per_match`, `phi`, `h_poisson_sim`, `h_adjusted_sim`, `h_sidak`, `alpha_each`, `lenient_detectable`,
  `normal_ldl_below_0`, `strict_poisson`, `lenient_poisson`, `strict_normal`, `lenient_normal`, `strict_adjusted`,
  `lenient_adjusted`.
- `bq3_cusum_path`: `step`, `c_plus`, `c_minus`, `alarm`, `change_step`, `team_match_no`, `match_date`, `x`, `z`,
  `season_id`, `team`, `signal`.
- `bq3_alarms`: `season_id`, `team`, `signal`, `alarm`, `alarm_match_no`, `alarm_date`, `change_match_no`,
  `change_date`, `manager_event_match_no`, `near_manager_change`.
- `bq3_manager_vs_change`: `season_id`, `team`, `vacancy_date`, `event_match_no`, `monitor_from`, `change_points`,
  `coincides`, `down_before`, `up_after`, `nearest_distance`, `signal`.
- `bq3_summary`: `signal`, `h`, `arl0_check`, `team_seasons`, `baseline_previous_season`, `baseline_first_n`,
  `alarms`, `alarms_down`, `alarms_up`, `team_seasons_with_alarm`, `share_with_alarm`, `share_with_alarm_shuffled`,
  `false_alarm_38`, `false_alarm_28`, `mgr_events`, `mgr_coincide`, `mgr_coincide_share`, `mgr_null_mean_share`,
  `mgr_null_p95_share`, `mgr_p_value`, `mgr_down_before`, `mgr_up_after`.
- `bq4_home_table`: same columns as `bq4_season_results`.
- `bq4_sprt_runs`: `run`, `kind` (`season` / `fanless`), `matches`, `decisive`, `home_wins`, `p_hat`, `decision`,
  `stop_decisive_no`, `stop_match_no`, `stop_date`, `llr_end`, `binom_p_full`, `oc_wald_at_p_hat`.
- `bq4_oc_asn`: `p`, `oc_wald`, `oc_sim`, `asn_wald`, `asn_sim`, `oc_sim_truncated`, `asn_sim_truncated`,
  `p_no_decision_truncated`.
- `bq4_summary`: `p1`, `p0`, `alpha`, `beta`, `lower_bound`, `upper_bound`, `step_home_win`, `step_away_win`,
  `truncation_decisive_matches`, `seasons_with_crowds`, `h0_seasons_with_crowds`, `expected_h0_seasons_with_crowds`,
  `p_asn_max`, `asn_wald_max`.

## Quarantine and ops (lake)

| Table | Written by | Grain | Columns |
|---|---|---|---|
| `quarantine.zenodo_matches_rejected` | `bronze_zenodo_matches` (`svc_ingest`), only when a row breaks `contracts/schemas/zenodo_matches.schema.json` | one rejected CSV row | `_source_id`, `_run_id`, `_row_in_file`, `error_reason`, `raw_json` |
| `ops.ingest_checks` | `bronze_zenodo_matches` | one load | `run_id`, `source_id`, `file`, `sha256`, `landing`, `rows_in`, `rows_bronze`, `rows_rejected`, `checked_at` |
| `ops.pipeline_runs` | every asset (`record`) | one asset per run | `run_id`, `asset`, `mode`, `finished_at`, `seconds`, `rows_out`, `tables` |
| `ops.dq_results` | `dq_gate` | one DQ rule per run | the `dq_results` columns + `run_id` |
| `ops.iceberg_maintenance` | `iceberg_maintenance` (lake only, after `serving`) | one maintained table per run | per `LakeStore.maintain` (`orchestration/lakehouse.py`): table, snapshots and files before / after, orphan files; + `run_id`, `finished_at` |

- All `ops` tables are append-only; `rows_in = rows_bronze + rows_rejected` in every `ingest_checks` row.
- On the real file no row is rejected, so `quarantine.zenodo_matches_rejected` is not created.
- `svc_bi` has grants on `gold` and `ops` only (`infra/polaris/bootstrap.py`, `ACCESS`); `make smoke` checks it is
  denied `bronze`.

## Phase 2: stream (profile `streaming`, optional)

Written only by the Spark job `pipelines/streaming/job.py` as `svc_stream`; the batch never reads them. Schemas:
`BRONZE_COLUMNS`, `GOLD_COLUMNS` in `pipelines/streaming/events.py`; tables created by `infra/polaris/bootstrap.py --stream`.

```mermaid
flowchart LR
  LAND["data/landing/DS-01<br/>(landed by make run)"] --> RP["replay.py<br/>one season, date by date"]
  RP --> T["kafka: epl.match.events.v1<br/>key match_id, 3 partitions"]
  T --> SP["Spark job<br/>contract check"]
  SP -. breaks the contract .-> DLQ["kafka: epl.dlq.v1"]
  SP --> BME["bronze.match_events<br/>append, exactly once per offset"]
  BME --> ML["gold.match_live<br/>MERGE on (season_id, team)"]
  ML --> BI["svc_bi (gold namespace grant)"]
```

| Topic | Key | Value | Partitions | Retention |
|---|---|---|---|---|
| `epl.match.events.v1` | `match_id` | JSON, `contracts/schemas/match_event.schema.json` (one finished match) | 3 | 7 days |
| `epl.dlq.v1` | key of the refused message | JSON: `error`, `value` (as sent), `topic`, `partition`, `offset`, `kafka_ts`, `stream_query_id`, `stream_batch_id`, `failed_at` | 1 | 30 days |

| Table | Grain | Key | Partition | Rows (one replay of 2020-21) |
|---|---|---|---|---|
| `bronze.match_events` | one Kafka message that keeps the contract | (`_kafka_topic`, `_kafka_partition`, `_kafka_offset`) | `season_id` (identity) | 380; each replay of the season adds 380 |
| `gold.match_live` | one team in one season, as of the newest event | (`season_id`, `team`) | none | 20 per replayed season, however many replays |

Columns:

- `bronze.match_events`: the message (`event_id`, `event_type`, `match_id`, `season_id`, `round`, `match_date`,
  `kickoff_ts`, `home_team`, `away_team`, `home_team_id`, `away_team_id`, `home_goals`, `away_goals`, `_source_id`,
  `_event_ts`, `_produced_at`, `_run_id`, `_schema_version`) + what Spark adds (`_kafka_topic`, `_kafka_partition`,
  `_kafka_offset`, `_kafka_ts`, `_stream_query_id`, `_stream_batch_id`, `_ingested_at`).
- `gold.match_live`: `season_id`, `position`, `team`, `team_id`, `played`, `won`, `drawn`, `lost`, `goals_for`,
  `goals_against`, `goal_diff`, `points`, `last_match_date`, `updated_at`, `_stream_query_id`, `_stream_batch_id`.
- `match_id` and `team_id` follow the conventions above, so a streamed match joins `silver.fact_match`.
- `gold.match_live` counts the newest event of each `match_id` once (`events.match_live_sql`); `position` orders by
  points, goal difference, goals for, then team name (no head-to-head).
- Each bronze commit carries snapshot properties `epl.stream.batch` (`<query id>:<batch id>`, the exactly-once marker),
  `epl.stream.records-in`, `-valid`, `-dlq`, `epl.stream.lag`, `epl.stream.offsets`. No `ops` table: `svc_stream` has
  rights on its two tables only.
