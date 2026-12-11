# ⚽ EPL Performance Analytics (2000–2026)

Open Lakehouse platform for retrospective anomaly detection and structural-change attribution across **26 seasons (`9,880` matches)** of English Premier League data (Zenodo `10.5281/zenodo.22055597`) — powering **Outlier Detection (`BQ-1`)**, **Referee ANOM (`BQ-2`)**, **Team/Manager CUSUM (`BQ-3`)**, and **Home Advantage SPRT (`BQ-4`)**.

---

## 🏗️ Architecture Overview

```mermaid
flowchart LR
  SRC["DS-01 · Zenodo 22055597<br/>9,880 matches · 85 cols"] --> ING["Ingestion (Dagster + pyiceberg)<br/>JSON Schema + Provenance"]
  SRC8["DS-08 · Wikipedia managerial changes<br/>26 pinned revisions"] --> ING
  ING -. invalid .-> Q["MinIO · quarantine/"]
  ING --> BR["Iceberg · bronze.zenodo_epl_matches_raw<br/>bronze.wiki_manager_changes"]
  BR --> DBT["dbt-duckdb (:memory:)<br/>Silver Star Schema → gold_staging.*"]
  DBT -- "dbt test (WAP gate)" --> GO["Iceberg · gold.bq1..bq4 & ops.*<br/>(Apache Polaris RBAC)"]
  GO -- "DuckDB read-only (svc_bi)" --> BI["Apache Superset<br/>BQ-1..BQ-4 · Data Health (DL-07)"]
  P2["Phase 2 · Kafka + Spark Streaming"] -. "--profile streaming" .-> BR
  P2 -. "gold.match_live" .-> GO
```

- **Architecture (HLD & LLD):** [docs/03-architecture/architecture.md](docs/03-architecture/architecture.md)
- **Data Model (Medallion + Star Schema):** [docs/02-data-layer/data-model.md](docs/02-data-layer/data-model.md)

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| **Storage & Format** | MinIO (S3) + Apache Iceberg V2 |
| **Catalog & RBAC** | Apache Polaris (`1.9.1`) + PostgreSQL |
| **Orchestration** | Dagster (`dagster-dbt`) |
| **Transform & DQ** | DuckDB (`2.0.1`, `:memory:`) + dbt + pyiceberg |
| **BI & Observability** | Apache Superset (BQ-1..BQ-4 + Data Health) |
| **Phase 2 Streaming** | Kafka KRaft + Spark Structured Streaming (`--profile streaming`) |

---

## 🗂️ Repository Structure

```text
├── docs/
│   ├── 01-problem-framing/   # Problem statement, requirements, limitations
│   ├── 02-data-layer/        # Star Schema data model, provenance, telemetry, DQ issues
│   ├── 03-architecture/      # HLD + LLD (architecture.md)
│   └── 04-dashboard/         # Dashboard spec and query needs
├── contracts/                # Sources, schemas, datasets, serving, DQ rules, metrics
├── infra/                    # Local stack & init scripts (minio, polaris, dagster, superset)
├── pipelines/                # Ingestion, Dagster assets, analytics, Iceberg maintenance
├── dbt/                      # dbt-duckdb models (staging → silver → gold), macros, tests
├── bi/superset/              # Exported Superset dashboards (product/ and ops/)
├── samples/                  # Frozen fixtures (<= 1 MB) for offline tests
└── tests/                    # Ingestion, transform, analytics, and BI test suites
```

---

## 📚 Key Docs & Contracts

- **Architecture & Data Model:** [docs/03-architecture/architecture.md](docs/03-architecture/architecture.md), [docs/02-data-layer/data-model.md](docs/02-data-layer/data-model.md)
- **Problem & Metrics:** [docs/01-problem-framing/problem-statement.md](docs/01-problem-framing/problem-statement.md), [docs/01-problem-framing/requirements.md](docs/01-problem-framing/requirements.md), [contracts/metrics.yaml](contracts/metrics.yaml)
- **Data Contracts:** [contracts/sources.yaml](contracts/sources.yaml), [contracts/schemas/zenodo_epl_matches.schema.json](contracts/schemas/zenodo_epl_matches.schema.json), [contracts/schemas/wiki_manager_changes.schema.json](contracts/schemas/wiki_manager_changes.schema.json), [contracts/dq-rules.yaml](contracts/dq-rules.yaml), [docs/02-data-layer/issues.md](docs/02-data-layer/issues.md)
- **Serving & BI:** [contracts/datasets.yaml](contracts/datasets.yaml), [contracts/serving.yaml](contracts/serving.yaml), [docs/04-dashboard/spec.md](docs/04-dashboard/spec.md)
- **Rules & History:** [CLAUDE.md](CLAUDE.md) · [CHANGELOG.md](CHANGELOG.md)

---

## 🚀 Quickstart

```bash
cp .env.example .env          # set passwords + WIKI_USER_AGENT for DS-08
make up                       # start MinIO, Postgres, Polaris, Dagster, Superset
make fetch-data               # download DS-01..DS-06, DS-08 into data/raw/
make ingest-bronze            # validate & load Bronze tables into Polaris
make transform                # dbt Silver/Gold + BQ-3 CUSUM + WAP gate promote
make test-all                 # run ingestion, transform, analytics, BI tests
make down                     # stop stack (volumes preserved)
```
