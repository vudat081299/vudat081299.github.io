# 🧊 02 · Data Layer & Governance

Defines external sources, validation schemas, canonical data modeling, lineage, DQ rules, and operational telemetry.

## 📦 Artifacts
```text
contracts/
├── sources.yaml          # DL-01 — source registry (3V, ToS, rate limits)
├── schemas/              # DL-02 — raw ingestion JSON Schemas
└── dq-rules.yaml         # DL-05 — DQ rules executed via `dbt test`

docs/02-data-layer/
├── AGENTS.md             # Domain scope, I/O, rules, DoD
├── data-model.md         # DL-03 — Bronze/Silver/Gold/Ops grain, PKs, entity resolution
├── provenance.md         # DL-04 — provenance envelope, quarantine/, lineage
├── telemetry-spec.md     # DL-06 — ops.* tables, structured logs, alerts
└── issues.md             # DL-08 — active DQ issue log

bi/superset/ops/          # DL-07 — exported Superset Data Health dashboard
```

## 🐾 Workflow
1. Register verified sources in `contracts/sources.yaml` and add matching JSON Schemas in `contracts/schemas/`.
2. Maintain table grains and canonical entity resolution in `data-model.md`.
3. Map declarative DQ rules in `contracts/dq-rules.yaml` 1:1 to `dbt test`.
4. Surface `ops.*` telemetry in `bi/superset/ops/` and track incidents in `issues.md`.
