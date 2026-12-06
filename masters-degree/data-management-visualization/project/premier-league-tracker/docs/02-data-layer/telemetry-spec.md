---
domain: 02-data-layer
artifact: DL-06
---
# 📡 DL-06 · Telemetry Spec
> 02 defines what to measure → 03 writes it to Iceberg `ops.*` (`contracts/serving.yaml`, `contracts/datasets.yaml`) → 02 visualises it in DL-07 (Apache Superset, `bi/superset/ops/`, principal `svc_bi`, read-only).

Status of each statement is marked: **implemented** (BE code writes it today, checked in `pipelines/`) or **required** (the spec needs it, the code does not write it yet; listed in [Gaps vs implementation](#-gaps-vs-implementation)).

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
| `job` | string | `ingest_zenodo`, `transform_promote`, `dagster_promote_gold`, `weekly_iceberg_maintenance` today |
| `source_id` | string | `DS-xx`; `MAINT` for maintenance |
| `layer` | string | `bronze` · `silver` · `gold_staging` · `gold` · `ops` |
| `dataset` | string | `<namespace>.<table>`; `gold.*` for a whole-layer promote |
| `started_at`, `ended_at` | string | UTC ISO-8601 |
| `duration_s` | double | seconds |
| `status` | string | `success`, `success_empty`, `partial_success`, `failed`, `skipped_already_loaded` today |
| `records_in`, `records_out`, `records_rejected` | bigint | stage row flow |
| `schema_drift_count` | bigint | count of fields beyond the raw schema (Bronze only) |
| `error_message` | string null | set when `status = 'failed'` |

Writers today: Bronze ingest (`pipelines/ingestion/base.py`, one row per dataset: `bronze.zenodo_epl_matches_raw`), Gold promote (`pipelines/transform/run_dbt.py`, one row `gold.*`: `records_in = records_out = sum` of promoted table counts, `records_rejected = 0`), weekly maintenance (`pipelines/maintenance/iceberg_maintenance.py`, `layer = 'ops'`, `records_in` = tables audited).

Required rows per successful `season_refresh_job` run on DS-01 (expected values):

| layer | dataset | records_in | records_out | records_rejected |
|---|---|---|---|---|
| bronze | `bronze.zenodo_epl_matches_raw` | 9,880 | 9,880 | 0 |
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
| `check_id` | string | `DQ-xxx` from `contracts/dq-rules.yaml` for catalog rules; pipeline-level ids `BRONZE_SCHEMA_VALIDATION`, `BRONZE_SCHEMA_DRIFT`, `WAP_GATE`, `RUN_FAILURE` |
| `severity` | string | `error` or `warn`, the rule's own severity |
| `status` | string | `pass` · `warn` · `fail` |
| `detail` | string null | free text, at most 500 chars |
| `rows_checked` | bigint null | **required**, not written today |
| `rows_failed` | bigint null | **required**, not written today (a `warn` row with `rows_failed > 0` is how warn counts reach the dashboard) |

Writers today:
| `check_id` | Writer | When |
|---|---|---|
| `BRONZE_SCHEMA_VALIDATION` | `ingestion/base.py` | every ingest; `detail = in=…, valid=…, rejected=…`; `status` `pass` / `warn` (some rejected) / `fail` (all rejected) |
| `BRONZE_SCHEMA_DRIFT` | `ingestion/base.py` | only when the file has fields beyond the schema; DS-01 has `44` such columns (`data-dictionary.md`), so expect `severity = warn` on every DS-01 ingest |
| `WAP_GATE` | `run_dbt.py` (`pass`, dataset `gold.*`, detail lists promoted counts), `dagster/definitions.py` and `run_dbt.py` (`fail`, dataset `gold_staging.*`) | each promote attempt |
| `RUN_FAILURE` | `pipeline_alert_sensor` | any failed Dagster run |

Required (`REQ-16`): one row per catalog rule `DQ-001`..`DQ-032` per `dbt test` run, with `status`, `severity`, `rows_failed`. Warn-severity rules implemented today are `DQ-006` (asymmetric xG nulls, expected `rows_failed = 1`) and `DQ-013` (shots on target above shots, expected `rows_failed = 3`, DQI-006); the other warn rules arrive with `REQ-11`. `dbt test` exits `0` on warn, so warn results are currently lost.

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
| System · software | `job_duration_s`, `job_status` | s · enum | `ops.pipeline_runs` `duration_s`, `status` | every job | implemented for Bronze, Gold promote, maintenance |
| System · software | `retry_count` | count | not stored | Dagster | dropped from Phase 1 (read it from Dagster UI) |
| Data flow | `records_in`, `records_out`, `records_rejected` per stage | count | `ops.pipeline_runs` | every job | Bronze implemented; silver and gold per table required |
| Data KPI | `dq_pass_rate` | % | derived: `count(status='pass') / count(*)` per run in `ops.dq_results` | DQ job | derivable once per-rule rows exist |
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
| H-4 | Which DQ rules failed or warned? | `SELECT check_id, severity, status, rows_failed FROM ops.dq_results WHERE run_id = <latest> AND status <> 'pass'` | only `warn` rows, each with `rows_failed` = its `expected_violations` in `contracts/dq-rules.yaml` (implemented today: `DQ-006` `1`, `DQ-013` `3`) |
| H-5 | Did the WAP gate promote? | `check_id = 'WAP_GATE'` for the run | `status = 'pass'` |
| H-6 | How fresh is Gold? | minutes since `max(ended_at)` where `layer = 'gold'` and `status = 'success'` | within the NFR-02 threshold once set |
| H-7 | Did anything crash? | `check_id = 'RUN_FAILURE'`, or `status = 'failed'` in `pipeline_runs` | no rows |
| H-8 | Is the stack under pressure? | `max(value)` per `container`, `metric` over the run window | no sustained `> 90 %` |

## 🕳️ Gaps vs implementation
Requirements for `03-architecture` (BE). Nothing here is a change to code made by 02. Each gap points to a `REQ-xx` in [`data-model.md` → Required changes](data-model.md#-required-changes), the one requirement list for BE and dashboard.

| # | Spec requires | Code today | Requirement for 03 | REQ |
|---|---|---|---|---|
| G-1 | `ops.system_metrics` rows (container CPU, memory, disk) | table is in `contracts/serving.yaml`, `datasets.yaml` and the RBAC grants, but no code writes it (`system_metrics` appears only in contracts) | add a sampler writing the columns above; or drop the view and the "container usage" chart from DL-07 (AGENTS.md rule 5) | REQ-19 |
| G-2 | Silver stage rows in `ops.pipeline_runs` (H-1, H-2) | `dbt run` is not instrumented; only Bronze, Gold promote and maintenance write | after `dbt run`, write one row per silver table with `COUNT(*)` as `records_out`; `records_in` of `silver.fact_match` = Bronze count | REQ-17 |
| G-3 | Per-table Gold rows, and a `gold_staging` row | promote writes one aggregated `gold.*` row (`rejected = 0`); the CUSUM build (`bq3_cusum.py`) writes none | write one row per `gold.<table>` with its own count; add the `bq3_team_cusum` build | REQ-17 |
| G-4 | Per-rule rows in `ops.dq_results` for `DQ-001`..`DQ-032` incl. warn | only `WAP_GATE` pass/fail, Bronze checks and `RUN_FAILURE`; `check_id` values are not DQ ids; `dbt test` warn is invisible (exit `0`) | after `dbt test`, read `target/run_results.json` and write one row per test with `check_id` = DQ id (from test meta or name), `status`, `severity`, `rows_failed` | REQ-16, REQ-11 |
| G-5 | `rows_checked`, `rows_failed` columns | not in `DQ_RESULTS_SCHEMA` | add both (nullable bigint); old rows stay valid | REQ-16 |
| G-6 | Failed runs of dbt and promote visible in `ops.pipeline_runs` | failed `dbt run`/`dbt test` write only a `WAP_GATE` fail row (test) or nothing (run); `status = 'failed'` exists only for Bronze | write a `failed` row with `error_message` for every stage that raises | REQ-17 |
| G-7 | Partitioning `run_date` / `metric_date` per contract | `append_arrow_to_iceberg` creates ops tables with `CREATE TABLE … AS SELECT`, unpartitioned | create the three tables with the contracted partition spec, or change the contract | REQ-18 |
| G-8 | `fields` of the three `ops.*` views | `serving.yaml` lists `source_dataset` only (no `fields`), unlike `gold.*` views | list the columns of this spec so the BI smoke test can check them | REQ-18 |
| G-9 | Telemetry write must not mask a stage result | `record_*` calls sit inside the stage's `try`; a failed ops write raises | wrap ops writes so a telemetry failure logs and continues | REQ-18 |
| G-10 | Envelope `ts, run_id, job, layer, dataset, metric, value, unit, labels{}` of the previous spec | not implemented; the code uses wide tables | superseded by the three table specs above; the envelope remains only as the long layout of `ops.system_metrics` | — (superseded) |

## 📈 What DL-07 needs from `ops.*`
Reference: `starter/infra/superset/register.py` data-health panels (read only). The starter's four panels and their project-team equivalent:

| Starter panel | Source | Needs here | Available today? |
|---|---|---|---|
| DQ rule violations per rule id (bar) | `gold.dq_results` (`rule_id`, `violations`) | `ops.dq_results` `check_id`, `rows_failed`, `status`, `severity` | no: G-4, G-5 (`REQ-16`) |
| xG coverage and usability per season | `gold.dq_xg_seasons` | not an `ops.*` need; xG usability comes from the `silver.dim_season` xG gate columns (DQI-008, `DQ-015`) | no (outside DL-06; `REQ-01`) |
| Ingest checks: rows in, to bronze, to quarantine, sha256 | `ops.ingest_checks` | `ops.pipeline_runs` Bronze row (`records_in/out/rejected`) | yes for counts; no file hash column |
| Pipeline runs, latest first | `ops.pipeline_runs` (`finished_at`, `asset`, `seconds`, `rows_out`) | `ops.pipeline_runs` (`ended_at`, `dataset`, `duration_s`, `records_out`) | partly: only 3 writers (G-2, G-3: `REQ-17`) |

DL-07 charts and the columns each reads (all four panels render from existing columns once G-2..G-5 land):
| Chart | Table | Columns |
|---|---|---|
| Row flow bronze → silver → gold (bar per layer, latest run) | `ops.pipeline_runs` | `layer`, `dataset`, `records_in`, `records_out`, `records_rejected`, `run_id` |
| Rejected rows per run (line) | `ops.pipeline_runs` | `run_date`, `records_rejected` |
| DQ result per rule (table: pass / warn / fail, rows failed) | `ops.dq_results` | `check_id`, `severity`, `status`, `rows_failed` |
| WAP gate history | `ops.dq_results` | `recorded_at`, `status` where `check_id = 'WAP_GATE'` |
| Freshness tile | `ops.pipeline_runs` | `max(ended_at)` where `layer = 'gold'`, `status = 'success'` |
| Run log (latest first) | `ops.pipeline_runs` | `ended_at`, `job`, `dataset`, `status`, `duration_s`, `error_message` |
| Container usage (line) | `ops.system_metrics` | `metric_ts`, `container`, `metric`, `value` (blocked by G-1, `REQ-19`) |

`bi/superset/ops/` is empty today (DL-07 status `planned`).
