COMPOSE := docker compose --env-file .env -f infra/docker-compose.yml
COMPOSE_STREAM := $(COMPOSE) -f infra/docker-compose.streaming.yml

.PHONY: help validate-infra start up up-streaming down ps logs init-polaris backup-catalog fetch-data ingest-bronze transform dbt-parse test-ingestion test-transform test-analytics test-bi test-all

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

validate-infra: ## Validate Compose config and infra scripts (no containers started)
	@docker compose --env-file .env.example -f infra/docker-compose.yml config -q
	@docker compose --env-file .env.example -f infra/docker-compose.yml -f infra/docker-compose.streaming.yml --profile streaming config -q
	@sh -n infra/postgres/init-dbs.sh infra/minio/init.sh infra/superset/init_superset.sh infra/scripts/boot.sh
	@python3 -m py_compile infra/polaris/init_polaris.py infra/superset/superset_config.py pipelines/dagster/definitions.py
	@echo "infra validation OK"

start: ## One-line bring-up: stack + data pipeline + dashboard URL (skips pipeline when gold is already promoted)
	@sh infra/scripts/boot.sh

fetch-data: ## Download DS-01..DS-06, DS-08 into gitignored data/raw/ (WIKI_USER_AGENT from env or .env)
	@set -a; [ -f .env ] && . ./.env; set +a; python3 pipelines/ingestion/fetch_data.py

ingest-bronze: ## Validate and load DS-01..DS-06, DS-08 from data/raw/ into Polaris Bronze
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pipelines.ingestion.run_all

transform: ## Run dbt Silver + Gold Staging, Python CUSUM, WAP gate, and promote Gold
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pipelines.transform.run_dbt

dbt-parse: ## Validate dbt project syntax and DAG
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pipelines.transform.run_dbt parse

test-ingestion: ## Run Bronze ingestion & quarantine unit/integration tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests/ingestion

test-transform: ## Run Silver/Gold dbt idempotency & schema tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests/transform

test-analytics: ## Run BQ-3 CUSUM unit & anti-leakage tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests/analytics

test-bi: ## Run Polaris svc_bi RBAC & Gold serving smoke tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests/bi

test-all: ## Run all unit & integration tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests

up: ## Start Phase 1 Lakehouse stack (MinIO, Postgres, Polaris, Dagster, Superset)
	@$(COMPOSE) up -d --build

up-streaming: ## Start Phase 1 + Phase 2 Kafka streaming overlay
	@$(COMPOSE_STREAM) --profile streaming up -d --build

down: ## Stop Lakehouse stack (preserve volumes)
	@$(COMPOSE) down

ps: ## Show stack service status
	@$(COMPOSE) ps

logs: ## Tail stack logs
	@$(COMPOSE) logs -f --tail=100

init-polaris: ## Re-run idempotent Polaris catalog & RBAC bootstrap
	@$(COMPOSE) run --rm polaris-init

backup-catalog: ## Dump polaris_db and superset_db to infra/.runtime/backups/
	@mkdir -p infra/.runtime/backups
	@$(COMPOSE) exec -T postgres sh -c 'pg_dump -U "$$POSTGRES_USER" polaris_db' > infra/.runtime/backups/polaris_db_$$(date -u +%Y%m%dT%H%M%SZ).sql
	@$(COMPOSE) exec -T postgres sh -c 'pg_dump -U "$$POSTGRES_USER" superset_db' > infra/.runtime/backups/superset_db_$$(date -u +%Y%m%dT%H%M%SZ).sql
	@echo "catalog & superset backups written to infra/.runtime/backups/"
