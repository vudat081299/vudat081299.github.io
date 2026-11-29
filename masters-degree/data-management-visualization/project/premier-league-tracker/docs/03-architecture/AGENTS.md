---
domain: 03-architecture
version: 0.2.0
updated: 2026-11-27
---
# 🏗️ AGENTS.md · 03 Architecture, Lakehouse Infra & Pipelines

> Follows `CLAUDE.md`. Log dataset or serving contract changes in `CHANGELOG.md`.

## 🌟 Mission
Build and operate the Open Lakehouse platform: ingestion → Iceberg Bronze → `dbt-duckdb` Silver/Gold → `dbt test` WAP gate → read-only Polaris serving for Superset, orchestrated by Dagster.

## 🔭 Scope
- **In:** HLD/LLD (`architecture.md`), Docker Compose infra, Polaris RBAC & MinIO policies, ingestion, Dagster assets, `dbt-duckdb`, optional Python ML, Iceberg maintenance, telemetry emission, automated tests.
- **Out:** Source/governance definitions (`02`), metric formulas (`01`), Superset chart UX (`04`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..03 Problem, NFRs, Metrics | `docs/01-problem-framing/`, `contracts/metrics.yaml` | Scope, SLAs, `dbt` metric macros |
| 02-data-layer | DL-01..06 Sources, Schemas, Model, DQ, Telemetry | `contracts/`, `docs/02-data-layer/` | Validation, Silver/Gold models, DQ gate, `ops.*` emission |
| 04-dashboard | DB-02 Query needs | `docs/04-dashboard/query-needs.md` | Designing `gold.*` tables in `contracts/serving.yaml` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| AP-01 | Master Architecture (HLD + LLD) | `docs/03-architecture/architecture.md` | draft |
| AP-02 | Local Docker Compose & init scripts | `infra/` | planned |
| AP-03 | Polaris Iceberg dataset registry | `contracts/datasets.yaml` | draft |
| AP-04 | Read-only serving contract (`gold.*`, `ops.*`) | `contracts/serving.yaml` | draft |
| AP-05 | Pipelines, Dagster, `dbt-duckdb`, ML, maintenance, tests | `pipelines/`, `dbt/`, `tests/` | planned |

## 📏 Rules
1. Store all lakehouse tables as Iceberg V2 in MinIO via Polaris; run DuckDB stateless (`:memory:`).
2. Keep Bronze append-only and Silver/Gold idempotent via dynamic `season` partition overwrites.
3. Validate raw payloads against `contracts/schemas/`; route failures to `quarantine/` and warn on `schema_drift`.
4. Enforce the `gold_staging` → `dbt test` → `gold` WAP gate and point-in-time anti-leakage tests (`tests/analytics/`).
5. Enforce 3 Polaris principals (`svc_ingest`, `svc_transform`, `svc_bi`), append-only `bronze/*`, internal Docker networking, and pinned image/package versions.
6. Keep every Dagster asset CLI-callable and propagate Dagster `run_id` across provenance, logs, `quarantine/`, and `ops.*`.
7. Keep Phase 2 streaming (`bronze.match_events`, `gold.match_live`) additive under `--profile streaming`.

## ✅ Definition of Done
- [ ] `make up` boots MinIO, Postgres, Polaris (3 RBAC roles), Dagster, and Superset.
- [ ] Batch slice runs `DS-01`..`DS-03` → Bronze → Silver → `gold_staging` → `dbt test` → Gold + `ops.*`.
- [ ] Ingestion, idempotency, anti-leakage, and `svc_bi` RBAC tests pass.
- [ ] `gold.player_form` (`UC-01`) and `gold.player_anomaly` (`UC-02`) are queryable in Superset.

## ❓ Open Questions
- Q-01: Superset serving mode — direct read-only DuckDB `:memory:` attached to Polaris (`svc_bi`) vs. atomic read-only `serving.duckdb` cache fallback?
