# 🧭 CLAUDE.md — Engineering & Agent Rules

Precedence: **`CLAUDE.md` > `contracts/` & `docs/03-architecture/architecture.md` > `README.md`**.

---

## ⚽ 1. Project

- **Phase 1:** Open Lakehouse 3-tier Medallion batch stack (see `docs/03-architecture/architecture.md`).
- **Phase 2 (Optional):** Additive Lakehouse Lambda speed layer (`--profile streaming`).
- **Use Cases:** Rolling form trends (`UC-01`) and point-in-time anomaly detection (`UC-02`).

---

## 🗂️ 2. Repository Layout

| Path | Responsibility |
|---|---|
| `docs/` | Domain specs (`01-problem-framing/`, `02-data-layer/`, `03-architecture/`, `04-dashboard/`) |
| `contracts/` | Single source of truth: `metrics.yaml`, `sources.yaml`, `datasets.yaml`, `serving.yaml`, `dq-rules.yaml`, `schemas/` |
| `infra/` | Local Docker Compose & init scripts (`minio/`, `polaris/`, `dagster/`, `superset/`) |
| `pipelines/` | Ingestion, Dagster assets, shared utilities, optional ML, Iceberg maintenance |
| `dbt/` | `dbt-duckdb` models (`staging`, `silver`, `gold`), macros, tests |
| `bi/superset/` | Exported Superset dashboards (`product/` and `ops/`) |
| `samples/` | Frozen fixtures (`<= 1 MB`) for offline tests |
| `tests/` | Automated suites (`ingestion/`, `transform/`, `analytics/`, `bi/`) |

---

## 📜 3. Contracts & Changes

- Define each metric (`M-xxx`), source (`DS-xx`), DQ rule (`DQ-xxx`), dataset, serving view, and caveat (`L-xx`) once in `contracts/` or `limitations.md`; reference by ID elsewhere.
- Keep `contracts/`, `dbt/`, `pipelines/`, and `bi/` synchronized and log interface changes in `CHANGELOG.md`.

---

## 🏷️ 4. Naming & Data Conventions

- **Language:** English for code, docs, tables, columns, metric IDs, and Conventional Commits (`feat(dbt): ...`, `fix(ingestion): ...`).
- **Time:** UTC ISO-8601; `*_ts` for timestamps, `*_date` for dates.
- **Canonical IDs:** `player_id` (`pl_<element_code>`), `team_id` (slug from persistent `team_code`), `match_id` (`{season_id}_{gw:02d}_{home}_{away}`), `season_id` (`YYYY-YY`). Raw vendor IDs live in `src_<source>_id` and `silver.bridge_player_id`.
- **Iceberg tables:** `<namespace>.<entity>` in `snake_case` (`bronze`, `silver`, `gold_staging`, `gold`, `ops`).
- **Provenance (Bronze → Gold):** `_source_id`, `_ingested_at`, `_run_id` (Dagster `run_id`), `_schema_version`, `_event_ts`.
- **Missing historical fields:** Cast unavailable metrics (e.g., pre-2022 `xG`/`xA`) to `NULL`, not `0.0`.

---

## 🧊 5. Architecture & Governance Rules

- **Immutable Bronze:** Append-only (`s3:DeleteObject` denied on `bronze/*`); route invalid rows to `s3://epl-warehouse/quarantine/`.
- **WAP DQ Gate:** Build `gold_staging.*` → run `dbt test` → promote to `gold.*` only when all `severity: error` checks pass.
- **Serving isolation:** Superset reads only `gold.*` and `ops.*` via Polaris principal `svc_bi`.
- **Point-in-time analytics:** Trends use `kickoff_ts <= anchor_ts`; anomaly baselines use `kickoff_ts < anchor_ts`, verified by `tests/analytics/`.
- **Stateless compute:** DuckDB runs `:memory:` against Polaris Iceberg; keep pipeline modules runnable from both Dagster and CLI.

---

## 🛡️ 6. Security, Ethics & Evidence

- Public data only; enforce source ToS and rate limits (`contracts/sources.yaml`).
- Keep credentials in gitignored `.env` (injected via `env_var()`); keep raw bulk data out of Git.
- On-pitch performance only; exclude medical diagnoses, private personal details, and social usernames before Bronze.
- Label claims **Observation**, **Hypothesis**, or **Causation** (only with causal design). Default counting metrics to per-90 with `min_sample` thresholds; show freshness, coverage, and `L-xx` caveats on every dashboard page.

---

## 🤖 7. Agent Rules & Definition of Done

- Read `CLAUDE.md`, `docs/03-architecture/architecture.md`, and relevant `contracts/` before editing.
- Omit placeholders (`TODO`, `TBD`, `XXXXX`) and fabricated data; state assumptions explicitly.
- Commit or push only when explicitly requested.
- **DoD:**
  - [ ] Relevant tests (`pytest`, `dbt test`) pass.
  - [ ] `contracts/`, `docs/`, and `CHANGELOG.md` reflect interface changes.
  - [ ] No secrets or bulk datasets staged.
