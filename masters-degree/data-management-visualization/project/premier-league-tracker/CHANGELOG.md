# 📝 Changelog

Append-only, newest first.

```markdown
## YYYY-MM-DD · <scope> vX.Y.Z · MAJOR|MINOR|PATCH|INIT
- Changes: ...
- Impact: ...
```

## ✨ 2026-12-07 · multi-source BQ-1 (DS-01 + DS-02) v0.7.0 · MINOR
- Changes:
  - Bronze/Dagster: wired `bronze_football_data_odds` (`DS-02` Football-Data.co.uk historical odds, 9,880 rows across all 26 seasons, 0 rejected) into `pipelines/dagster/definitions.py` (`season_refresh_job`), `pipelines/transform/run_dbt.py` (`TRANSFORM_SOURCE_IDS = "DS-01,DS-02,DS-08"`), and `pipelines/maintenance/iceberg_maintenance.py`.
  - Staging/Silver: added `dbt/models/staging/stg_football_data_odds.sql` (team normalization, best-available 3-way odds priority `Avg > BbAv > B365 > WH > IW > LB > GB > SB > PS`, vig-normalized implied probabilities, Shannon `upset_surprisal = -log2(p_actual)`) and `dbt/models/silver/fact_match_odds.sql` (`9,880` rows, 1:1 with `silver.fact_match`, `0` score/date mismatches).
  - DQ: added `DQ-031` (`dbt/tests/test_dq031_ds02_odds_coverage.sql` + `dbt/models/silver/schema.yml`) enforcing 100% DS-02 coverage and score/date parity with DS-01 (`PASS=80 WARN=3 ERROR=0`).
  - Gold: enriched `dbt/models/gold/bq1_match_outliers.sql` additively (preserving all 24 existing 4-axis columns and `139` on-pitch multi-axis count unchanged) with `scoreline`, `referee_name`, `is_derby`, `crowd_regime`, and the 5th `DS-02` market-upset axis (`implied_prob_*`, `upset_surprisal`, `z_upset`, `is_upset_outlier`, `axes_flagged_5`, `is_multi_axis_5`, `is_stat_and_upset_outlier`, `multi_axis_score_5`, deterministic `outlier_rank_5`, `outlier_reason_5`).
  - BI & Contracts: updated `contracts/{datasets,serving,dq-rules}.yaml`, `docs/02-data-layer/data-model.md`, `docs/04-dashboard/{spec,query-needs}.md`, `tests/transform/`, `tests/bi/test_bq1_dashboard.py`, and upgraded `bi/superset/product/bq1_match_outliers/` to 14 charts & 8 native filters featuring `On-Pitch Score (DS-01) vs. Market Upset (DS-02)` and the 5-axis Top-15 heatmap.
- Impact: Additive interface extension on `gold.bq1_match_outliers`; all existing `REQ-01`/`REQ-02`/`DQ-010`/`DQ-016`/`DQ-027` checks remain green while BQ-1 now combines `DS-01` and `DS-02` across all 26 seasons.

## ✨ 2026-12-06 · data engineering v0.6.0 · MINOR
- Changes:
  - `DS-08` ingestion: `pipelines/ingestion/ingest_wiki_managers.py` → `bronze.wiki_manager_changes`; `make fetch-data` fetches the pinned pages by `oldid`; new env var `WIKI_USER_AGENT` (`.env.example`); Dagster asset `bronze_wiki_manager_changes` in `season_refresh_job`; `beautifulsoup4`, `lxml`, `pandas` in `infra/dagster/Dockerfile` (`make up` rebuilds the image). `fetch_data.py` checks each page's `wgRevisionId`, re-downloads a stale cached page and fails with fewer than `26` pins; `make fetch-data` loads `.env`. A season whose pinned revision changes is appended again. Dagster `bronze_zenodo_epl_matches` now raises when ingestion fails.
  - Silver: new `stg_wiki_manager_changes`, `int_team_match_base`, `int_team_match_tenure`; `dim_manager` and `dim_manager_tenure` from `DS-08` (new `start_source`, `start_ds08_revision_id`, `start_ds08_season_id`, `start_ds08_row_num`); `fact_match` new `crowd_regime` (from match-date windows), `_source_row_num`, `is_closed_doors` from `crowd_regime`, manager and tenure ids from `DS-08`; `fact_team_match` new `team_match_no`, `is_caretaker`; `is_manager_change` is never NULL.
  - Gold: `bq1_match_outliers` drops xG (`xg_total` NULL, `has_xg_data` FALSE) and scores goals, shots on target (`z_shots_xg`), cards, fouls within season; new serving fields `z_fouls` (BQ-1), `is_caretaker`, `tenure_start_source`, `start_ds08_revision_id` (BQ-3), `crowd_regime` (BQ-4); `dataset_meta` row for every BQ table.
  - dbt: every catalog test carries its DQ id in `meta.dq_id`; new `dbt/tests/test_dq0xx_*.sql`; `DQ-011` is the pytest marked `dq_id("DQ-011")` (`make test-analytics`); test fixtures use synthetic manager names.
  - ops: `ops.dq_results` new columns `rows_checked`, `rows_failed` (added to an existing table on its next write), one row per DQ id per `dbt test`; `ops.pipeline_runs` new jobs `ingest_wiki_managers`, `ingest_bronze`, `dbt_run`, `bq3_cusum`, `dbt_test`, one promote row per `gold.<table>` instead of `gold.*`, `failed` rows for every stage; transform rows carry `source_id` `DS-01,DS-08`.
  - `DL-07`: Superset bundle `bi/superset/ops/data_health/`, imported by `infra/superset/init_superset.sh`; `infra/superset/superset_config.py` attaches Polaris as `svc_bi` on each DuckDB connection and then locks the DuckDB configuration; Superset mounts only `infra/.runtime/bi/polaris_creds.json` (svc_bi), written by `infra/polaris/init_polaris.py`; the Superset database is not exposed in SQL Lab.
  - Contracts and docs: `datasets.yaml`, `serving.yaml`, `dq-rules.yaml` (`implemented_by`), `docs/02-data-layer/` status, `docs/03-architecture/architecture.md`.
- Impact: Run `make up` to rebuild the image; `polaris-init` writes the svc_bi credentials file. BQ-1 scores change (no xG, within season); dashboard (`04`) can show the new fields. BE keeps the advisory REQs (`docs/02-data-layer/BE-handoff.md`).

## ✨ 2026-12-06 · data layer v0.5.0 · MINOR
- Changes:
  - Added source `DS-08` (Wikipedia "Managerial changes" pages, CC BY-SA 4.0) in `contracts/sources.yaml`: one pinned revision per season, fetched by `oldid` only; `parse_rules`, `team_map` (Wikipedia club name → Zenodo team name) and `be_notes` for `REQ-03`; schema `contracts/schemas/wiki_manager_changes.schema.json`.
  - Logged defects `DQI-007`..`DQI-014` in `docs/02-data-layer/issues.md`, one reproduce query each; corrected `DQI-001`..`DQI-004` where the data proved them wrong.
  - Extended `contracts/dq-rules.yaml` with `DQ-013`, `DQ-016`, `DQ-018`, `DQ-026`, `DQ-027`, `DQ-028`, `DQ-030`; every rule carries `expected_violations`, `guards`, `implemented_by`; ids not listed are withdrawn and never reused.
  - `docs/02-data-layer/data-model.md`: manager tenure from `DS-08` (`silver.int_team_match_base`, `silver.int_team_match_tenure`, `dim_manager`, `dim_manager_tenure`, reference SQL with expected counts), `crowd_regime` closed-doors rule, BQ → data traceability, and one requirement list `REQ-01`..`REQ-19` for BE with an order of work; `REQ-06`, `REQ-09`, `REQ-10`, `REQ-12`, `REQ-15`, `REQ-18`, `REQ-19` are advisory.
  - Data-role rules: BQ-1 uses no xG and scores goals, shots on target, cards and fouls standardised within season; BQ-3 manager changes come from `DS-08`, and a club's first match after returning to the league is not a manager change; raw `Season*` and `Attendance` columns are not served.
  - Added `docs/02-data-layer/data-dictionary.md` (all source columns, Part 1 name → CSV column) and `docs/02-data-layer/acceptance-checks.md` (`DL-09`, expected values after the fix); updated `provenance.md` (English, `DS-08` lineage, trace-back checks), `telemetry-spec.md`, `AGENTS.md`, `README.md`.
  - Open questions with a default and an owner: `Q-03`, `Q-04`, `Q-08` (01), `Q-07` (04).
- Impact: BE (`03`) implements `REQ-03` → `REQ-04` + `REQ-14` → `REQ-05` → `REQ-08`, then the rest, and checks each against `acceptance-checks.md`; if `Q-08` rejects `DS-08`, BQ-3 drops the manager overlay and keeps team CUSUM; no code, `serving.yaml`, or `datasets.yaml` change in this release.

## ✨ 2026-12-03 · silver, gold & dagster v0.4.0 · MINOR
- Changes:
  - Implemented `dbt-duckdb` project (`dbt/dbt_project.yml`, `dbt/profiles.yml`, `dbt/macros/{generate_schema_name,iceberg_table,slugify}.sql`) with two-step transaction `DROP` + `CREATE` for Polaris Iceberg idempotency and `local_test` offline profile.
  - Built Silver Star Schema (`stg_zenodo_epl_matches`, `dim_season`, `dim_team`, `bridge_referee_name`, `dim_referee`, `dim_manager`, `dim_manager_tenure`, `fact_match`, `fact_team_match`, `fact_team_season_summary`) and Gold marts (`bq1_match_outliers`, `bq2_referee_anom`, `bq4_home_advantage_sprt`, `dataset_meta`) plus singular/schema DQ tests (`46` tests).
  - Implemented `pipelines/analytics/bq3_cusum.py` (chronological resetting CUSUM with `gold.bq3_team_cusum` metadata registration) and `pipelines/transform/run_dbt.py` (Polaris `svc_transform` runner + WAP gate + `gold_staging` → `gold` promotion).
  - Wired Dagster assets, `season_refresh_job`, `weekly_iceberg_maintenance_schedule`, and `pipeline_alert_sensor` in `pipelines/dagster/definitions.py` and `pipelines/maintenance/iceberg_maintenance.py`.
  - Updated `infra/docker-compose.yml`, `Makefile`, `docs/02-data-layer/issues.md` (`DQI-006`), and added `tests/{analytics,transform,bi}/`.
- Impact: End-to-end Bronze → Silver → Gold → BI RBAC pipeline verified on 9,880 real Zenodo matches in Polaris Iceberg.

## ✨ 2026-12-02 · schema & docs v0.3.0 · MAJOR
- Changes:
  - Aligned data model, contracts, and architecture docs to the Part 1 match-level scope (`2000–2026`, `26` seasons, `9,880` matches, `85` columns from Zenodo `10.5281/zenodo.22055597`) and four analytical methods (`BQ-1` Outlier Detection, `BQ-2` ANOM, `BQ-3` CUSUM, `BQ-4` SPRT).
  - Designed Medallion + Silver Star Schema in `docs/02-data-layer/data-model.md` (`dim_season`, `dim_team`, `dim_referee`, `bridge_referee_name`, `dim_manager`, `dim_manager_tenure`, `fact_match`, `fact_team_match`, `fact_team_season_summary`) plus denormalized `gold.bq1`..`bq4` marts.
  - Added verified raw JSON Schema (`contracts/schemas/zenodo_epl_matches.schema.json`) and updated `contracts/{sources,datasets,serving,dq-rules}.yaml`, `docs/02-data-layer/issues.md`, `docs/03-architecture/architecture.md`, `CLAUDE.md`, `README.md`, and domain `AGENTS.md` files.
  - Documented DuckDB `2.0.1` + Polaris `1.9.1` write-path (`DROP` + `CREATE`) and namespace-scoped RBAC grants.
- Impact: Replaces legacy player-level scaffold tables with match-level Star Schema + BQ-1..BQ-4 serving marts.

## ✨ 2026-11-27 · repo & architecture v0.2.0 · MAJOR
- Changes:
  - Adopted an **Open Lakehouse 3-tier Medallion** Phase 1 stack (`MinIO`, `PostgreSQL`, `Apache Iceberg V2`, `Apache Polaris`, `DuckDB`, `dbt`, `Dagster`, `Apache Superset`) with an additive Phase 2 Lakehouse Lambda streaming seam (`--profile streaming`).
  - Reorganized the repository into a functional monorepo (`docs/`, `contracts/`, `infra/`, `pipelines/`, `dbt/`, `bi/superset/`, `samples/`, `tests/`).
  - Removed `scripts/check_contracts.py`, `.github/workflows/contracts-check.yml`, and the `make check` target; emptied `.env.example`; gitignored `HANDOFF.md`.
  - Drafted HLD + LLD in `docs/03-architecture/architecture.md` and refreshed root, `.github/`, and domain docs in English.
- Impact: All four domains align to `contracts/` and the Polaris/Iceberg layout.

## 🌱 2026-11-26 · initial scaffold v0.1.0 · INIT
- Changes: Initialized repository structure, `CLAUDE.md`, four module contracts (`01`–`04`), and baseline specs.
- Impact: Project bootstrap.
