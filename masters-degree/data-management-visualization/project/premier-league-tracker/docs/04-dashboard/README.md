# 📊 04 · Product Dashboard (Apache Superset)

Builds **Apache Superset** product dashboards over read-only `gold.*` Iceberg marts (`svc_bi`) answering the four match-level Business Questions (`BQ-1` Match Outliers, `BQ-2` Referee ANOM, `BQ-3` Team/Manager CUSUM, `BQ-4` Home Advantage SPRT).

## 📦 Artifacts
```text
docs/04-dashboard/
├── AGENTS.md             # Domain scope, I/O, rules, DoD
├── spec.md               # DB-01 — 4-BQ pages, charts, views, caveats
└── query-needs.md        # DB-02 — SQL filters, aggregations, latency targets

bi/superset/product/      # DB-03 — auto-imported Superset YAML bundles (bq1_match_outliers active)
tests/bi/                 # Serving SQL, bundle integrity, and svc_bi RBAC smoke tests
```

## 🐾 Workflow
1. Map charts in `spec.md` (question → `gold.*` view → visual encoding → `DQI-xx` / `L-xx` caveat).
2. Declare serving queries and filters in `query-needs.md` aligned to `contracts/serving.yaml`.
3. Build version-controlled YAML bundles under `bi/superset/product/<bundle>/` using the shared `EPL Lakehouse (svc_bi)` database and `gold.dataset_meta` header disclosure.
4. Verify Superset auto-import, live chart execution, and `make test-bi`.
