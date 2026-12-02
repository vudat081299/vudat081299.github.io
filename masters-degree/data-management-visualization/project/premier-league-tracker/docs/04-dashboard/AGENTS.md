---
domain: 04-dashboard
version: 0.3.0
updated: 2026-12-02
---
# 📊 AGENTS.md · 04 Product Dashboard (Apache Superset)

> Follows `CLAUDE.md`. Log query-need or spec changes in `CHANGELOG.md`.

## 🌟 Mission
Deliver four real-data **Apache Superset** panels answering `BQ-1` (Match Outliers), `BQ-2` (Referee ANOM), `BQ-3` (Team/Manager CUSUM), and `BQ-4` (Home Advantage SPRT) over `gold.*` Iceberg marts with explicit freshness, coverage, and caveat disclosures.

## 🔭 Scope
- **In:** Dashboard spec (4 BQ panels; Phase 2 live panel optional), query requirements, exported Superset product bundles, BI smoke tests.
- **Out:** Ops Data Health dashboard (`02` · `bi/superset/ops/`), statistical derivations (`03`), problem framing (`01`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..04 Problem, NFRs, Metrics, Limitations | `docs/01-problem-framing/`, `contracts/metrics.yaml` | BQ-1..BQ-4 narrative, metric labels, `L-xx` caveats |
| 02-data-layer | DL-03 Star model, DL-08 DQ issues | `docs/02-data-layer/` | Table grains, era flags, active data-quality notices |
| 03-architecture | AP-04 Serving contract (`gold.bq1..bq4`) | `contracts/serving.yaml` | Read-only marts via `svc_bi` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DB-01 | Dashboard spec (4 BQ panels, charts, caveats) | `docs/04-dashboard/spec.md` | draft |
| DB-02 | Query needs (views, filters, aggregations, latency) | `docs/04-dashboard/query-needs.md` | draft |
| DB-03 | Superset product exports & BI smoke tests | `bi/superset/product/`, `tests/bi/` | planned |

## 📏 Rules
1. Query only `gold.*` views in `contracts/serving.yaml` via `svc_bi`; request additions through `query-needs.md`.
2. Each panel answers one Business Question (`BQ-1`..`BQ-4`) using its dedicated statistical mart and cites relevant `L-xx` / `DL-08` caveats.
3. Every dashboard page displays freshness (`last_updated_ts`) and coverage (`seasons_covered`, `xg_non_null_pct`) from `gold.dataset_meta`.
4. Use observational wording (e.g., CUSUM break coinciding with a manager change is an observation, not proven causation).
5. Export dashboards/datasets to `bi/superset/product/`, cover serving SQL in `tests/bi/`, and keep WCAG AA contrast without color-only encoding.

## ✅ Definition of Done
- [ ] All 4 BQ panels render from real `gold.bq1`..`bq4` Iceberg data in Superset.
- [ ] Exported bundles re-import cleanly on a fresh stack bootstrap.
- [ ] `tests/bi/` SQL and read-only RBAC smoke tests pass.
- [ ] Accepted against the 4-act narrative in Part 1.

## ❓ Open Questions
- Q-01: Confirm `BQ-4` SPRT default display — decisive matches (`exclude_draws = true`) vs. all-match home-win probability toggle?
