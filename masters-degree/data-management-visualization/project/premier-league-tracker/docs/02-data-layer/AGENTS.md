---
domain: 02-data-layer
version: 0.3.0
updated: 2026-12-02
---
# 🧊 AGENTS.md · 02 Data Layer & Governance

> Follows `CLAUDE.md`. Log schema or DQ changes in `CHANGELOG.md`.

## 🌟 Mission
Keep Lakehouse data traceable, validated, and observable across Zenodo source contracts, the Silver Star Schema, lineage, DQ gating, and ops telemetry.

## 🔭 Scope
- **In:** Source registry (`DS-01` Zenodo `22055597`), raw JSON Schema, Silver Star Schema & normalization bridges, provenance/lineage specs, DQ rule catalog (`DQ-001..012`), telemetry spec (`ops.*`), Superset Data Health dashboard (`DL-07`), DQ issue log.
- **Out:** Ingestion/Dagster/dbt implementation (`03`), Product dashboards (`04`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..03 Problem, NFRs, Metrics | `docs/01-problem-framing/`, `contracts/metrics.yaml` | Required fields, BQ-1..BQ-4 columns, DQ thresholds |
| 03-architecture | AP-03 Dataset registry | `contracts/datasets.yaml` | Binding lineage and DQ rules to Polaris tables |
| 03-architecture | AP-04 Serving contract (`ops.*`) | `contracts/serving.yaml` | Read-only `ops.*` tables powering `DL-07` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DL-01 | Source registry (`DS-01` Zenodo 22055597) | `contracts/sources.yaml` | draft |
| DL-02 | Raw ingestion JSON Schema | `contracts/schemas/zenodo_epl_matches.schema.json` | draft |
| DL-03 | Medallion + Silver Star Schema data model | `docs/02-data-layer/data-model.md` | draft |
| DL-04 | Provenance & lineage spec | `docs/02-data-layer/provenance.md` | draft |
| DL-05 | DQ rule catalog (`dbt test`) | `contracts/dq-rules.yaml` | draft |
| DL-06 | Telemetry spec (`ops.*`, logs, alerts) | `docs/02-data-layer/telemetry-spec.md` | draft |
| DL-07 | Data Health dashboard (Superset) | `bi/superset/ops/` | planned |
| DL-08 | DQ issue log | `docs/02-data-layer/issues.md` | draft |

## 📏 Rules
1. Validate raw records against `contracts/schemas/zenodo_epl_matches.schema.json` before Bronze; route failures to `quarantine/`.
2. Preserve nullable epochs (`xg_home`/`xg_away` stay `NULL` before `2018-19` and wherever missing); isolate end-of-season standings in `silver.fact_team_season_summary`.
3. Normalize referee spelling variants in `silver.bridge_referee_name` and derive manager start dates in `silver.dim_manager_tenure`; Bronze stays immutable.
4. `severity: error` DQ rules block the `gold_staging` → `gold` promote gate; `severity: warn` logs to `ops.dq_results` and alerts.
5. `DL-07` charts read real `ops.*` measurements (job runs, row flow, DQ pass rates, container usage).

## ✅ Definition of Done
- [ ] `DS-01` schema, Silver Star Schema, and `DQ-001`..`DQ-012` implemented and passing in `dbt test`.
- [ ] End-to-end lineage (`dbt docs` + Iceberg snapshots) covers all `gold.bq1`..`bq4` tables.
- [ ] `DL-07` Superset ops dashboard renders real `ops.*` telemetry.
- [ ] `DL-08` tracks all known issues with status and owners.

## ❓ Open Questions
- Q-01: Confirm exact referee spelling-variant mapping rows inside `silver.bridge_referee_name` once full referee audit finishes.
