# 🧊 02 · Data Layer & Governance

Defines external sources, validation schemas, canonical data modeling, lineage, DQ rules, acceptance checks on BE builds, and operational telemetry, and implements the data requirements (`DS-08` ingestion, `dbt/` Silver and Gold, `ops.*` telemetry, `DL-07`). Version 0.6.0.

## 📦 Artifacts
```text
contracts/
├── sources.yaml          # DL-01 — source registry: DS-01 Zenodo, DS-08 Wikipedia managerial changes (parse rules, team map)
├── schemas/              # DL-02 — raw ingestion JSON Schemas (zenodo_epl_matches, wiki_manager_changes)
└── dq-rules.yaml         # DL-05 — DQ rules DQ-001..030 (withdrawn ids listed in the file) executed as tests

docs/02-data-layer/
├── AGENTS.md             # Domain scope, I/O, rules, DoD, open questions
├── data-model.md         # DL-03 — Bronze/Silver/Gold/Ops grain, PKs, entity resolution, required changes REQ-xx (data, advisory, order of work)
├── data-dictionary.md    # DL-03 companion — the 85 raw DS-01 columns, measured
├── provenance.md         # DL-04 — provenance envelope, quarantine/, lineage, trace-back checks
├── telemetry-spec.md     # DL-06 — ops.* tables, structured logs, alerts
├── issues.md             # DL-08 — DQ issue log DQI-001..014 with reproduce queries
├── acceptance-checks.md  # DL-09 — data acceptance checks AC-01..29 (withdrawn ids listed in the file) on BE's build
└── BE-handoff.md         # Status page for BE (03): REQs done and where, what is left, how to run, open questions

bi/superset/ops/          # DL-07 — Superset Data Health dashboard bundle, loaded by infra/superset/init_superset.sh
```

## 🐾 Workflow
1. Register verified sources in `contracts/sources.yaml` and add matching JSON Schemas in `contracts/schemas/`.
2. Maintain table grains and canonical entity resolution in `data-model.md`; list every change BE or dashboard must make as one `REQ-xx` there, data or advisory, in the order of work.
3. Map declarative DQ rules in `contracts/dq-rules.yaml` 1:1 to `dbt test`.
4. Log each data defect in `issues.md` with its measured count and a reproduce query.
5. Implement data requirements in `pipelines/ingestion/`, `dbt/` and `pipelines/common/telemetry.py`; re-run `acceptance-checks.md` on each build; a failed check points to its `REQ-xx`.
6. Surface `ops.*` telemetry in `bi/superset/ops/`.
