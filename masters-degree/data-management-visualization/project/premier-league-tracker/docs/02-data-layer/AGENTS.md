---
domain: 02-data-layer
version: 0.5.2
updated: 2026-12-06
---
# 🧊 AGENTS.md · 02 Data Layer & Governance

> Follows `CLAUDE.md`. Log schema or DQ changes in `CHANGELOG.md`.

## 🌟 Mission
Keep Lakehouse data traceable, validated, and observable across Zenodo source contracts, the Silver Star Schema, lineage, DQ gating, and ops telemetry.

## 🔭 Scope
- **In:** Source registry (`DS-01` Zenodo `22055597`, `DS-08` Wikipedia "Managerial changes" pages pinned by revision id), raw JSON Schemas, Silver Star Schema & normalization bridges, manager tenure spec from `DS-08`, data dictionary, provenance/lineage specs, DQ rule catalog (`DQ-001..032`), DQ issue log (`DQI-001..014`), the requirement list for BE and dashboard (`REQ-xx`), data acceptance checks on BE builds (`DL-09`), telemetry spec (`ops.*`), Superset Data Health dashboard (`DL-07`).
- **Out:** Ingestion/Dagster/dbt implementation (`03`), Product dashboards (`04`), BQ methods and thresholds (`01`).

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | PF-01..03 Problem, NFRs, Metrics | `docs/01-problem-framing/`, `contracts/metrics.yaml` | Required fields, BQ-1..BQ-4 columns, DQ thresholds |
| 03-architecture | AP-03 Dataset registry | `contracts/datasets.yaml` | Binding lineage and DQ rules to Polaris tables |
| 03-architecture | AP-04 Serving contract (`ops.*`) | `contracts/serving.yaml` | Read-only `ops.*` tables powering `DL-07` |
| 03-architecture | BE build (`dbt/`, `pipelines/`) | repository commit | Build under test for `DL-09` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DL-01 | Source registry (`DS-01` Zenodo 22055597, `DS-08` Wikipedia managerial changes) | `contracts/sources.yaml` | draft |
| DL-02 | Raw ingestion JSON Schemas (`DS-01`, `DS-08`) | `contracts/schemas/zenodo_epl_matches.schema.json`, `contracts/schemas/wiki_manager_changes.schema.json` | draft |
| DL-03 | Medallion + Silver Star Schema data model, required changes `REQ-01..REQ-19` | `docs/02-data-layer/data-model.md` | draft |
| DL-03 (companion) | Data dictionary (`85` raw `DS-01` columns) | `docs/02-data-layer/data-dictionary.md` | draft |
| DL-04 | Provenance & lineage spec | `docs/02-data-layer/provenance.md` | draft |
| DL-05 | DQ rule catalog (`DQ-001..032`, `dbt test`) | `contracts/dq-rules.yaml` | draft |
| DL-06 | Telemetry spec (`ops.*`, logs, alerts) | `docs/02-data-layer/telemetry-spec.md` | draft |
| DL-07 | Data Health dashboard (Superset) | `bi/superset/ops/` | planned |
| DL-08 | DQ issue log (`DQI-001..014`) | `docs/02-data-layer/issues.md` | draft |
| DL-09 | Data acceptance checks on BE builds (`AC-01..29`) | `docs/02-data-layer/acceptance-checks.md` | draft |

## 📏 Rules
1. Validate raw records against `contracts/schemas/zenodo_epl_matches.schema.json` (`DS-01`) and `contracts/schemas/wiki_manager_changes.schema.json` (`DS-08`) before Bronze; route failures to `quarantine/`.
2. Preserve nullable epochs (`xg_home`/`xg_away` stay `NULL` before `2018-19` and wherever missing); gate xG use per season (`dim_season.xg_usable`); isolate end-of-season standings in `silver.fact_team_season_summary`.
3. Normalize referee spelling variants in `silver.bridge_referee_name`; build manager tenures in `silver.dim_manager_tenure` from `DS-08`, never from Zenodo manager names (`DQI-007`); Bronze stays immutable.
4. `severity: error` DQ rules block the `gold_staging` → `gold` promote gate; `severity: warn` logs to `ops.dq_results` and alerts.
5. `DL-07` charts read real `ops.*` measurements (job runs, row flow, DQ pass rates, container usage).
6. Flag source defects, never impute: raw values stay in Silver; a boolean or season-level gate marks them.
7. A change BE or dashboard must make gets one `REQ-xx` in `data-model.md` → Required changes; other files cite that id.
8. Every count in these docs comes from a query on the real files, written next to it or in a Reproduce section.

## ✅ Definition of Done
- [ ] `DS-01` and `DS-08` schemas, Silver Star Schema, and `DQ-001`..`DQ-032` implemented in `dbt test` (`REQ-11`): `error` rules pass, `warn` rules report their `expected_violations`.
- [ ] Data requirements `REQ-01`..`REQ-19` closed, except the advisory `REQ-10`, `REQ-12`, `REQ-15`; `DL-09` shows no `fail` or `warn` on BE's build (`pending 01` and `advisory` checks are tracked, not blocking).
- [ ] End-to-end lineage (`dbt docs` + Iceberg snapshots) covers all `gold.bq1`..`bq4` tables; trace-back checks `TB-1`..`TB-3` pass.
- [ ] `DL-07` Superset ops dashboard renders real `ops.*` telemetry.
- [ ] `DL-08` tracks all known issues with status and owners.

## ❓ Open Questions
- Q-01 (closed): referee audit found `85` raw names, `85` canonical `referee_id`, `0` spelling variants; `silver.bridge_referee_name` needs no merge rows (`DQ-028`).
- Q-02: Which pinned reference source (`DS-xx` id) cites the crowd window dates behind `crowd_regime` (`REQ-07`)? Cited so far, not pinned: fans returned from Matchweek 11 (https://www.premierleague.com/news/1924351) and the match records listed in `DQI-013`. Until then the dates are a reference only.
- Q-03: BQ-4: treat the `85` `limited` matches of `2020-21` (`65` December, `20` May) as their own group, or exclude them?
- Q-04: BQ-1: no season has usable xG; confirm the xG axis is replaced by shots on target (`REQ-01`, `REQ-02`).
- Q-05: Season standings: model official points deductions, or publish results-only `points_from_results` (`REQ-06`)?
- Q-06: `DS-08` fetch: which public project repository URL replaces `<project-repository-URL>` in the Wikimedia User-Agent?
- Q-07: Dashboard policy for person names: `serving.yaml` exposes `referee_name_canonical` and `manager_name_canonical`; show names or ids only?
