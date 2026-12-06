# 🧩 DL-03 · Data Model (Medallion + Star Schema)

> **Catalog:** Polaris `epl_lakehouse` (Iceberg V2 on `s3://epl-warehouse/`) · **Source:** `DS-01` Zenodo `22055597` (`9,880` matches · `85` cols · `26` seasons `2000-01`..`2025-26` · `46` teams · `85` referees · `157` managers).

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
  FACT_MATCH ||--|{ FACT_TEAM_MATCH : "match_id (H & A)"
  DIM_SEASON ||--o{ FACT_TEAM_SEASON_SUMMARY : season_id
  DIM_TEAM ||--o{ FACT_TEAM_SEASON_SUMMARY : team_id
```

## 📦 Tables by Layer

| Layer | Table | Grain / PK | Partition | Core Columns / Role |
|---|---|---|---|---|
| **Bronze** | `bronze.zenodo_epl_matches_raw` *(primary)* | Raw row (`9,880`) | `Season` | `DS-01`: all `85` raw CSV cols + provenance. Invalid rows → `quarantine/`. |
| **Bronze** | `bronze.{football_data_odds,vaastav_fpl_gw,fpl_bootstrap,fpl_fixtures,statsbomb_matches,espn_teams,espn_scoreboard}_raw` | Source row | Season / `ingest_date` | `DS-02`..`DS-06`: multi-source Lakehouse landing (odds, player GWs, FPL/ESPN APIs, StatsBomb JSON). `DS-07` stream is schema-only in Phase 1. |
| **Silver** | `silver.dim_season` | `season_id` (`26`) | — | `season_id` (`'2000-01'`), `has_xg_era` (`>= 2018-19`), `has_var_era` (`>= 2019-20`), `is_covid_season`, `era_label` |
| **Silver** | `silver.dim_team` | `team_id` (`46`) | — | Canonical slug, `team_name_canonical`, `city`, `region` (`stadium_name` stays on `fact_match`) |
| **Silver** | `silver.dim_referee` | `referee_id` (`<= 85`) | — | `referee_id`, `referee_name_canonical` |
| **Silver** | `silver.bridge_referee_name` | `raw_referee_name` | — | Maps raw spelling variants → `referee_id` |
| **Silver** | `silver.dim_manager` | `manager_id` (`<= 157`) | — | `manager_id`, `manager_name_canonical` |
| **Silver** | `silver.dim_manager_tenure` | `tenure_id` | — | Derived per-team spells (`tenure_start_date`, `tenure_end_date`, `tenure_seq`, `matches_managed`) for **BQ-3** |
| **Silver** | `silver.fact_match` | `match_id` (`9,880`) | `season_id` | `{season_id}_{home}_{away}`, `match_date`, `kickoff_ts`, `round_num`, FKs, `stadium_name`, `attendance`, `is_closed_doors` (`attendance == 0`), `is_derby`, `is_var_era`, goals/HT/shots/SOT/fouls/corners/cards, `xg_home`/`xg_away` (nullable), provenance |
| **Silver** | `silver.fact_team_match` | `(match_id, team_id)` (`19,760`) | `season_id` | Unpivoted H/A view (`is_home`, `is_manager_change`, `goals_for/against`, `goal_diff`, `points_earned`, `shot_conversion`, `xg_for/against`, cards) for **BQ-3** |
| **Silver** | `silver.fact_team_season_summary` | `(season_id, team_id)` (`520`) | — | Isolates raw end-of-season standings (`cols 32–51`) & trophy flags (`cols 60–61`, `66–85`) from `fact_match` to prevent leakage |
| **Gold** | `gold.bq1_match_outliers` | `match_id` | `season_id` | **BQ-1:** 3-axis Z-scores + IQR flags, `has_xg_data`, multivariate score over non-null axes, `is_multi_axis_outlier` |
| **Gold** | `gold.bq2_referee_anom` | `(referee_id, scope_key)` | — | **BQ-2:** per-match card/foul rates, `eligible_min_sample` (`>= 20`), league mean, ANOM `ldl`/`udl`, `anom_status` |
| **Gold** | `gold.bq3_team_cusum` | `(team_id, match_id)` | `season_id` | **BQ-3:** chronological `cusum_pos/neg` on goal diff & shot conversion, `rolling_5_*`, `is_manager_change`, break flags |
| **Gold** | `gold.bq4_home_advantage_sprt` | `(season_id, sprt_mode, match_seq)` | `season_id` | **BQ-4:** both `decisive_only` (`exclude_draws=true`) & `all_matches` modes: `llr_step`, `cum_llr`, `bound_a/b`, `sprt_decision`, `home_advantage_index` |
| **Gold** | `gold.dataset_meta` | `table_name` | — | Freshness, row counts, seasons covered, `xg_non_null_pct`, active `L-xx` caveats |
| **Ops** | `ops.{pipeline_runs,dq_results,system_metrics}` | `(run_id, step)` | `run_date` | Dagster runs, `dbt test` results, container stats (`DL-06`) |

## 🛠️ Hygiene Rules

- **Typing:** `'0001'` → `'2000-01'`; `Year/Month/Day/Time` → `match_date` & `kickoff_ts`; float counts → `INT`; `'Yes'`/`'No'` → `BOOL`; drop opaque `HomeForm`/`AwayForm`/`H2HForm` from Silver.
- **Nullable epochs:** Keep `xg_home` (`7,022` nulls) & `xg_away` (`7,023` nulls) as `NULL` — never impute.
- **Closed doors:** Flag `is_closed_doors = (attendance == 0)` (`6` in `2019-20`, `357` in `2020-21`) instead of relying solely on season.
- **Iceberg writes:** Avoid `CREATE OR REPLACE` on DuckDB-attached Polaris tables; use `DROP` + `CREATE` or staging swap.
