# 📝 Changelog

Append-only, newest first.

```markdown
## YYYY-MM-DD · <scope> vX.Y.Z · MAJOR|MINOR|PATCH|INIT
- Changes: ...
- Impact: ...
```

## 🩹 2026-12-06 · data layer v0.5.3 · PATCH
- Changes:
  - Scope cut to what BQ-1..BQ-4 need. Withdrawn ids, never reused: `DQ-014`, `DQ-015`, `DQ-017`, `DQ-019`..`DQ-025`, `DQ-029`, `DQ-031`, `DQ-032`; `AC-18`, `AC-19`, `AC-20`, `AC-22`. Each owning file lists them once.
  - Advisory REQs (no BQ effect, BE may skip): `REQ-06` (narrowed: do not serve raw `Season*` columns), `REQ-09`, `REQ-10`, `REQ-12`, `REQ-15`, `REQ-18`, `REQ-19`; `AC-14` follows `REQ-09`. `REQ-02` is BQ-1 only; `REQ-08` is narrowed to `team_match_no` on `fact_team_match`.
  - Order of work in `data-model.md`: `REQ-03` → `REQ-04` + `REQ-14` → `REQ-05` → `REQ-08`; `REQ-07` → `REQ-13`; `REQ-01`/`REQ-02` → `REQ-13`; `REQ-11`, `REQ-16`, `REQ-17` last.
  - Data-role defaults, now rules: BQ-1 uses no xG (`DQ-016` rewritten, `dim_season` xG gate columns dropped), standardises within season, and BE adds shots on target and fouls as axes until 01 answers `Q-04`; `shot_conversion` is goals / shots, so `DQI-014` affects BQ-1 only; BQ-3 manager changes come from `DS-08`, a club's first match after returning to the league is not a manager change, `fact_team_match.manager_id` is the `DS-08` `manager_id`; if `DS-08` is rejected (`Q-08`), BQ-3 drops the manager overlay and keeps team CUSUM; crowd windows stay as cited.
  - `DS-08` in `contracts/sources.yaml`: `parse_rules` (section, stripped elements, column keywords, rowspans, dropped rows, dates, interim flags, `_source_row_num`, null handling), `team_map` (Wikipedia club name → Zenodo team name, with the normalisation rule), and `be_notes` (files and image packages for `REQ-03`); BE fetches each season at its pinned revision (`oldid`), never the live page, and a newer revision is adopted only through 02; User-Agent from env var `WIKI_USER_AGENT`; `measured:` SQL and retry detail removed. Schema descriptions state the null handling.
  - `provenance.md`: `TB-2` runs as `DQ-018`; `TB-3` checks every season against its pinned revision and `REQ-03`'s expected value.
  - Open questions: `Q-01`, `Q-02`, `Q-05`, `Q-06` removed; `Q-03`, `Q-04`, `Q-07` carry a default and an owner (`Q-07`'s default chosen by data role, 04 confirms); `Q-08` added (accept `DS-08` as a second source); a note for 01 on referee spelling variants.
- Impact: BE (`03`) can build `REQ-03` from `contracts/sources.yaml` alone and follows the order of work; 01 answers `Q-03`, `Q-04`, `Q-08`; 04 answers `Q-07`; no code, `serving.yaml`, or `datasets.yaml` change in this release.

## 🩹 2026-12-06 · data layer v0.5.2 · PATCH
- Changes:
  - Crowd regime from the match date only (`DQI-013`): `capped` renamed `limited` and covers both partial-crowd windows in full, because the file records `0` for matches that had crowds (sources cited in `DQI-013`); totals `closed_doors` `387`, `limited` `85`, `normal` `9,408`.
  - Recounted against the new regime: `DQ-025` `86`, `DQ-026` current build `148` (`86` + `62`), `DQI-004` `177` / `148`, `AC-21`, `REQ-07`; `DQ-024` stays `514` and checks the date windows on staging; `Q-03` asks how `BQ-4` treats `limited`.
  - `DQI-007`: Zenodo names behave like a calendar-year snapshot back-dated to January (`37` of `59` pre-season appointments shown before the appointment), with a reproduce query.
  - `silver.int_team_match_base` added to Tables by Layer and to `REQ-04`; reference SQL uses a temp macro; no `;` in SQL comments; no `|` inside table cells.
- Impact: BE (`03`) re-reads `REQ-04` and `REQ-07`; no code, `serving.yaml`, or `datasets.yaml` change in this release.

## 🩹 2026-12-06 · data layer v0.5.1 · PATCH
- Changes:
  - Crowd regime from match dates (`DQI-013`): `447` closed doors, `25` capped, `9,408` normal; `DQ-026` current build `88`, `DQ-025` `88` (`86` + `2`); window dates pending a pinned source (`Q-02`).
  - `DQI-008`: xG from `2019-20` is not attributable to its match (origin unknown), with a query against alternative pairings; `xg_usable` gate drops the `>= 20` term.
  - Tenure spec builds `silver.int_team_match_base` from staging, so `dim_manager_tenure` no longer depends on `fact_team_match`; Zenodo manager columns renamed `zenodo_home_manager_raw` / `zenodo_away_manager_raw`; Zenodo cross-check `13,366` of `18,067`.
  - `DQI-007`: continuing clubs never change manager name at a season boundary (`0` of `425`); `DQI-009`: the `5` deduction rows come from `2` official deductions.
  - `REQ-10`, `REQ-12`, `REQ-15` moved to an advisory group, outside the data-layer definition of done; `DL-09` now `15` pass, `7` fail, `4` warn, `2` pending 01, `1` advisory.
  - `contracts/dq-rules.yaml` severity policy: `error` also covers source invariants all `26` seasons satisfy today whose breach would corrupt a BQ output (`DQ-003`..`DQ-005`, `DQ-030`, `DQ-031`).
  - No starter references left in `docs/02-data-layer/`; `DS-08` User-Agent contact is the project repository URL (`Q-06`).
- Impact: BE (`03`) re-reads `REQ-04`, `REQ-05`, `REQ-07`, `REQ-08`; no code, `serving.yaml`, or `datasets.yaml` change in this release.

## ✨ 2026-12-06 · data layer v0.5.0 · MINOR
- Changes:
  - Added source `DS-08` (Wikipedia "Managerial changes" pages, CC BY-SA 4.0, `26` pinned revision ids) with `contracts/schemas/wiki_manager_changes.schema.json`; manager tenures are specified from `DS-08` instead of Zenodo manager names.
  - Logged defects `DQI-007`..`DQI-014` with measured counts and reproduce queries in `docs/02-data-layer/issues.md`; corrected `DQI-001`..`DQI-004` where the data proved them wrong (`DQI-004`: `attendance == 0` is not a closed-doors rule, see `DQI-013`; status `open`).
  - Extended `contracts/dq-rules.yaml` to `DQ-001`..`DQ-032`; rules on models BE still has to change carry `current_build`, `guards`, and `requirement`. `DQ-015` now targets `silver.dim_season` xG gate columns; `DQ-018` matches the tenure spec; `DQ-026` current build corrected to `148`.
  - Added `docs/02-data-layer/data-dictionary.md` (`85` columns) and `docs/02-data-layer/acceptance-checks.md` (`DL-09`, `AC-01`..`AC-29` on BE build `d3fff27`); updated `data-model.md`, `provenance.md`, `telemetry-spec.md`, `AGENTS.md`, `README.md`.
  - One requirement list for BE and dashboard, `REQ-01`..`REQ-19`, in `data-model.md` → Required changes; `issues.md`, `acceptance-checks.md`, and `telemetry-spec.md` gaps cite `REQ` ids instead of separate `R-xx` lists.
  - Reconciled counts across files with stated definitions: `DQI-007` (exact placement `4` of `168`; ±14 days `21` of `195`; `137` of `520` club-seasons disagree), `DQI-009` (raw home side `22`, raw away side `3`, `25` club-seasons; BE published table `13` wrong on W/D/L/GF/GA, `20` on the full tuple incl. `5` official deductions), `DQI-008` (`2,857` xG matches = `197` + `2,660`).
  - Closed `Q-01` (referee audit: `85` names, `0` variants); added open questions `Q-02`..`Q-07`.
- Impact: BE (`03`) and dashboard (`04`) work from one numbered list `REQ-01`..`REQ-19` with expected values; no code, `serving.yaml`, or `datasets.yaml` change in this release.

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
