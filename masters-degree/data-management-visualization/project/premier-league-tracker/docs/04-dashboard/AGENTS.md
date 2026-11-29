---
domain: 04-dashboard
version: 0.2.0
updated: 2026-11-27
---
# 📊 AGENTS.md · 04 Product Dashboard (Apache Superset)

> Follows `CLAUDE.md`. Log query-need or spec changes in `CHANGELOG.md`.

## 🌟 Mission
Deliver real-data Superset dashboards over `gold.*` Iceberg tables for rolling form trends (`UC-01`) and anomalies (`UC-02`), with explicit freshness, coverage, and caveat disclosures.

## 🔭 Scope
- **In:** Dashboard spec (`P1` Overview, `P2` Player Profile, `P3` Anomalies; `P4` Live in Phase 2), query requirements, exported Superset product bundles, BI smoke tests.
- **Out:** Ops Data Health dashboard (`02` · `bi/superset/ops/`), metric formulas (`01`), Lakehouse pipelines (`03`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..04 Personas, FR/NFRs, Metrics, Limitations | `docs/01-problem-framing/`, `contracts/metrics.yaml` | Questions, metric labels/units, `L-xx` caveats |
| 02-data-layer | DL-03 Data model, DL-08 DQ issues | `docs/02-data-layer/` | Table grains and active data-quality notices |
| 03-architecture | AP-04 Serving contract (`gold.*`) | `contracts/serving.yaml` | Read-only data views via `svc_bi` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DB-01 | Dashboard spec (pages, charts, metrics, caveats) | `docs/04-dashboard/spec.md` | draft |
| DB-02 | Query needs (views, filters, aggregations, latency) | `docs/04-dashboard/query-needs.md` | draft |
| DB-03 | Superset product exports & BI smoke tests | `bi/superset/product/`, `tests/bi/` | planned |

## 📏 Rules
1. Query only `gold.*` views in `contracts/serving.yaml` via `svc_bi`; request additions through `query-needs.md`.
2. Every chart specifies question (`UC`/`FR`), metric (`M-xxx`), view (`AP-04`), and caveat (`L-xx` / `DL-08`).
3. Every page shows freshness (`last_updated_ts`) and coverage from `gold.dataset_meta`.
4. Default counting metrics to per-90 with `eligible_min_sample = true`; label raw totals explicitly.
5. Export dashboards/datasets to `bi/superset/product/`, cover serving SQL in `tests/bi/`, and keep WCAG AA contrast without color-only encoding.

## ✅ Definition of Done
- [ ] `P1`–`P3` charts render from real `gold.*` Iceberg data in Superset.
- [ ] Exported bundles re-import cleanly on a fresh `make up`.
- [ ] `tests/bi/` SQL and read-only RBAC smoke tests pass.
- [ ] Accepted against persona questions in `docs/01-problem-framing/problem-statement.md`.

## ❓ Open Questions
- Q-01: Default `P1 Overview` season filter — current (`2026-27`) or latest completed (`2025-26`)?
