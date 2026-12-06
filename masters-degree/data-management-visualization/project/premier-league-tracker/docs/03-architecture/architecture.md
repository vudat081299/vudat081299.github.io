# 🏗️ EPL Performance Analytics — Architecture (HLD & LLD)

> **Status:** draft (v0.3.0) · **Pattern:** Open Lakehouse Medallion + Silver Star Schema (Phase 1) → Lakehouse Lambda (Phase 2) · **Runtime:** Local Docker Compose

---

## 🌐 1. High-Level Design (HLD)

### 🗺️ 1.1 System Topology

Phase 1 runs a **3-tier Medallion** batch pipeline over **Apache Iceberg V2** (MinIO + Apache Polaris), orchestrated by **Dagster**, modeled as a **Star Schema in Silver** and **BQ-1..BQ-4 analytical marts in Gold** with **dbt + DuckDB**, and served to **Apache Superset**. Phase 2 adds an optional **Speed Layer** (`--profile streaming`) writing into the same Polaris catalog.

```mermaid
flowchart LR
  SRC["DS-01 · Zenodo 22055597<br/>EPL_Match_Data_2000_2026.csv<br/>(26 seasons · 9,880 rows · 85 cols)"]
  SRC8["DS-08 · Wikipedia managerial changes<br/>(26 pinned revisions)"]

  subgraph ORCH["Orchestration · Dagster (pipelines/dagster/)"]
    ING["Python Ingestion (pyiceberg)<br/>DL-02 JSON Schema + Provenance"]
    DBT["dbt-duckdb (:memory:)<br/>Silver Star Schema → Gold Staging"]
    MNT["Iceberg Maintenance<br/>Snapshots · Orphans · Compact"]
  end

  subgraph LAKE["Storage & Catalog · MinIO (S3) + Apache Iceberg V2 + Apache Polaris"]
    Q["s3://epl-warehouse/quarantine/<br/>(invalid raw rows)"]
    BR["bronze.zenodo_epl_matches_raw<br/>bronze.wiki_manager_changes<br/>(immutable, append-only)"]
    SI["silver.* (Star Schema)<br/>dims · fact_match · fact_team_match<br/>fact_team_season_summary"]
    GS["gold_staging.*<br/>(pre-gate build)"]
    GO["gold.* (BQ-1..BQ-4 + meta)<br/>outliers · anom · cusum · sprt"]
    OPS["ops.*<br/>(runs · dq_results · sys_metrics)"]
  end

  subgraph BI["Serving & BI · Apache Superset"]
    PROD["Product Dashboards (04)<br/>BQ-1 Outliers · BQ-2 ANOM<br/>BQ-3 CUSUM · BQ-4 SPRT"]
    HEALTH["Data Health (02 · DL-07)<br/>Freshness · DQ · Pipeline Runs"]
  end

  SRC --> ING
  SRC8 --> ING
  ING -. invalid .-> Q
  ING --> BR
  BR --> DBT --> SI --> DBT --> GS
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
  STREAM -. "gold.match_live" .-> GO
```

### 🧩 1.2 Component Responsibilities & Footprint

| Component | Role | Runtime | Est. RAM |
|---|---|---|---|
| **MinIO** | S3 object store for Iceberg files, `quarantine/`, JSON run logs | Container or local binary (`RELEASE.2025-09-07`) | ~250 MB |
| **PostgreSQL** | Shared metadata store (`polaris_db`, `dagster_db`, `superset_db`) | Container or local service | ~250 MB |
| **Apache Polaris** | Iceberg REST Catalog (`epl_lakehouse`: `bronze`, `silver`, `gold_staging`, `gold`, `ops`) + RBAC | Local binary `1.9.1` (Temurin JRE 21) or container | ~500 MB |
| **Dagster** | Software-Defined Assets (`dagster-dbt`), schedules, season backfills, failure alerts | `dagster-webserver` + `dagster-daemon` | ~500 MB |
| **DuckDB + dbt** | Stateless `:memory:` SQL compute (`DuckDB 2.0.1`), `dbt test` WAP gate, `dbt docs` lineage | Inside Dagster user-code / CLI | ~300–500 MB (burst) |
| **Apache Superset** | Product (`BQ-1`..`BQ-4`) and Data Health (`DL-07`) BI over read-only DuckDB | `superset` | ~1.0–1.5 GB |
| *(Phase 2 opt-in)* | Kafka KRaft + Spark Structured Streaming (`infra/docker-compose.streaming.yml`) | `--profile streaming` | +~1.5 GB |

### 🔒 1.3 Network & Exposure Boundaries

- **Internal network (`epl_internal`, `internal: true`):** `postgres`, `minio`, `polaris`, `dagster-daemon`, `dagster-code`.
- **Localhost bindings (`127.0.0.1` only):** `8088` (Superset), `3030` (Dagster UI), `9001` (MinIO Console).

---

## ⚙️ 2. Low-Level Design (LLD)

### 🧊 2.1 Storage & Polaris Catalog Layout

Full column-level schema lives in [docs/02-data-layer/data-model.md](../02-data-layer/data-model.md) and [contracts/datasets.yaml](../../contracts/datasets.yaml).

- **Bucket (`s3://epl-warehouse/`):**
  - `warehouse/<namespace>/<table>/` — Iceberg V2 Parquet + snapshot metadata (managed via Polaris)
  - `quarantine/DS-01/ingest_date=YYYY-MM-DD/run_id=<id>/rejected.jsonl` — invalid rows + `error_reason`
  - `logs/date=YYYY-MM-DD/run_id=<id>.jsonl` — structured JSON run logs
- **Polaris Catalog (`epl_lakehouse`):**

| Namespace | Tables | Partitioning |
|---|---|---|
| `bronze` | `zenodo_epl_matches_raw` (`9,880` rows × `85` cols + provenance); `wiki_manager_changes` (`DS-08`) | `Season` on `zenodo_epl_matches_raw` |
| `silver` | Star Schema: `dim_season`, `dim_team`, `dim_referee`, `bridge_referee_name`, `dim_manager`, `dim_manager_tenure`, `fact_match`, `fact_team_match`, `fact_team_season_summary`; intermediates `int_team_match_base`, `int_team_match_tenure` | `season_id` on `fact_match` & `fact_team_match`; dims & season summary unpartitioned |
| `gold_staging` | Pre-gate mirror of `gold.*` | Matches `gold.*` |
| `gold` | `bq1_match_outliers`, `bq2_referee_anom`, `bq3_team_cusum`, `bq4_home_advantage_sprt`, `dataset_meta` | `season_id` on match-grain marts; `bq2` & `dataset_meta` unpartitioned |
| `ops` | `pipeline_runs`, `dq_results`, `system_metrics` | `run_date` / `metric_date` |

### 🏷️ 2.2 Canonical Keys, Provenance & Schema Hygiene

- **Provenance (Bronze → Gold):** `_source_id` (`'DS-01'`, `'DS-08'`), `_ingested_at`, `_run_id` (Dagster `run_id`), `_schema_version`, `_source_row_num`.
- **Canonical Keys:**
  - `season_id`: `'2000-01'`..`'2025-26'` mapped from raw `'0001'`..`'2526'`.
  - `team_id` / `referee_id` / `manager_id`: deterministic canonical slugs; referee spelling variants normalized via `silver.bridge_referee_name`.
  - `tenure_id`: `{team_id}_{manager_id}_{tenure_seq}` from `DS-08` change rows (`silver.int_team_match_tenure`); `manager_id` is the `DS-08` slug, never Zenodo `HomeManager`/`AwayManager` (`DQI-007`).
  - `match_id`: `{season_id}_{home_team_id}_{away_team_id}` (verified unique across all `9,880` matches).
- **Nullable Epochs & Leakage Prevention:**
  - `xg_home` / `xg_away` stay strictly `NULL` before `2018-19` and wherever missing (never imputed).
  - End-of-season standings (`cols 32–51`) and trophy flags (`cols 66–85`) are stripped from `fact_match` into `silver.fact_team_season_summary`.
  - `crowd_regime` (`closed_doors` / `limited` / `normal`) comes from dated windows on the match date, never `attendance`; `is_closed_doors = (crowd_regime = 'closed_doors')` (`DQI-013`).

### 💎 2.3 Dagster Asset Graph & DuckDB Write Mechanics (`pipelines/dagster/`)

```text
[bronze_zenodo_epl_matches, bronze_wiki_manager_changes]      # Python assets (DS-01, DS-08 pinned pages -> bronze)
            │
            ▼
[dbt: stg_* -> silver_* (Star Schema) -> gold_staging_*]      # dagster-dbt (@dbt_assets on DuckDB 2.0.1)
            │
            ▼
[dbt_dq_gate / AssetChecks]                                   # `dbt test` (contracts/dq-rules.yaml)
  ├── severity:error fails -> HALT + @run_failure_sensor + log ops.dq_results
  └── pass
            │
            ▼
[promote_gold_tables]                                         # Promote gold_staging -> gold
            │
            ▼
[ops_telemetry_and_meta_asset]                                # Updates gold.dataset_meta + ops.pipeline_runs
```

- **DuckDB + Polaris Write Path:**
  - DuckDB attaches Polaris using warehouse name (`ATTACH 'epl_lakehouse' AS polaris (TYPE ICEBERG, URI '.../api/catalog', OAUTH2_SERVER_URI '.../api/catalog/v1/oauth/tokens', CLIENT_ID ..., CLIENT_SECRET ...)`).
  - DuckDB Iceberg attach rejects `CREATE OR REPLACE TABLE`; `dbt` models use a custom materialization emitting `DROP TABLE IF EXISTS` + `CREATE TABLE` (or create-then-swap into `gold_staging` → `gold`).
  - Polaris requires `-Dpolaris.features."ALLOW_DIRECT_STORAGE_ACCESS"=true` for pyiceberg direct S3 writes.
- **Schedules & Sensors:**
  - `season_refresh_job`: Manual or scheduled refresh of `DS-01` and `DS-08` → Silver → Gold Staging → DQ Gate → Promote.
  - `weekly_iceberg_maintenance_schedule`: `expire_snapshots` (keep 20 / 30d), `remove_orphan_files`, Parquet compaction (`iceberg_rewrite_data_files`), and `pg_dump` of `polaris_db`.
  - `pipeline_alert_sensor`: `@run_failure_sensor` posting to `ALERT_WEBHOOK_URL` and `ops.dq_results`.

### 🦆 2.4 Analytics & Serving

- **Four Statistical Marts (`dbt/models/gold/` + optional Python statistical helpers):**
  - **BQ-1 (`gold.bq1_match_outliers`):** Z-score + IQR flagging within `season_id` on goals, shots on target, cards and fouls, no xG (`DQI-008`); multivariate anomaly score + rank.
  - **BQ-2 (`gold.bq2_referee_anom`):** Analysis of Means (ANOM) comparing per-match yellow/red card rates against league grand mean with `alpha = 0.05` decision limits (`anom_ldl`, `anom_udl`) and `eligible_min_sample` (`>= 20` matches).
  - **BQ-3 (`gold.bq3_team_cusum`):** Strictly chronological CUSUM (`C_t^+`, `C_t^-`) over team goal difference and shot conversion from `silver.fact_team_match`, overlaid with `dim_manager_tenure.tenure_start_date` from `DS-08` (observational coincidence only).
  - **BQ-4 (`gold.bq4_home_advantage_sprt`):** Sequential Probability Ratio Test accumulating per-match log-likelihood ratios across seasons and eras (`pre_xg`, `var_pre_covid`, `covid_season`, `post_covid_var`) with parameterized `h0_p`, `h1_p`, and `exclude_draws`.
- **Serving (`bi/superset/`):**
  - **Primary:** Superset connects via `duckdb:///:memory:` (`duckdb-engine`); a connect hook in `infra/superset/superset_config.py` attaches Polaris read-only as `svc_bi` on every connection.
  - **Fallback:** `promote_gold_tables` can export an atomic read-only `serving.duckdb` cache (`temp` + `os.replace`) while Polaris Iceberg remains the source of truth.

### 🛡️ 2.5 IAM, Security, Logging & Governance

| Control Plane | Enforcement |
|---|---|
| **Polaris RBAC** | Bootstrapped via `infra/polaris/init_polaris.py`:<br>• `svc_ingest` (`role_ingest`): `TABLE_CREATE`, `TABLE_WRITE_DATA`, `TABLE_READ_DATA`, `TABLE_READ_PROPERTIES` on `bronze` & `ops`<br>• `svc_transform` (`role_transform`): read `bronze`; create/read/write/drop on `silver`, `gold_staging`, `gold`, `ops`<br>• `svc_bi` (`role_bi`): `TABLE_READ_DATA` + `TABLE_READ_PROPERTIES` on `gold` & `ops` only |
| **MinIO Policies** | Prefix-scoped policies (`infra/minio/init.sh`) with `s3:DeleteObject` denied on `bronze/*` for pipeline roles. |
| **Superset & Secrets** | `Admin` vs. read-only `Viewer` roles; SQL Lab limited to `gold.*`. Secrets stay in gitignored `.env` (`env_var()`); persist Polaris principal credentials at creation time (shown once). |
| **Logging & Audit** | JSON logs (`ts`, `level`, `run_id`, `job`, `source_id`, `dataset`, `records_in/out/rejected`, `duration_ms`) synced to `s3://epl-warehouse/logs/`. `run_id` correlates Dagster, Bronze, `quarantine/`, and `ops.*`; Iceberg `iceberg_snapshots` audits commits. |
| **Backup & Rollback** | Scheduled `pg_dump` backs up `polaris_db` and `superset_db`; bad Gold publishes revert via `iceberg_rollback_to_snapshot`. |

### ⚡ 2.6 Phase 2 Streaming Extension (Lakehouse Lambda Seam)

Enabling `infra/docker-compose.streaming.yml --profile streaming` adds single-node **Kafka KRaft** (`epl.match.events.v1`, `epl.dlq.v1`) and one **Spark Structured Streaming** job writing into Polaris `bronze.match_events` and `gold.match_live` alongside Phase 1 batch views.

### 🧪 2.7 Verification Suite (`tests/`)

| Suite | Location | Assertion |
|---|---|---|
| **Schema & Quarantine** | `tests/ingestion/` | Valid fixture commits to `bronze.zenodo_epl_matches_raw`; invalid payload routes to `quarantine/` with `records_rejected == 1`. |
| **Star Integrity & Idempotency** | `tests/transform/` | Re-running Silver + Gold yields identical row counts (`9,880` / `19,760` / `520`) and hashes; pre-2018 `xg_*` remains `NULL`. |
| **Anti-Leakage** | `tests/analytics/` | Mutating future match `t+1` leaves `gold.bq3_team_cusum` and `gold.bq4_home_advantage_sprt` at `<= t` identical. |
| **Catalog & BI Smoke** | `tests/bi/` | `svc_bi` queries all `gold.*`/`ops.*` views cleanly and is denied access to `bronze.*`/`silver.*`. |
