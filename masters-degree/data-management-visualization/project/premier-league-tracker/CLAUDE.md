# 🧭 CLAUDE.md — Engineering & Agent Rules

Precedence: **`CLAUDE.md` > `contracts/` & `docs/03-architecture/architecture.md` > `README.md`**.

---

## ⚽ 1. Project

- **Scope:** Match-level EPL retrospective analytics (`2000–2026`, `26` seasons, `9,880` matches) sourced from Zenodo `10.5281/zenodo.22055597` (`DS-01`).
- **Methods & Marts:** Match Outlier Detection (`BQ-1`), Referee ANOM (`BQ-2`), Team/Manager CUSUM (`BQ-3`), Home Advantage SPRT (`BQ-4`).
- **Phase 1:** Open Lakehouse Medallion + Silver Star Schema (see `docs/03-architecture/architecture.md`).
- **Phase 2 (Optional):** Additive Lakehouse Lambda speed layer (`--profile streaming`).

---

## 🗂️ 2. Repository Layout

| Path | Responsibility |
|---|---|
| `docs/` | Domain specs (`01-problem-framing/`, `02-data-layer/`, `03-architecture/`, `04-dashboard/`) |
| `contracts/` | Single source of truth: `sources.yaml`, `schemas/`, `datasets.yaml`, `serving.yaml`, `dq-rules.yaml`, `metrics.yaml` |
| `infra/` | Local stack & init scripts (`minio/`, `polaris/`, `dagster/`, `superset/`) |
| `pipelines/` | Ingestion, Dagster assets, shared utilities, statistical/ML helpers, Iceberg maintenance |
| `dbt/` | `dbt-duckdb` models (`staging`, `silver` Star Schema, `gold` BQ marts), macros, tests |
| `bi/superset/` | Exported Superset dashboards (`product/` and `ops/`) |
| `samples/` | Frozen fixtures (`<= 1 MB`) for offline tests |
| `tests/` | Automated suites (`ingestion/`, `transform/`, `analytics/`, `bi/`) |

---

## 📜 3. Contracts & Changes

- Define each metric (`M-xxx`), source (`DS-xx`), DQ rule (`DQ-xxx`), dataset, serving view, and caveat (`L-xx`) once in `contracts/` or `limitations.md`; reference by ID elsewhere.
- Keep `contracts/`, `dbt/`, `pipelines/`, and `bi/` synchronized and log interface changes in `CHANGELOG.md`.

---

## 🏷️ 4. Naming & Data Conventions

- **Language:** English for code, docs, tables, columns, IDs, and Conventional Commits (`feat(dbt): ...`, `fix(ingestion): ...`).
- **Time:** UTC ISO-8601; `*_ts` for timestamps, `*_date` for dates.
- **Canonical IDs:**
  - `season_id`: `'YYYY-YY'` (mapped from raw `'0001'`..`'2526'`).
  - `team_id`, `referee_id`, `manager_id`: deterministic canonical slugs (referee variants mapped in `silver.bridge_referee_name`).
  - `tenure_id`: `{team_id}_{manager_id}_{tenure_seq}` derived chronologically in `silver.dim_manager_tenure`.
  - `match_id`: `{season_id}_{home_team_id}_{away_team_id}`.
- **Iceberg tables:** `<namespace>.<entity>` in `snake_case` (`bronze`, `silver`, `gold_staging`, `gold`, `ops`).
- **Provenance (Bronze → Gold):** `_source_id`, `_ingested_at`, `_run_id` (Dagster `run_id`), `_schema_version`, `_source_row_num`.
- **Nullable epochs:** Keep `xg_home` / `xg_away` strictly `NULL` before `2018-19` and wherever missing — never impute to `0` or mean.
- **Season-grain isolation:** Keep raw end-of-season standings (`cols 32–51`) and trophy flags (`cols 66–85`) in `silver.fact_team_season_summary`, outside `fact_match`.

---

## 🧊 5. Architecture & Governance Rules

- **Immutable Bronze:** Append-only (`s3:DeleteObject` denied on `bronze/*`); route invalid rows to `s3://epl-warehouse/quarantine/`.
- **DuckDB Iceberg writes:** Avoid `CREATE OR REPLACE` on Polaris-attached Iceberg tables; use `DROP` + `CREATE` or staging swap.
- **WAP DQ Gate:** Build `gold_staging.*` → run `dbt test` → promote to `gold.*` only when all `severity: error` checks pass.
- **Serving isolation:** Superset reads only `gold.*` and `ops.*` via Polaris principal `svc_bi`.
- **Chronological integrity:** CUSUM (`BQ-3`) and SPRT (`BQ-4`) must be strictly sequential with anti-leakage tests in `tests/analytics/`.

---

## 🛡️ 6. Security, Ethics & Evidence

- Public data only; respect Zenodo `CC BY-NC 4.0` attribution (`contracts/sources.yaml`).
- Keep credentials in gitignored `.env` (`env_var()`); keep bulk CSV/Parquet files out of Git.
- Label claims **Observation**, **Hypothesis**, or **Causation** (only with explicit causal design); manager-change coincidence with CUSUM breaks is observational.
- Every dashboard page displays freshness, coverage (`gold.dataset_meta`), and `L-xx` caveats.

---

## 🤖 7. Agent Rules & Definition of Done

- Read `CLAUDE.md`, `docs/03-architecture/architecture.md`, `docs/02-data-layer/data-model.md`, and relevant `contracts/` before editing.
- Omit placeholders (`TODO`, `TBD`, `XXXXX`) and fabricated data; verify against real inputs.
- Commit or push only when explicitly requested.
- **DoD:**
  - [ ] Relevant tests (`pytest`, `dbt test`) pass.
  - [ ] `contracts/`, `docs/`, and `CHANGELOG.md` reflect interface changes.
  - [ ] No secrets or bulk datasets staged.
