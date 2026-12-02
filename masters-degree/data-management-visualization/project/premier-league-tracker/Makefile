COMPOSE := docker compose --env-file .env -f infra/docker-compose.yml
COMPOSE_STREAM := $(COMPOSE) -f infra/docker-compose.streaming.yml

.PHONY: help validate-infra up up-streaming down ps logs init-polaris backup-catalog fetch-data ingest-bronze test-ingestion

help: ## List available targets
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-16s %s\n", $$1, $$2}'

validate-infra: ## Validate Compose config and infra scripts (no containers started)
	@docker compose --env-file .env.example -f infra/docker-compose.yml config -q
	@docker compose --env-file .env.example -f infra/docker-compose.yml -f infra/docker-compose.streaming.yml --profile streaming config -q
	@sh -n infra/postgres/init-dbs.sh infra/minio/init.sh infra/superset/init_superset.sh
	@python3 -m py_compile infra/polaris/init_polaris.py infra/superset/superset_config.py pipelines/dagster/definitions.py
	@echo "infra validation OK"

fetch-data: ## Download DS-01..DS-06 batch sources into gitignored data/raw/
	@python3 pipelines/ingestion/fetch_data.py

ingest-bronze: ## Validate and load DS-01..DS-06 from data/raw/ into Polaris Bronze
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pipelines.ingestion.run_all

test-ingestion: ## Run Bronze ingestion & quarantine unit/integration tests
	@$(COMPOSE) --profile cli run --rm --no-deps pipeline python3 -m pytest -q /app/tests/ingestion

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
