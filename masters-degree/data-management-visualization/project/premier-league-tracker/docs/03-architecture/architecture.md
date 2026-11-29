# 🏗️ EPL Player Performance Monitor — Architecture (HLD & LLD)

> **Status:** draft (v0.2.0) · **Pattern:** Open Lakehouse Medallion (Phase 1) → Lakehouse Lambda (Phase 2) · **Runtime:** Local Docker Compose

---

## 🌐 1. High-Level Design (HLD)

### 🗺️ 1.1 System Topology

Phase 1 runs a **3-tier Medallion** batch pipeline on **Apache Iceberg** (MinIO + Polaris), orchestrated by **Dagster**, transformed via **dbt + DuckDB**, and served to **Apache Superset**. Phase 2 adds an optional **Speed Layer** (`--profile streaming`) writing into the same Polaris catalog.

```mermaid
flowchart LR
  subgraph SRC["External Sources (contracts/sources.yaml)"]
    DS1["DS-01 · Vaastav FPL CSV<br/>(11 seasons)"]
    DS2["DS-02 · FPL Public JSON API<br/>(current season)"]
    DS3["DS-03 · ESPN / StatsBomb JSON<br/>(events & variety)"]
  end

  subgraph ORCH["Orchestration · Dagster (pipelines/dagster/)"]
    ING["Python Ingestion<br/>DL-02 JSON Schema + Throttle"]
    DBT["dbt-duckdb (:memory:)<br/>Silver · Gold Staging · DQ Gate"]
    ML["Python Analytics (optional)<br/>UC-02 Isolation Forest"]
    MNT["Iceberg Maintenance<br/>Snapshots · Orphans · Compact"]
  end

  subgraph LAKE["Storage & Catalog · MinIO (S3) + Apache Iceberg V2 + Apache Polaris"]
    Q["s3://epl-warehouse/quarantine/<br/>(invalid raw rows)"]
    BR["bronze.*<br/>(immutable, append-only)"]
    SI["silver.*<br/>(conformed, canonical IDs)"]
    GS["gold_staging.*<br/>(pre-gate build)"]
    GO["gold.*<br/>(UC-01 form · UC-02 anomaly · meta)"]
    OPS["ops.*<br/>(runs · dq_results · sys_metrics)"]
  end

  subgraph BI["Serving & BI · Apache Superset"]
    PROD["Product Dashboards (04)<br/>P1 Overview · P2 Player · P3 Anomalies"]
    HEALTH["Data Health (02 · DL-07)<br/>Freshness · DQ · Pipeline Runs"]
  end

  SRC --> ING
  ING -. invalid .-> Q
  ING --> BR
  BR --> DBT --> SI --> DBT --> GS
  GS --> ML --> GS
  GS -- "dbt test (WAP Gate)" --> GO
  ING -. telemetry .-> OPS
  DBT -. telemetry .-> OPS
  MNT -. housekeeping .-> LAKE
  GO -- "DuckDB :memory: (read-only svc_bi)" --> PROD
  OPS -- "DuckDB :memory: (read-only svc_bi)" --> HEALTH

  subgraph P2["Phase 2 Optional (--profile streaming · Lakehouse Lambda)"]
    POLL["Live Poller / Replayer"] --> KAFKA["Kafka KRaft<br/>epl.match.events.v1"]
    KAFKA --> STREAM["Spark Structured Streaming"]
  end
  STREAM -. Phase 2 .-> BR
  STREAM -. "gold.match_live (P4 Live)" .-> GO
```

### 🧩 1.2 Component Responsibilities & Footprint

| Component | Role | Container(s) | Est. RAM |
|---|---|---|---|
| **MinIO** | S3 object store for Iceberg files, `quarantine/`, JSON run logs | `minio` (+ `minio-init`) | ~250 MB |
| **PostgreSQL** | Shared metadata store (`polaris_db`, `dagster_db`, `superset_db`) | `postgres` | ~250 MB |
| **Apache Polaris** | Iceberg REST Catalog (`bronze`, `silver`, `gold_staging`, `gold`, `ops`) + RBAC | `polaris` (+ `polaris-init`) | ~500 MB |
| **Dagster** | Software-Defined Assets (`dagster-dbt`), schedules, backfills, failure alerts | `dagster-webserver` + `dagster-daemon` | ~500 MB |
| **DuckDB + dbt** | Stateless `:memory:` SQL compute, `dbt test` DQ gate, `dbt docs` lineage | Inside Dagster user-code / CLI | ~300–500 MB (burst) |
| **Apache Superset** | Product (`04`) and Data Health (`02 · DL-07`) BI over read-only DuckDB | `superset` | ~1.0–1.5 GB |
| *(Phase 2 opt-in)* | Kafka KRaft + Spark Structured Streaming (`infra/docker-compose.streaming.yml`) | `--profile streaming` | +~1.5 GB |

### 🔒 1.3 Network & Exposure Boundaries

- **Internal network (`epl_internal`, `internal: true`):** `postgres`, `minio`, `polaris`, `dagster-daemon`, `dagster-code` (unexposed to host).
- **Localhost bindings (`127.0.0.1` only):** `8088` (Superset), `3000` (Dagster UI), `9001` (MinIO Console, optional).

---

## ⚙️ 2. Low-Level Design (LLD)

### 🧊 2.1 Storage & Polaris Catalog Layout

- **Bucket (`s3://epl-warehouse/`):**
  - `warehouse/<namespace>/<table>/` — Iceberg V2 Parquet + snapshot metadata (managed via Polaris)
  - `quarantine/<source_id>/ingest_date=YYYY-MM-DD/run_id=<id>/rejected.jsonl` — invalid rows + `error_reason`
  - `logs/date=YYYY-MM-DD/run_id=<id>.jsonl` — structured JSON run logs
- **Polaris Catalog:** `epl_lakehouse`

| Namespace | Tables | Grain / Natural Key | Partitioning |
|---|---|---|---|
| `bronze` | `vaastav_gw_raw`, `fpl_bootstrap_raw`, `fpl_fixtures_raw`, `match_events_raw` | Raw record + provenance | `(season, days(_ingested_at))` |
| `silver` | `dim_player`, `dim_team`, `bridge_player_id`, `fact_match`, `fact_player_match_stats`, `fact_match_event` | `player_id` / `team_id` / `(player_id, match_id)` / `event_id` | `(season)` on facts |
| `gold_staging` | Pre-gate mirror of `gold.*` | Same as `gold.*` | Same as `gold.*` |
| `gold` | `player_form` (`UC-01`), `player_anomaly` (`UC-02`), `league_matchweek_summary` (`P1`), `dataset_meta` | `(player_id, match_id)` / `(season, gw)` | `(season)` |
| `ops` | `pipeline_runs`, `dq_results`, `system_metrics` | `(run_id, step)` / `(run_id, test_id)` / `(ts, container)` | `days(ts)` |

### 🏷️ 2.2 Canonical Keys, Provenance & Schema Hygiene

- **Provenance (Bronze → Gold):** `_source_id`, `_ingested_at`, `_run_id` (Dagster `run_id`), `_schema_version`, `_event_ts` (`kickoff_time` in batch; event time in Phase 2).
- **Entity Resolution (`silver.bridge_player_id`):**
  - `player_id`: `pl_<element_code>` from persistent FPL `code` (not seasonal `element`). Non-FPL sources map via normalized name + team + season + manual override CSV.
  - `team_id`: Canonical slug (`ARS`, `LIV`, ...) mapped from persistent FPL `team_code`.
  - `match_id`: `{season_id}_{gw:02d}_{home_team_id}_{away_team_id}`.
- **Schema Evolution:** Missing pre-`2022-23` `xG`/`xA` fields cast to `NULL` (not `0.0`) in `staging`/`silver`.

### 💎 2.3 Dagster Asset Graph & Execution (`pipelines/dagster/`)

Dagster models the pipeline as **Software-Defined Assets** wrapping CLI-callable modules in `pipelines/` and `dbt/`:

```text
[bronze_vaastav_gw] [bronze_fpl_api] [bronze_match_events]   # Python assets (season-partitioned)
          \                 |                 /
           ▼                ▼                ▼
    [dbt: stg_* -> silver_* -> gold_staging_*]               # dagster-dbt (@dbt_assets)
                            │
                            ├──► [ml_player_anomaly]         # Optional Python ML asset
                            ▼
                [dbt_dq_gate / AssetChecks]                  # `dbt test` (contracts/dq-rules.yaml)
                  ├── severity:error fails -> HALT + @run_failure_sensor + log ops.dq_results
                  └── pass
                            ▼
               [promote_gold_tables]                         # Iceberg promote gold_staging -> gold
                            │
                            ▼
            [ops_telemetry_and_meta_asset]                   # Updates gold.dataset_meta + ops.pipeline_runs
```

- **Schedules & Sensors:**
  - `daily_epl_batch_schedule` (`04:00 UTC`): `DS-02` + `DS-03` → Silver → Gold Staging → DQ Gate → Promote.
  - `weekly_iceberg_maintenance_schedule`: `expire_snapshots` (keep 20 / 30d), `remove_orphan_files`, Parquet compaction (64–128 MB), and `pg_dump` of `polaris_db`.
  - `season_backfill_job`: Partitioned by `season` (`2016-17`..`2026-27`) for idempotent historical runs.
  - `pipeline_alert_sensor`: `@run_failure_sensor` + DQ warning check posting to `ALERT_WEBHOOK_URL` and `ops.dq_results`.
- **Idempotency:** Append-only Bronze; Silver deduplicates on natural PK by latest `_ingested_at`; Gold overwrites dynamically per `season` partition.

### 🦆 2.4 Ingestion, Analytics & Serving

- **Ingestion (`pipelines/ingestion/`):** `pipelines/common/http_client.py` enforces rate limits (1–2s delay, exponential backoff, `User-Agent`). Payloads validate against `contracts/schemas/*.schema.json`; unknown fields emit `schema_drift` warnings; invalid rows write to `quarantine/`.
- **Analytics (`dbt/models/gold/` + `pipelines/analytics/`):**
  - **`UC-01` (`gold.player_form`):** Window `ROWS BETWEEN 5 PRECEDING AND CURRENT ROW` (`kickoff_ts <= anchor_ts`), canonical `PF-03` per-90 macros, OLS trend slope, and `eligible_min_sample` (`>= 450` season / `>= 180` rolling mins).
  - **`UC-02` (`gold.player_anomaly`):** Strictly prior window `ROWS BETWEEN 15 PRECEDING AND 1 PRECEDING` (`kickoff_ts < anchor_ts`; position-peer fallback under 5 games). Outputs median/MAD Z-score (and optional expanding-window Isolation Forest score), threshold, `is_anomaly`, and `top_features` labeled `Observation`.
- **Serving (`bi/superset/`):**
  - **Primary:** Superset connects via `duckdb:///:memory:` (`duckdb-engine`) attaching Polaris read-only as `svc_bi` so concurrent workers read immutable Iceberg snapshots safely.
  - **Fallback:** `promote_gold_tables` can export an atomic read-only `serving.duckdb` cache (`temp` + `os.replace`) while Iceberg/Polaris remains the source of truth.
  - Dashboard YAML/ZIP exports live in `bi/superset/product/` (`04`) and `bi/superset/ops/` (`02`).

### 🛡️ 2.5 IAM, Security, Logging & Governance

| Control Plane | Enforcement |
|---|---|
| **Polaris RBAC** | Bootstrapped via `infra/polaris/init_polaris.py`: `svc_ingest` (write `bronze`, `ops`), `svc_transform` (read `bronze`; read/write `silver`, `gold_staging`, `gold`, `ops`), `svc_bi` (read-only `gold`, `ops`). |
| **MinIO Policies** | Prefix-scoped policies (`infra/minio/init.sh`) with `s3:DeleteObject` denied on `bronze/*` for pipeline roles. |
| **Superset & Secrets** | `Admin` vs. read-only `Viewer` roles; SQL Lab limited to `gold.*`. Secrets stay in `.env` (`env_var()`); Docker tags and Python deps pinned. |
| **Logging & Audit** | JSON logs (`ts`, `level`, `run_id`, `job`, `source_id`, `dataset`, `records_in/out/rejected`, `duration_ms`) synced to `s3://epl-warehouse/logs/`. `run_id` links Dagster, Bronze, `quarantine/`, and `ops.*`; Iceberg `$snapshots`/`$history` audits commits. |
| **Governance & Ethics** | `dbt docs` lineage (`DL-04`); `schema.yml` carries `metric_id`, `caveats`, and `pii: false`. Private details, medical diagnoses, and social usernames are excluded pre-Bronze. |
| **Backup & Rollback** | Scheduled `pg_dump` backs up `polaris_db` and `superset_db`; bad Gold publishes revert via Iceberg `rollback_to_snapshot`. |

### ⚡ 2.6 Phase 2 Streaming Extension (Lakehouse Lambda Seam)

Enabling `infra/docker-compose.streaming.yml --profile streaming`:
1. Adds single-node **Kafka KRaft** (`epl.match.events.v1`, `epl.dlq.v1`), a matchday poller/replayer, and one **Spark Structured Streaming** job.
2. Sinks raw events into Polaris `bronze.match_events` and live counters into `gold.match_live` + lag/latency into `ops.system_metrics`.
3. Unlocks Superset **P4 Live** alongside Phase 1 batch views.

### 🧪 2.7 Verification Suite (`tests/`)

| Suite | Location | Assertion |
|---|---|---|
| **Schema & Quarantine** | `tests/ingestion/` | Valid fixture commits to Bronze; invalid payload writes to `quarantine/` with `records_rejected == 1`. |
| **Idempotency** | `tests/transform/` | Re-running `silver` + `gold` on the same season fixture yields identical row counts and content hashes. |
| **Anti-Leakage** | `tests/analytics/` | Mutating future matches (`t+1`, `t+2`) leaves `gold.player_form` and `gold.player_anomaly` at `<= t` identical. |
| **Catalog & BI Smoke** | `tests/bi/` | `svc_bi` queries all `gold.*`/`ops.*` views cleanly and is denied access to `bronze.*`/`silver.*`. |
