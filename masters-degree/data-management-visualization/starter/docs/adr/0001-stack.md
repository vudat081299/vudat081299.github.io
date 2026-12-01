# ADR 0001 · Phase 1 stack

- Status: accepted.
- Scope: the batch pipeline of Phase 1 on one machine. Phase 2 streaming is out of this record.
- Inputs: the team's `docs/03-architecture/architecture.md`; what was built and run in `infra/`
  (`infra/README.md`, sections "Phiên bản đã chạy thật" and "dbt ghi vào Iceberg thế nào").

## Context

- Data is small: one 4.5 MB CSV (9,880 rows x 85 columns) and 26 Wikipedia pages.
- The course grades data management, not volume: catalog, versions, access control, lineage, quality gates.
- One laptop, one person, no cloud account; the stack must come up with one command and run offline after the
  first download.
- The four methods (MCD, ANOM, CUSUM, SPRT) are Python; most of silver and the per-BQ inputs are plain SQL.

## Decision

Lakehouse on Docker Compose, as in the team architecture:

| Layer | Component | Pinned version | Role |
|---|---|---|---|
| Object store | MinIO | `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` | S3 bucket `epl-warehouse` for Parquet data and Iceberg metadata |
| Table format | Apache Iceberg | via DuckDB `iceberg` extension | tables, snapshots, transactions on files |
| Catalog | Apache Polaris | `apache/polaris:1.9.0`, `apache/polaris-admin-tool:1.9.0` | REST catalog `epl_lakehouse`, six namespaces, RBAC, credential vending |
| Metadata DB | PostgreSQL | `postgres:17.12-alpine` | Polaris (`relational-jdbc`); Dagster runs and Superset metadata in the full stack |
| Orchestration | Dagster | `dagster`, `dagster-webserver` 1.13.30 (`dagster-postgres` 0.29.30) | one asset per table, job `epl_batch`, schedule 04:00 UTC |
| Transform | dbt | `dbt-core` 1.11.17, `dbt-duckdb` 1.11.1 | silver models, per-BQ SQL inputs, DQ tests |
| Engine | DuckDB | 2.0.1 (`iceberg`, `httpfs`, `avro`), same in every image | SQL in process; reads and writes Iceberg through Polaris |
| Methods | Python | `python:3.13.18-slim`; numpy 2.5.5, pandas 3.1.1, scipy 1.18.1 | pure functions in `pipelines/analytics/` |
| BI | Apache Superset | `apache/superset:6.1.0-py312` + `duckdb` 2.0.1 + `duckdb-engine` 0.17.0 | two dashboards, reads `gold.*`, `ops.*` as `svc_bi` |
| Runtime | Docker | Engine 29.9.3, Compose v5.7.1 | one `docker-compose.yml`, ports bound to 127.0.0.1 |

- Python packages: `requirements.txt`, `requirements-lake.txt` (exact `==` pins). Images: tags above, never `latest`.
- Access: three principals with least privilege (`infra/polaris/bootstrap.py`, `ACCESS`): `svc_ingest` appends
  `bronze`, `quarantine`, `ops`; `svc_transform` reads `bronze`, writes the later layers; `svc_bi` reads `gold`, `ops`.
  Only Polaris holds the MinIO key; each principal gets short-lived credentials per table.
- dbt does not write Iceberg: `dbt build` into a temporary DuckDB file, then the asset `silver_matches` copies each
  table into Polaris (`LakeStore.publish_build`). The `iceberg` extension has no `CREATE OR REPLACE`, which the dbt
  `table` materialization needs.
- A table is replaced in one Iceberg commit: `BEGIN; DELETE; INSERT; COMMIT`; new table or new columns:
  `DROP` + `CREATE TABLE AS`.
- Write-audit-publish: BQ assets write `gold_staging.*`, `gold_audit` checks, `promote_gold` copies to `gold.*`.
- Orchestration: Dagster assets in `orchestration/definitions.py` call the same pure functions as the CLI modules;
  one container runs `dagster dev`; the job runs assets one after another in one process.
- Hard SQL stays Python: `silver.manager_events`, DQ-201, DQ-202, the four methods.

## Why a lakehouse although the data is small

- Size alone would need a folder of Parquet files and one DuckDB file.
- The graded parts need what a folder lacks: a catalog with atomic table swaps, snapshots to audit and roll back,
  per-principal access checked by `make smoke`, lineage from `run_id` and `$snapshots`, a WAP gate in front of gold.
- Open files (Parquet + Iceberg) keep the tables readable by any Iceberg engine, unlike a warehouse format.
- The cost is setup time and RAM (measured: dagster ~550 MB, polaris ~350 MB, superset ~220 MB, minio ~200 MB,
  postgres ~40 MB), not compute.

## Alternatives

| Option | Why not now | When to choose it |
|---|---|---|
| Folder of Parquet + one DuckDB file | no catalog, snapshots or access control: the graded part | fallback when Polaris costs too much time (below) |
| Spark for the batch | data is a few MB; a JVM and slow start-up for nothing | Phase 2 streaming, or large player event data |
| dbt writing Iceberg directly | `iceberg` extension lacks `CREATE OR REPLACE` | once the extension supports it |
| Makefile calling the CLI modules | no asset graph, schedule, run history, failure view | no Docker and no Dagster: `python -m pipelines.run_local`, same order |
| SQLite for Dagster and Superset metadata | `make run` and `dagster dev` would write one run history from two processes | lite mode keeps SQLite (one process, one user) |

## Fallback

- Signs and time limits: `infra/README.md`, "Khi nào lùi".
- `make up-lite` + `make run-lite`: the same Dagster graph on Parquet in `data/` and `data/epl_local.duckdb`;
  no Polaris, MinIO; same gold numbers.
- No Docker: `pip install -r requirements.txt -r requirements-lake.txt`, then
  `EPL_MODE=lite dagster dev -m orchestration.definitions`, or only `python -m pipelines.run_local`.
- The report then states that the lakehouse part did not run.

## Consequences

- One command per step: `make up`, `make smoke`, `make run`, `make test`; expected output in `infra/README.md`.
- First `make up` downloads about 4 GB and builds two images (10-30 min); Docker needs >= 4 GB RAM and ~8 GB disk.
- Every image must carry DuckDB 2.0.1: an older DuckDB cannot read what 2.0 writes.
- Iceberg returns rows in file order, so tables written from pandas carry `_row_order` to keep the seeded methods
  identical to `run_local`.
- Tables keep snapshot history: an Iceberg maintenance step (compaction, snapshot expiry, orphan files) is needed
  as runs accumulate; bronze and quarantine are append-only and kept whole.
- Single machine: no high availability, no multi-user Superset, secrets in a local `infra/.env`.
- Upgrading any pinned version means rerunning `make smoke`, `make run`, `make test` and comparing with the
  expected numbers before changing the pin.
