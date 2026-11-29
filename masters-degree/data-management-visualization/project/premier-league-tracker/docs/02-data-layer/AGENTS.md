---
domain: 02-data-layer
version: 0.2.0
updated: 2026-11-27
---
# 🧊 AGENTS.md · 02 Data Layer & Governance

> Follows `CLAUDE.md`. Log schema or DQ changes in `CHANGELOG.md`.

## 🌟 Mission
Keep Lakehouse data traceable, validated, and observable across source contracts, canonical modeling, lineage, DQ gating, and ops telemetry.

## 🔭 Scope
- **In:** Source registry, raw JSON Schemas, logical data model & entity resolution, provenance/lineage specs, DQ rule catalog, telemetry spec (`ops.*`), Superset Data Health dashboard (`DL-07`), DQ issue log.
- **Out:** Ingestion/Dagster/dbt implementation (`03`), Product dashboards (`04`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..03 Problem, NFRs, Metrics | `docs/01-problem-framing/`, `contracts/metrics.yaml` | Required fields, freshness & DQ thresholds |
| 03-architecture | AP-03 Dataset registry | `contracts/datasets.yaml` | Binding lineage and DQ rules to Polaris tables |
| 03-architecture | AP-04 Serving contract (`ops.*`) | `contracts/serving.yaml` | Read-only `ops.*` tables powering `DL-07` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DL-01 | Source registry (3V, ToS, rate limits) | `contracts/sources.yaml` | draft |
| DL-02 | Raw ingestion JSON Schemas | `contracts/schemas/` | draft |
| DL-03 | Data model & entity resolution | `docs/02-data-layer/data-model.md` | draft |
| DL-04 | Provenance & lineage spec | `docs/02-data-layer/provenance.md` | draft |
| DL-05 | DQ rule catalog (`dbt test`) | `contracts/dq-rules.yaml` | draft |
| DL-06 | Telemetry spec (`ops.*`, logs, alerts) | `docs/02-data-layer/telemetry-spec.md` | draft |
| DL-07 | Data Health dashboard (Superset) | `bi/superset/ops/` | planned |
| DL-08 | DQ issue log | `docs/02-data-layer/issues.md` | draft |

## 📏 Rules
1. Unvalidated sources (missing `DL-02` JSON Schema) stay in `quarantine` outside `bronze.*`.
2. Classify each source `REAL`, `PROXY`, or `PARTIAL` with documented ToS and rate limits enforced by `pipelines/common/http_client.py`.
3. Fix data defects in Silver (Bronze stays immutable) and log them in `issues.md`.
4. `severity: error` DQ rules block the `gold_staging` → `gold` promote gate; `severity: warn` logs and alerts.
5. `DL-07` charts read real `ops.*` measurements (job runs, row flow, DQ pass rates, container usage).

## ✅ Definition of Done
- [ ] Phase 1 batch sources (`DS-01`..`DS-03`) active with 3V evidence and JSON Schemas (streaming in Phase 2).
- [ ] End-to-end lineage (`dbt docs` + Iceberg snapshots) covers all `gold.*` tables.
- [ ] `DL-07` Superset ops dashboard renders real `ops.*` telemetry against NFR thresholds.
- [ ] `DL-08` assigns owners to open `error`-severity issues.

## ❓ Open Questions
- Q-01: Confirm `DS-03` — ESPN `eng.1` summary JSON, StatsBomb `2015/16` Open Data, or both?
