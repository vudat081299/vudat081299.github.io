# EPL starter: one entry point for the stack. Run from starter/. Details and expected output: infra/README.md.
#   make up        full stack: MinIO + Postgres + Polaris + Dagster + Superset (first time: builds two images)
#   make build     rebuild both images (after a change to requirements*.txt or a Dockerfile)
#   make smoke     every service healthy + Polaris least privilege + DuckDB reads Iceberg
#   make run       one pipeline run (bronze -> silver -> DQ gate -> gold_staging -> audit -> gold -> Iceberg
#                  maintenance), then Superset
#   make parity    run_local on the same raw files, then every gold.* table (read as svc_bi) = the local result
#   make test      pytest + dbt build on samples/ (offline, no stack needed)
#   make down      stop (data kept); make clean = stop and delete all volumes
#   make up-lite   fallback without Polaris/MinIO: Dagster on Parquet + data/epl_local.duckdb, and Superset
#                  reading that file read-only; make run-lite
#   make export-bi Superset dashboards -> bi/superset/epl_dashboards.zip; make import-bi loads that file back
# Phase 2, optional (profile streaming; the batch never needs it):
#   make up-stream     the stack + Kafka (KRaft) + the Spark streaming job (first time: builds epl-stream:dev)
#   make replay SEASON=2020-21 [PACE=0.2] [BAD=3]   one season, date by date, into epl.match.events.v1
#   make smoke-stream  topics, DLQ, lag 0; svc_stream least privilege; bronze/gold counts, no double count
#   make down-stream   stop Kafka and Spark only (topics and checkpoint kept); make down stops everything
# ZENODO=/path/EPL.csv on run / run-lite uses a CSV you already have (SHA-256 still checked).

DC := docker compose -f infra/docker-compose.yml
STREAM := $(DC) --profile streaming
SEASON ?= 2020-21
PACE ?= 0.2
BAD ?= 0
JOB := dagster job execute -m orchestration.definitions -j epl_batch
ZENODO ?=

.PHONY: env build up smoke run parity test down clean up-lite run-lite logs zenodo export-bi import-bi \
        up-stream replay smoke-stream down-stream

infra/.env:
	cp infra/.env.example infra/.env
	@echo "infra/.env created from .env.example (dev-only placeholders)"

# An infra/.env made from an older .env.example gets the keys it lacks (values from .env.example).
env: infra/.env
	@for k in $$(sed -n 's/^\([A-Z_][A-Z0-9_]*\)=.*/\1/p' infra/.env.example); do \
	  grep -q "^$$k=" infra/.env || { grep "^$$k=" infra/.env.example >> infra/.env; echo "infra/.env: added $$k"; }; \
	done

build: env
	$(DC) build

up: env
	$(DC) up -d --wait postgres minio polaris dagster superset
	$(DC) ps --format 'table {{.Service}}\t{{.Status}}'
	@echo "Dagster http://127.0.0.1:3000 · Superset http://127.0.0.1:8088 · MinIO console http://127.0.0.1:9001"

smoke: env
	$(DC) ps --format 'table {{.Service}}\t{{.Status}}'
	$(DC) run --rm tools python infra/smoke.py

# Copies the CSV into data/import/ (gitignored) so the containers can see it.
zenodo:
ifneq ($(ZENODO),)
	mkdir -p data/import && cp "$(ZENODO)" data/import/EPL.csv
endif

run: env zenodo
	$(DC) exec $(if $(ZENODO),-e EPL_ZENODO_FILE=data/import/EPL.csv) dagster $(JOB)
	$(DC) run --rm superset-init

test: env
	$(DC) run --rm --no-deps -e DBT_TARGET_PATH=/tmp/dbt/target -e DBT_LOG_PATH=/tmp/dbt/logs tools \
	  sh -c "python -m pytest && dbt build --project-dir dbt --profiles-dir dbt --target ci"

down: env
	$(DC) --profile lite --profile tools --profile streaming down

clean: env
	$(DC) --profile lite --profile tools --profile streaming down -v

up-lite: env
	$(DC) --profile lite up -d --wait dagster-lite superset-lite
	@echo "Dagster (lite: Parquet + data/epl_local.duckdb) http://127.0.0.1:3000 · Superset (lite) http://127.0.0.1:8088"

run-lite: env zenodo
	$(DC) --profile lite exec $(if $(ZENODO),-e EPL_ZENODO_FILE=data/import/EPL.csv) dagster-lite $(JOB)
	$(DC) --profile lite run --rm superset-lite-init

# run_local --offline reads the raw CSV and the Wikipedia cache that `make run` left in data/, so both sides
# start from the same bytes; then infra/parity.py compares every gold.* table with data/gold/*.parquet.
parity: env
	$(DC) run --rm tools sh -c "python -m pipelines.run_local --offline > /tmp/run_local.log && python infra/parity.py"

export-bi: env
	mkdir -p bi/superset
	$(DC) run --rm -T superset-init --export > bi/superset/epl_dashboards.zip

import-bi: env
	$(DC) run --rm -T superset-init --import < bi/superset/epl_dashboards.zip

# ---------------------------------------------------------------- Phase 2: streaming (infra/README.md, "Luồng")
up-stream: up
	$(STREAM) up -d --wait kafka stream
	$(STREAM) ps --format 'table {{.Service}}\t{{.Status}}'
	@echo "Spark UI http://127.0.0.1:4040 · next: make replay SEASON=2020-21"

replay: env
	$(STREAM) run --rm replay python3 -m pipelines.streaming.replay --season $(SEASON) --pace $(PACE) --bad $(BAD)

smoke-stream: env
	$(STREAM) run --rm replay python3 -m pipelines.streaming.status
	$(DC) run --rm tools python infra/smoke_stream.py

down-stream: env
	$(STREAM) stop stream kafka

logs: env
	$(DC) logs --tail 50
