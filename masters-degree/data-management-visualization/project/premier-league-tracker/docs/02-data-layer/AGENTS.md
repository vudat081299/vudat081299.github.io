---
domain: 02-data-layer
version: 0.6.0
updated: 2026-12-06
---
# 🧊 AGENTS.md · 02 Data Layer & Governance

> Follows `CLAUDE.md`. Log schema or DQ changes in `CHANGELOG.md`.

## 🌟 Mission
Keep Lakehouse data traceable, validated, and observable across Zenodo source contracts, the Silver Star Schema, lineage, DQ gating, and ops telemetry.

## 🔭 Scope
- **In:** Source registry (`DS-01` Zenodo `22055597`, `DS-08` Wikipedia "Managerial changes" pages pinned by revision id), raw JSON Schemas, Silver Star Schema & normalization bridges, manager tenure spec from `DS-08`, data dictionary, provenance/lineage specs, DQ rule catalog (`DQ-001..030`, withdrawn ids listed in the file), DQ issue log (`DQI-001..014`), the requirement list for BE and dashboard (`REQ-xx`), data acceptance checks on BE builds (`DL-09`), telemetry spec (`ops.*`), Superset Data Health dashboard (`DL-07`). Implementation of the data requirements (data engineering is assigned to the data role): `DS-08` ingestion in `pipelines/ingestion/`, Silver and Gold models in `dbt/`, `ops.*` telemetry writers, `DL-07` bundle and its Superset loader.
- **Out:** Stack, Polaris, Dagster wiring and the advisory REQs (`03`), Product dashboards (`04`), BQ methods and thresholds (`01`).
- **Touched in 03's files:** `DS-08` and `DL-07` needed edits to `infra/polaris/init_polaris.py`, `infra/docker-compose.yml`, `infra/superset/*` and `pipelines/dagster/definitions.py`.

## 📥 Inputs
| From | Artifact | Path | Used for |
|---|---|---|---|
| 01-problem-framing | Part 1 problem statement (BQ-1..BQ-4), PF-01..03 | `EPL Part 1 Problem Statement.md`, `docs/01-problem-framing/`, `contracts/metrics.yaml` | Required fields, BQ-1..BQ-4 columns, DQ thresholds |
| 03-architecture | AP-03 Dataset registry | `contracts/datasets.yaml` | Binding lineage and DQ rules to Polaris tables |
| 03-architecture | AP-04 Serving contract (`ops.*`) | `contracts/serving.yaml` | Read-only `ops.*` tables powering `DL-07` |
| 03-architecture | Stack, Polaris and Dagster (`infra/`, `pipelines/dagster/`) | repository commit | Runtime for the data code; build under test for `DL-09` |

## 📤 Outputs
| ID | Artifact | Path | Status |
|---|---|---|---|
| DL-01 | Source registry (`DS-01` Zenodo 22055597, `DS-08` Wikipedia managerial changes) | `contracts/sources.yaml` | draft |
| DL-02 | Raw ingestion JSON Schemas (`DS-01`, `DS-08`) | `contracts/schemas/zenodo_epl_matches.schema.json`, `contracts/schemas/wiki_manager_changes.schema.json` | draft |
| DL-03 | Medallion + Silver Star Schema data model, required changes `REQ-01..REQ-19` (data and advisory) | `docs/02-data-layer/data-model.md` | draft |
| DL-03 (companion) | Data dictionary (`85` raw `DS-01` columns) | `docs/02-data-layer/data-dictionary.md` | draft |
| DL-04 | Provenance & lineage spec | `docs/02-data-layer/provenance.md` | draft |
| DL-05 | DQ rule catalog (`DQ-001..030`, `dbt test`; withdrawn ids listed in the file) | `contracts/dq-rules.yaml` | draft |
| DL-06 | Telemetry spec (`ops.*`, logs, alerts) | `docs/02-data-layer/telemetry-spec.md` | draft |
| DL-07 | Data Health dashboard (Superset) | `bi/superset/ops/` | done (`6` of `6` charts read `ops.*` on the Docker stack) |
| DL-08 | DQ issue log (`DQI-001..014`) | `docs/02-data-layer/issues.md` | draft |
| DL-09 | Data acceptance checks on BE builds (`AC-01..29`; withdrawn ids listed in the file) | `docs/02-data-layer/acceptance-checks.md` | draft |

## 📏 Rules
1. Validate raw records against `contracts/schemas/zenodo_epl_matches.schema.json` (`DS-01`) and `contracts/schemas/wiki_manager_changes.schema.json` (`DS-08`) before Bronze; route failures to `quarantine/`.
2. Keep raw xG in Silver as loaded (`NULL` where missing); no BQ-1 score uses xG (`DQI-008`, `DQ-016`); BQ-1 standardises within season. Do not serve the raw `Season*` columns (`DQI-009`).
3. Resolve referee names in `silver.bridge_referee_name` (`DQ-028`); build manager tenures in `silver.dim_manager_tenure` from `DS-08`, never from Zenodo manager names (`DQI-007`); Bronze stays immutable.
4. `severity: error` DQ rules block the `gold_staging` → `gold` promote gate; `severity: warn` logs to `ops.dq_results` and alerts.
5. `DL-07` charts read real `ops.*` measurements (job runs, row flow, DQ pass rates, container usage).
6. Flag source defects, never impute: raw values stay in Silver; a boolean or season-level gate marks them.
7. A change BE or dashboard must make gets one `REQ-xx` in `data-model.md` → Required changes; other files cite that id.
8. Every count in these docs comes from a query on the real files, written next to it or in a Reproduce section.

## ✅ Definition of Done
- [ ] `DS-01` and `DS-08` schemas, Silver Star Schema, and every DQ rule in `contracts/dq-rules.yaml` implemented as a test (`REQ-11`, `AC-26`): `error` rules pass, `warn` rules report their `expected_violations`.
- [ ] Data requirements in `data-model.md` closed in the order of work stated there; advisory REQs (`REQ-06`, `REQ-09`, `REQ-10`, `REQ-12`, `REQ-18`, `REQ-19`) do not block; `DL-09` shows no `fail` or `warn` on BE's build (`pending 01` and `advisory` checks are tracked, not blocking).
- [ ] End-to-end lineage (`dbt docs` + Iceberg snapshots) covers all `gold.bq1`..`bq4` tables; trace-back checks `TB-1`..`TB-3` pass (`TB-2` runs as `DQ-018`).
- [ ] `DL-07` Superset ops dashboard renders real `ops.*` telemetry.
- [ ] `DL-08` tracks all known issues with status and owners.

## ❓ Open Questions
Each question has a default the build uses until its owner answers.
- Q-03 (→ 01): BQ-4: treat the `85` `limited` matches of `2020-21` (`65` December, `20` May) as their own group, or drop them? Default: own group, excluded from the fanless test (`REQ-07`).
- Q-04 (→ 01): BQ-1 axes: Part 1 names goals, shots on target, cards, fouls and xG; xG is excluded (`DQI-008`). BQ-1 scores goals, shots on target, cards and fouls, each standardised within season (`REQ-02`). Are these four axes enough without xG? Default: yes.
- Q-07 (→ 04): show person names on the dashboard (`serving.yaml` `referee_name_canonical`, `manager_name_canonical`) or ids only? BQ-2 answers "which referees", so this decides the BQ-2 panel. Default (chosen by data role; 04 confirms): names as `serving.yaml` serves them today.
- Q-08 (→ 01, owner): accept `DS-08` Wikipedia (CC BY-SA 4.0) as a second source next to Zenodo (CC BY-NC 4.0), although Part 1 names one citable CSV? Default: yes. Fallback: drop the manager overlay from BQ-3; team CUSUM runs unchanged.
- Note for 01: Part 1 says referee names have spelling variants; the CSV has `0` near-duplicate pairs (`DQ-028`).
