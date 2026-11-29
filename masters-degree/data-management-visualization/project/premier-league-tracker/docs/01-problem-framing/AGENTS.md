---
domain: 01-problem-framing
version: 0.2.0
updated: 2026-11-27
---
# 🎯 AGENTS.md · 01 Problem Framing & Product Requirements

> Follows `CLAUDE.md`. Log metric or scope changes in `CHANGELOG.md`.

## 🌟 Mission
Define who uses the platform, what decisions it informs, how metrics are calculated, and where analytical limits sit.

## 🔭 Scope
- **In:** Problem question, personas, assumptions, `UC-01`/`UC-02`, FR/NFRs, metric dictionary (`M-xxx`), limitations (`L-xx`), final acceptance.
- **Out:** Ingestion & schemas (`02`), Lakehouse/dbt/Dagster (`03`), Superset UI (`04`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 02-data-layer | DL-01 Source registry | `contracts/sources.yaml` | Verifying metric data availability |
| 02-data-layer | DL-08 DQ issue log | `docs/02-data-layer/issues.md` | Promoting persistent gaps to `L-xx` |
| 04-dashboard | DB-01 Dashboard spec | `docs/04-dashboard/spec.md` | Checking persona coverage |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| PF-01 | Problem statement, personas, UC-01/UC-02, scope | `docs/01-problem-framing/problem-statement.md` | draft |
| PF-02 | FR / NFRs + traceability | `docs/01-problem-framing/requirements.md` | draft |
| PF-03 | Metric dictionary (`M-xxx`) | `contracts/metrics.yaml` | draft |
| PF-04 | Limitations register (`L-xx`) | `docs/01-problem-framing/limitations.md` | draft |

## 📏 Rules
1. Define metrics only in `contracts/metrics.yaml`; downstream code references `M-xxx`.
2. Every use case defines question, persona, decision, metrics, and acceptance criteria.
3. Counting metrics default to per-90 with `min_sample` thresholds (`>= 450` season / `>= 180` rolling mins).
4. Promote persistent caveats from `02`–`04` into `limitations.md` (`L-xx`).

## ✅ Definition of Done
- [ ] `PF-01`..`PF-04` finalized and approved.
- [ ] Every FR maps to a Superset chart (`DB-01`) or Gold table (`AP-03`).
- [ ] Traceability table links requirements to concrete evidence.

## ❓ Open Questions
- Q-01: Primary persona (analyst, fantasy manager, or coaching staff) and top decision?
- Q-02: Default view window (current season vs. full 11-season archive)?
