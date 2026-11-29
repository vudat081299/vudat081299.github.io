# 📝 Changelog

Append-only, newest first.

```markdown
## YYYY-MM-DD · <scope> vX.Y.Z · MAJOR|MINOR|PATCH|INIT
- Changes: ...
- Impact: ...
```

## ✨ 2026-11-27 · repo & architecture v0.2.0 · MAJOR
- Changes:
  - Adopted an **Open Lakehouse 3-tier Medallion** Phase 1 stack (`MinIO`, `PostgreSQL`, `Apache Iceberg V2`, `Apache Polaris`, `DuckDB`, `dbt`, `Dagster`, `Apache Superset`) with an additive Phase 2 Lakehouse Lambda streaming seam (`--profile streaming`).
  - Reorganized the repository into a functional monorepo (`docs/`, `contracts/`, `infra/`, `pipelines/`, `dbt/`, `bi/superset/`, `samples/`, `tests/`).
  - Removed `scripts/check_contracts.py`, `.github/workflows/contracts-check.yml`, and the `make check` target; emptied `.env.example`; gitignored `HANDOFF.md`.
  - Drafted HLD + LLD in `docs/03-architecture/architecture.md` and refreshed root, `.github/`, and domain docs in English.
- Impact: All four domains align to `contracts/` and the Polaris/Iceberg layout.

## 🌱 2026-11-26 · initial scaffold v0.1.0 · INIT
- Changes: Initialized repository structure, `CLAUDE.md`, four module contracts (`01`–`04`), and baseline specs.
- Impact: Project bootstrap.
