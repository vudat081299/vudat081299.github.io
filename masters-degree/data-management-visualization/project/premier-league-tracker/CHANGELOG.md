# 📝 Changelog

Append-only, newest first.

```markdown
## YYYY-MM-DD · <scope> vX.Y.Z · MAJOR|MINOR|PATCH|INIT
- Changes: ...
- Impact: ...
```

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
