# 📊 04 · Product Dashboard (Apache Superset)

Builds **Apache Superset** dashboards over `gold.*` Iceberg tables for league overview, rolling form (`UC-01`), and anomalies (`UC-02`).

## 📦 Artifacts
```text
docs/04-dashboard/
├── AGENTS.md             # Domain scope, I/O, rules, DoD
├── spec.md               # DB-01 — pages, charts, metrics, views, caveats
└── query-needs.md        # DB-02 — SQL filters, aggregations, latency targets

bi/superset/product/      # DB-03 — exported Superset dashboard YAML/ZIP bundles
tests/bi/                 # Serving SQL & read-only RBAC smoke tests
```

## 🐾 Workflow
1. Map charts in `spec.md` (question → `M-xxx` → `gold.*` view → `L-xx` caveat).
2. Log missing filters or views in `query-needs.md` for `contracts/serving.yaml`.
3. Build dashboards against read-only `gold.*` (`svc_bi`) and export bundles to `bi/superset/product/`.
4. Pass `tests/bi/` smoke tests and review against `docs/01-problem-framing/problem-statement.md`.
