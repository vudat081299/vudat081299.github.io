---
domain: 02-data-layer
artifact: DL-06
---
# 📡 DL-06 · Telemetry Spec
> 02 defines what to measure → 03 writes it to Iceberg `ops.*` (`contracts/serving.yaml`, `contracts/datasets.yaml`) → 02 visualises it in DL-07 (Apache Superset, `bi/superset/ops/`, principal `svc_bi`, read-only).

Status of each statement is marked: **implemented** (code in `pipelines/` writes it) or **required** (the spec needs it, no code writes it yet; listed in [Gaps vs implementation](#-gaps-vs-implementation)).

## 🧭 Principles
- `ops.*` tables are the only source of the Data Health dashboard. No chart reads logs or Dagster.
- One `run_id` correlates every row: Dagster `run_id` for assets; `cli-<epoch>` for `python -m pipelines.transform.run_dbt`. The same id is `_run_id` in Bronze and the key of `quarantine/` and `logs/` objects.
- Writers: `svc_ingest` (Bronze stage) and `svc_transform` (everything else). Superset (`svc_bi`) only reads.
- Append-only: each stage execution adds rows; nothing is updated. Latest state is a query (`max(ended_at)` per dataset).
- Time: UTC ISO-8601 strings; `run_date` is `YYYY-MM-DD` UTC of the write.
- Healthy baseline on DS-01 (all from the real file, see [`data-dictionary.md`](data-dictionary.md)): `9,880` rows = `26` seasons × `380`, `9,880` distinct `(season, home, away)` keys, `520` club-seasons, `0` rows outside the raw schema.

## 🗃️ Tables

### `ops.pipeline_runs`
| | |
|---|---|
| Grain | one row per stage execution: `(run_id, job, layer, dataset)` |
| Writer | `record_pipeline_run` in `pipelines/common/telemetry.py`; callers below |
| Partitioning (contract) | `run_date` |
| Answers | Did each layer run, how long, and how many rows went in, out and were rejected? (row flow bronze → silver → gold, rejected rows, freshness) |

| Column | Type | Meaning |
|---|---|---|
| `run_id` | string | correlation id (see Principles) |
| `run_date` | string | `YYYY-MM-DD` of the write |
| `job` | string | `ingest_<source>` (e.g. `ingest_zenodo`, `ingest_wiki_managers`), `ingest_bronze` (failed source in `run_all.py`), `dbt_run`, `bq3_cusum`, `dbt_test`, `transform_promote` / `dagster_promote_gold`, `weekly_iceberg_maintenance` |
| `source_id` | string | `DS-xx` for Bronze rows; `DS-01,DS-08` for every transform row; `MAINT` for maintenance |
| `layer` | string | `bronze` · `silver` · `gold_staging` · `gold` · `ops` |
| `dataset` | string | `<namespace>.<table>`; `silver.*` / `gold_staging.*` for a stage failure not tied to one table; `bronze.<DS-xx>` for a source that raised in `run_all.py` |
| `started_at`, `ended_at` | string | UTC ISO-8601 |
| `duration_s` | double | seconds |
| `status` | string | `success`, `success_empty`, `partial_success`, `failed`, `skipped_already_loaded` today |
| `records_in`, `records_out`, `records_rejected` | bigint | stage row flow |
| `schema_drift_count` | bigint | count of fields beyond the raw schema (Bronze only) |
| `error_message` | string null | set when `status = 'failed'` |

Writers (all implemented):
- Bronze ingest, one row per table: `pipelines/ingestion/base.py` (`DS-01`..`DS-06`, `DS-08`); a source that raises: `failed` row from `run_all.py` (`ingest_bronze`)
- `dbt run`: one `dbt_run` row per table model (`silver.*`, `gold_staging.*`), or a `failed` row per model that errors: `record_dbt_run_telemetry` in `pipelines/transform/run_dbt.py`; `records_in` per `RECORDS_IN_FROM` there
- CUSUM build: one `bq3_cusum` row for `gold_staging.bq3_team_cusum` (`records_in` = `silver.fact_team_match`)
- `dbt test` that fails: one `dbt_test` `failed` row
- Gold promote: one row per `gold.<table>` (`records_in` = rows in `gold_staging.<table>`), `failed` row if a table raises
- Weekly maintenance (`layer = 'ops'`): `pipelines/maintenance/iceberg_maintenance.py`
- `failed` rows: `record_stage_failure` in `pipelines/common/telemetry.py`

Required rows per successful `season_refresh_job` run on DS-01 and DS-08 (expected values):

| layer | dataset | records_in | records_out | records_rejected |
|---|---|---|---|---|
| bronze | `bronze.zenodo_epl_matches_raw` | 9,880 | 9,880 | 0 |
| bronze | `bronze.wiki_manager_changes` | 278 | 278 | 0 |
| silver | `silver.fact_match` | 9,880 | 9,880 | 0 |
| silver | `silver.fact_team_match` | 9,880 | 19,760 | 0 |
| silver | `silver.fact_team_season_summary` | 19,760 | 520 | 0 |
| gold_staging / gold | each `bq1`..`bq4`, `dataset_meta` | rows of the source table | rows of the table | 0 |

Silver `records_in - records_out` is the only place that shows rows dropped by the `QUALIFY ROW_NUMBER()` de-duplication in `stg_zenodo_epl_matches` (must be `0` on DS-01, where all `9,880` keys are distinct).

### `ops.dq_results`
| | |
|---|---|
| Grain | one row per check result: `(run_id, dataset, check_id)` |
| Writer | `record_dq_event` in `pipelines/common/telemetry.py` |
| Partitioning (contract) | `run_date` |
| Answers | Which rule passed, warned or failed in the last run, how many rows broke it, and did the WAP gate promote? |

| Column | Type | Meaning |
|---|---|---|
| `run_id`, `run_date` | string | as above |
| `recorded_at` | string | UTC ISO-8601 |
| `dataset` | string | table the check ran on |
| `check_id` | string | `DQ-xxx` from `contracts/dq-rules.yaml` for catalog rules (the test's `meta.dq_id`); the dbt test name for a test without one; pipeline-level ids `BRONZE_SCHEMA_VALIDATION`, `BRONZE_SCHEMA_DRIFT`, `WAP_GATE`, `RUN_FAILURE` |
| `severity` | string | `error` or `warn`, the rule's own severity |
| `status` | string | `pass` · `warn` · `fail` |
| `detail` | string null | free text, at most 500 chars |
| `rows_checked` | bigint null | `count(*)` of the tested model (`dataset`) in the same run; NULL on pipeline-level rows |
| `rows_failed` | bigint null | failing rows summed over the tests of the id (a `warn` row with `rows_failed > 0` is how warn counts reach the dashboard); NULL on pipeline-level rows |

Writers (all implemented):
- `DQ-xxx`: `record_dbt_test_telemetry` in `run_dbt.py`, after every `dbt test`, from `target/run_results.json` and `manifest.json`; tests sharing an id give one row (worst status, summed `rows_failed`)
- `BRONZE_SCHEMA_VALIDATION`, `BRONZE_SCHEMA_DRIFT`: `pipelines/ingestion/base.py`, every ingest (drift is `warn` on every DS-01 ingest: `44` columns beyond the schema)
- `WAP_GATE`: `pipelines/transform/run_dbt.py`, each gate result (CLI and Dagster)
- `RUN_FAILURE`: `pipeline_alert_sensor`, any failed Dagster run

Every rule in `contracts/dq-rules.yaml` except `DQ-011` gets one row per test run (`REQ-16`). `DQ-011` is a pytest run by `make test-analytics`, outside the WAP gate, and writes no row. Warn rules: `DQ-006`, `DQ-013`, `DQ-027`, `DQ-028`; healthy `rows_failed` = their `expected_violations`.

### `ops.system_metrics`
| | |
|---|---|
| Grain | one row per `(metric_ts, container, metric)` |
| Writer | none yet |
| Partitioning (contract) | `metric_date` |
| Answers | Is the stack healthy while pipelines run: CPU, memory and disk per container |

| Column | Type | Meaning |
|---|---|---|
| `metric_date` | string | `YYYY-MM-DD` UTC |
| `metric_ts` | string | UTC ISO-8601 sample time |
| `run_id` | string null | active run, when a sample is taken inside one |
| `container` | string | Compose service (`minio`, `polaris`, `dagster`, `superset`, …) |
| `metric` | string | `cpu_pct`, `mem_pct`, `disk_pct` |
| `value` | double | measured value |
| `unit` | string | `%` |

Cadence: one sample per container every `30 s` while a job runs (minimum: one sample at job start and end).

## 📊 Metric catalog
| Group | Metric | Unit | Table · column | Emitted by | Status |
|---|---|---|---|---|---|
| System · hardware | `cpu_pct`, `mem_pct`, `disk_pct` per container | % | `ops.system_metrics` | infra sampler | required |
| System · software | `job_duration_s`, `job_status` | s · enum | `ops.pipeline_runs` `duration_s`, `status` | every job | implemented |
| System · software | `retry_count` | count | not stored | Dagster | dropped from Phase 1 (read it from Dagster UI) |
| Data flow | `records_in`, `records_out`, `records_rejected` per stage | count | `ops.pipeline_runs` | every job | implemented (Bronze, silver, gold_staging, gold per table) |
| Data KPI | `dq_pass_rate` | % | derived: `count(status='pass') / count(*)` per run in `ops.dq_results` | DQ job | derivable |
| Data KPI | `freshness_min` | min | derived: minutes since `max(ended_at)` of the last `success` row with `layer = 'gold'` (or `gold.dataset_meta.last_updated_ts`) | none needed | derivable today for `gold.*` |
| Stream I/O (Phase 2) | `consumer_lag`, `throughput_msg_s`, `e2e_latency_s` (M-900) | msg · msg/s · s | `ops.system_metrics` long rows (`metric`) | Phase 2 job | out of Phase 1 |
| Business KPI | `matches_covered_pct` | % | not an ops metric: `gold.dataset_meta` (`row_count`, `seasons_covered`, `xg_non_null_pct`) | dbt | implemented |
| Business KPI | `players_tracked` | count | removed: player level is out of scope (match-level project) | none | removed |

Thresholds come from the NFRs (`docs/01-problem-framing/requirements.md`); NFR-02 freshness and NFR-03 volume are still open there, so the dashboard shows the measured value without a red line until they are set.

## ❓ Data-health questions and the query that answers each
Run as `svc_bi` over `ops.*`; `<latest>` = rows of the newest `run_id` with `job = 'season_refresh_job'` assets.

| # | Question | Query sketch | Healthy value (DS-01) |
|---|---|---|---|
| H-1 | Did every layer load and how many rows? | `SELECT layer, dataset, records_in, records_out, records_rejected FROM ops.pipeline_runs WHERE run_id = <latest>` | table in `ops.pipeline_runs` above |
| H-2 | Where were rows lost between layers? | silver `records_out` minus Bronze `records_out`, per run | `0` |
| H-3 | How many rows were rejected at Bronze and why? | `records_rejected` of the Bronze row + `detail` of `BRONZE_SCHEMA_VALIDATION` | `0` |
| H-4 | Which DQ rules failed or warned? | `SELECT check_id, severity, status, rows_failed FROM ops.dq_results WHERE run_id = <latest> AND status <> 'pass'` | only `warn` rows, each with `rows_failed` = its `expected_violations` in `contracts/dq-rules.yaml` |
| H-5 | Did the WAP gate promote? | `check_id = 'WAP_GATE'` for the run | `status = 'pass'` |
| H-6 | How fresh is Gold? | minutes since `max(ended_at)` where `layer = 'gold'` and `status = 'success'` | within the NFR-02 threshold once set |
| H-7 | Did anything crash? | `check_id = 'RUN_FAILURE'`, or `status = 'failed'` in `pipeline_runs` | no rows |
| H-8 | Is the stack under pressure? | `max(value)` per `container`, `metric` over the run window | no sustained `> 90 %` |

## 🕳️ Gaps vs implementation
Each gap points to a `REQ-xx` in [`data-model.md` → Required changes](data-model.md#-required-changes), the one requirement list for BE and dashboard.

| # | Spec requires | Status | REQ |
|---|---|---|---|
| G-1 | `ops.system_metrics` rows (container CPU, memory, disk) | open: the table is in `contracts/serving.yaml`, `datasets.yaml` and the RBAC grants, but no code writes it; add a sampler writing the columns above, or drop the view and the "container usage" chart from DL-07 (AGENTS.md rule 5) | REQ-19 |
| G-2 | Silver stage rows in `ops.pipeline_runs` (H-1, H-2) | implemented: `dbt_run` row per table model | REQ-17 |
| G-3 | Per-table Gold rows, and a `gold_staging` row | implemented: `dbt_run` rows for `gold_staging.*`, `bq3_cusum` row, one promote row per `gold.<table>` | REQ-17 |
| G-4 | Per-rule rows in `ops.dq_results` for every rule in `contracts/dq-rules.yaml`, incl. warn | implemented: one row per DQ id after `dbt test`; `DQ-011` runs outside the gate | REQ-16, REQ-11 |
| G-5 | `rows_checked`, `rows_failed` columns | implemented in `DQ_RESULTS_SCHEMA` (nullable bigint); `ensure_dq_results_columns` adds both to an `ops.dq_results` created before v0.6.0 on its next write, and rows are inserted by column name | REQ-16 |
| G-6 | Failed runs of dbt and promote visible in `ops.pipeline_runs` | implemented: `failed` row with `error_message` for a raising Bronze source, dbt model, bq3 build, failing `dbt test` and promote | REQ-17 |

Withdrawn: G-7, G-8, G-9, G-10.

## 📈 What DL-07 needs from `ops.*`
Each DL-07 chart, the columns it reads, and the gap that blocks it:

| Chart | Table | Columns | Available today? |
|---|---|---|---|
| DQ result per rule (table: pass / warn / fail, rows failed) | `ops.dq_results` | `check_id`, `severity`, `status`, `rows_failed` | yes |
| WAP gate history | `ops.dq_results` | `recorded_at`, `status` where `check_id = 'WAP_GATE'` | yes |
| Row flow bronze → silver → gold (bar per layer, latest run) | `ops.pipeline_runs` | `layer`, `dataset`, `records_in`, `records_out`, `records_rejected`, `run_id` | yes |
| Rejected rows per run (line) | `ops.pipeline_runs` | `run_date`, `records_rejected` | yes (Bronze is the only stage that rejects rows); no file hash column |
| Freshness tile | `ops.pipeline_runs` | `max(ended_at)` where `layer = 'gold'`, `status = 'success'` | yes |
| Run log (latest first) | `ops.pipeline_runs` | `ended_at`, `job`, `dataset`, `status`, `duration_s`, `error_message` | yes |
| Container usage (line) | `ops.system_metrics` | `metric_ts`, `container`, `metric`, `value` | no: G-1 (`REQ-19`) |

`bi/superset/ops/data_health/` is the DL-07 Superset bundle with every chart above except container usage; `infra/superset/init_superset.sh` imports it at each start (`bi/superset/ops/README.md`).
