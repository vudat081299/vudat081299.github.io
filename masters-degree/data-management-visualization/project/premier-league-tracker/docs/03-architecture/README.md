# 🏗️ 03 · Architecture, Lakehouse Infra & Pipelines

Implements the Open Lakehouse Medallion platform and optional Phase 2 streaming seam specified in `docs/03-architecture/architecture.md`.

## 📦 Artifacts & Code Layout
```text
docs/03-architecture/
├── AGENTS.md             # Domain scope, I/O, rules, DoD
└── architecture.md       # AP-01 — Master HLD + LLD

contracts/
├── datasets.yaml         # AP-03 — Polaris Iceberg registry + quarantine/
└── serving.yaml          # AP-04 — Read-only gold.* & ops.* views

infra/                    # AP-02 — Docker Compose & service init (minio, polaris, dagster, superset)
pipelines/                # AP-05 — common/, ingestion/, dagster/, analytics/, maintenance/
dbt/                      # AP-05 — dbt-duckdb models (staging -> silver -> gold), macros, tests
samples/                  # Frozen fixtures (<= 1 MB) for offline tests
tests/                    # ingestion/, transform/, analytics/, bi/ suites
```

## 🚀 Running Locally
Local commands (`up`, `run-batch`, `backfill`, `down`) will be wired into root `Makefile` alongside `infra/docker-compose.yml`.
