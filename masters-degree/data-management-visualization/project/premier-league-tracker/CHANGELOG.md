# 📝 Changelog

Append-only, newest first.

```markdown
## YYYY-MM-DD · <scope> vX.Y.Z · MAJOR|MINOR|PATCH|INIT
- Changes: ...
- Impact: ...
```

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
