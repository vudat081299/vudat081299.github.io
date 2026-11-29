# EPL starter: one entry point for the stack. Run from starter/. Details and expected output: infra/README.md.
#   make up        full stack: MinIO + Postgres + Polaris + Dagster + Superset (first time: builds two images)
#   make smoke     every service healthy + Polaris least privilege + DuckDB reads Iceberg
#   make run       one pipeline run (bronze -> silver -> DQ gate -> gold_staging -> audit -> gold), then Superset
#   make test      pytest + dbt build on samples/ (offline, no stack needed)
#   make down      stop (data kept); make clean = stop and delete all volumes
#   make up-lite   fallback without Polaris/MinIO: Dagster on Parquet + data/epl_local.duckdb; make run-lite
#   make export-bi Superset dashboards -> bi/superset/epl_dashboards.zip; make import-bi loads that file back
# ZENODO=/path/EPL.csv on run / run-lite uses a CSV you already have (SHA-256 still checked).

DC := docker compose -f infra/docker-compose.yml
JOB := dagster job execute -m orchestration.definitions -j epl_batch
ZENODO ?=

.PHONY: env build up smoke run test down clean up-lite run-lite logs zenodo export-bi import-bi

infra/.env:
	cp infra/.env.example infra/.env
	@echo "infra/.env created from .env.example (dev-only placeholders)"

env: infra/.env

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
	$(DC) --profile lite --profile tools down

clean: env
	$(DC) --profile lite --profile tools down -v

up-lite: env
	$(DC) --profile lite up -d --wait dagster-lite
	@echo "Dagster (lite: Parquet + data/epl_local.duckdb) http://127.0.0.1:3000"

run-lite: env zenodo
	$(DC) --profile lite exec $(if $(ZENODO),-e EPL_ZENODO_FILE=data/import/EPL.csv) dagster-lite $(JOB)

export-bi: env
	mkdir -p bi/superset
	$(DC) run --rm -T superset-init --export > bi/superset/epl_dashboards.zip

import-bi: env
	$(DC) run --rm -T superset-init --import < bi/superset/epl_dashboards.zip

logs: env
	$(DC) logs --tail 50
