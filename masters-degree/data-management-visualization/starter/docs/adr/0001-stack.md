# ADR 0001 · Phase 1 stack

- Status: accepted.
- Scope: the batch pipeline of Phase 1 on one machine; Phase 2 (optional streaming) in its own section at the end.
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

## Phase 2: streaming (optional)

- Status: accepted, optional. Built and run in `infra/` (`infra/README.md`, "Luồng (Phase 2, tuỳ chọn)", "Luồng: quyết định").
- Compose profile `streaming`; off by default. With it off nothing of Phase 2 runs and `make run` gives the same numbers.

| Layer | Component | Pinned version | Role |
|---|---|---|---|
| Log | Apache Kafka, KRaft, one node | `apache/kafka:4.1.1` | topics `epl.match.events.v1` (key `match_id`) and `epl.dlq.v1` |
| Stream engine | Spark Structured Streaming, `local[2]` | `spark:4.1.4-scala2.13-java21-python3-ubuntu` | one job: contract check, bronze append, gold MERGE |
| Table format + catalog client | Iceberg Spark runtime + AWS bundle | 1.12.0 (jars baked into `epl-stream:dev`, SHA-1 checked) | REST catalog = the same Polaris, vended credentials |
| Kafka source | `spark-sql-kafka-0-10_2.13` | 4.1.4 (+ `kafka-clients` 3.9.1, `commons-pool2` 2.12.1) | offsets in the Spark checkpoint |
| Producer | Python `confluent-kafka` | 2.16.1 | `replay.py`: one season, date by date, idempotent producer |

- Same catalog, own principal: `svc_stream` has table grants on `bronze.match_events` and `gold.match_live` only; the
  tables are created by the bootstrap as root, so it cannot create, list or drop anything.
- Exactly once into bronze: checkpoint offsets + an Iceberg snapshot property per micro-batch, checked before each append.
- Gold idempotent: recomputed per season from bronze (newest event per match), then `MERGE` on (`season_id`, `team`).
- Lambda seam: batch and stream share the catalog and the `match_id` convention; they never read each other's tables.
- No live source exists: a replay of the landed Zenodo file stands in for it (the report says so).

| Option | Why not now | When to choose it |
|---|---|---|
| Python consumer writing through DuckDB | no JVM (~950 MB less), but offsets, exactly-once and MERGE by hand | a laptop without ~1.5 GB free for Docker |
| Flink | one more system to run | a real feed and sub-second latency |
| `ops.stream_metrics` table | a third grant for `svc_stream` | a Superset panel on the stream |

- Cost: ~1.3 GB RAM more (stream ~950 MB while a season streams, kafka ~340 MB), ~3 GB disk for two images.
- Consequences: two more tables in the catalog that Dagster's `iceberg_maintenance` and `make parity` skip; the Spark
  job expires `gold.match_live` snapshots itself; `bronze.match_events` grows one file per micro-batch and is never
  compacted (append-only lineage, as the batch bronze).
