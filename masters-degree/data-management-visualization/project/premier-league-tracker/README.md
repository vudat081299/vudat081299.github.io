# ⚽ EPL Player Performance Monitor

Open Lakehouse platform for English Premier League player performance — rolling form trends (`UC-01`) and point-in-time anomaly detection (`UC-02`).

---

## 🏗️ Architecture Overview

```mermaid
flowchart LR
  SRC["Sources<br/>Vaastav CSV · FPL API · ESPN/StatsBomb"] --> ING["Ingestion (Dagster)<br/>JSON Schema + Throttle"]
  ING -. invalid .-> Q["MinIO · quarantine/"]
  ING --> BR["Iceberg · bronze.*"]
  BR --> DBT["dbt-duckdb (:memory:)<br/>silver.* → gold_staging.*"]
  DBT -- "dbt test (WAP gate)" --> GO["Iceberg · gold.* & ops.*<br/>(Apache Polaris RBAC)"]
  GO -- "DuckDB read-only (svc_bi)" --> BI["Apache Superset<br/>Product (04) · Data Health (02)"]
  P2["Phase 2 · Kafka + Spark Streaming"] -. "--profile streaming" .-> BR
  P2 -. "gold.match_live" .-> GO
```

Full HLD & LLD: **[docs/03-architecture/architecture.md](docs/03-architecture/architecture.md)**.

---

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| **Storage & Format** | MinIO (S3) + Apache Iceberg V2 |
| **Catalog & RBAC** | Apache Polaris + PostgreSQL |
| **Orchestration** | Dagster (`dagster-dbt`) |
| **Transform & DQ** | DuckDB (`:memory:`) + dbt + optional Python ML |
| **BI & Observability** | Apache Superset (Product + Data Health) |
| **Phase 2 Streaming** | Kafka KRaft + Spark Structured Streaming (`--profile streaming`) |

---

## 🗂️ Repository Structure

```text
├── docs/
│   ├── 01-problem-framing/   # Problem statement, requirements, limitations
│   ├── 02-data-layer/        # Data model, provenance, telemetry spec, DQ issue log
│   ├── 03-architecture/      # HLD + LLD (architecture.md)
│   └── 04-dashboard/         # Dashboard spec and query needs
├── contracts/                # Metrics, sources, datasets, serving, DQ rules, JSON Schemas
├── infra/                    # Local Docker Compose & init scripts (minio, polaris, dagster, superset)
├── pipelines/                # Ingestion, Dagster assets, optional ML, Iceberg maintenance
├── dbt/                      # dbt-duckdb models (staging → silver → gold), macros, tests
├── bi/superset/              # Exported Superset dashboards (product/ and ops/)
├── samples/                  # Frozen fixtures (<= 1 MB) for offline tests
└── tests/                    # Ingestion, transform, analytics, and BI test suites
```

---

## 📚 Key Docs & Contracts

- **Architecture:** [docs/03-architecture/architecture.md](docs/03-architecture/architecture.md)
- **Problem & Metrics:** [docs/01-problem-framing/problem-statement.md](docs/01-problem-framing/problem-statement.md), [docs/01-problem-framing/requirements.md](docs/01-problem-framing/requirements.md), [contracts/metrics.yaml](contracts/metrics.yaml)
- **Data & DQ:** [contracts/sources.yaml](contracts/sources.yaml), [docs/02-data-layer/data-model.md](docs/02-data-layer/data-model.md), [docs/02-data-layer/provenance.md](docs/02-data-layer/provenance.md), [contracts/dq-rules.yaml](contracts/dq-rules.yaml)
- **Serving & BI:** [contracts/datasets.yaml](contracts/datasets.yaml), [contracts/serving.yaml](contracts/serving.yaml), [docs/04-dashboard/spec.md](docs/04-dashboard/spec.md)
- **Rules & History:** [CLAUDE.md](CLAUDE.md) · [CHANGELOG.md](CHANGELOG.md)

---

## 🚀 Quickstart

```bash
cp .env.example .env
make help
```

Local stack targets (`up`, `run-batch`, `down`) will be added to [Makefile](Makefile) with `infra/docker-compose.yml`.
