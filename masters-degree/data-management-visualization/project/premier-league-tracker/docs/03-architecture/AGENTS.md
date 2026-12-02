---
domain: 03-architecture
version: 0.3.0
updated: 2026-12-02
---
# 🏗️ AGENTS.md · 03 Architecture, Lakehouse Infra & Pipelines

> Follows `CLAUDE.md`. Log dataset or serving contract changes in `CHANGELOG.md`.

## 🌟 Mission
Build and operate the Open Lakehouse platform: validated `DS-01` ingestion → Iceberg Bronze → `dbt-duckdb` Silver Star Schema & Gold BQ-1..BQ-4 marts → `dbt test` WAP gate → read-only Polaris serving for Superset, orchestrated by Dagster.

## 🔭 Scope
- **In:** HLD/LLD (`architecture.md`), local infra (`minio`, `postgres`, `polaris`, `dagster`, `superset`), Polaris RBAC & MinIO policies, pyiceberg ingestion, Dagster assets, `dbt-duckdb` Star Schema + BQ marts, Iceberg maintenance, telemetry emission, automated tests.
- **Out:** Problem framing (`01`), source/governance definitions (`02`), Superset chart UX (`04`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..03 Problem, NFRs, Metrics | `docs/01-problem-framing/`, `contracts/metrics.yaml` | BQ-1..BQ-4 scope, SLAs, metric definitions |
| 02-data-layer | DL-01..06 Sources, Schemas, Star Model, DQ, Telemetry | `contracts/`, `docs/02-data-layer/` | Ingestion validation, Silver/Gold models, `dbt test` gate, `ops.*` emission |
| 04-dashboard | DB-02 Query needs | `docs/04-dashboard/query-needs.md` | Designing `gold.bq1`..`bq4` views in `contracts/serving.yaml` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| AP-01 | Master Architecture (HLD + LLD) | `docs/03-architecture/architecture.md` | draft |
| AP-02 | Local stack & init scripts | `infra/` | planned |
| AP-03 | Polaris Iceberg dataset registry | `contracts/datasets.yaml` | draft |
| AP-04 | Read-only serving contract (`gold.bq1..bq4`, `ops.*`) | `contracts/serving.yaml` | draft |
| AP-05 | Pipelines, Dagster, `dbt-duckdb`, maintenance, tests | `pipelines/`, `dbt/`, `tests/` | planned |

## 📏 Rules
1. Store all lakehouse tables as Iceberg V2 in MinIO via Polaris (`epl_lakehouse`); run DuckDB (`2.0.1`) stateless (`:memory:`) with `DROP` + `CREATE` materializations.
2. Keep Bronze append-only and Silver/Gold idempotent; partition only match facts by `season_id` (keep dims unpartitioned).
3. Validate raw `DS-01` payloads against `contracts/schemas/zenodo_epl_matches.schema.json`; route invalid rows to `quarantine/`.
4. Enforce the `gold_staging` → `dbt test` → `gold` WAP gate and chronological anti-leakage tests (`tests/analytics/`) for `BQ-3` & `BQ-4`.
5. Enforce 3 Polaris principals (`svc_ingest`, `svc_transform`, `svc_bi`), append-only MinIO `bronze/*`, and secrets in `.env`.
6. Keep Dagster assets CLI-callable and propagate `run_id` across provenance, JSON logs, `quarantine/`, and `ops.*`.
7. Keep Phase 2 streaming (`bronze.match_events`, `gold.match_live`) additive under `--profile streaming`.

## ✅ Definition of Done
- [ ] Local stack boots MinIO, Postgres, Polaris (3 RBAC roles), Dagster, and Superset.
- [ ] End-to-end batch run loads `9,880` matches (`DS-01`) → Bronze → Silver Star Schema → `gold_staging` → `dbt test` → `gold.bq1..bq4` + `ops.*`.
- [ ] Ingestion, idempotency, anti-leakage, and `svc_bi` RBAC tests pass.
- [ ] All four BQ marts are queryable in Superset via `svc_bi`.

## ❓ Open Questions
- Q-01: Superset serving mode — direct read-only DuckDB `:memory:` attached to Polaris (`svc_bi`) vs. atomic read-only `serving.duckdb` cache fallback?
