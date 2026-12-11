#!/usr/bin/env sh
# One-line bring-up for the EPL lakehouse stack.
#
# Starts every service, waits for Superset health, ensures the Bronze -> Gold
# pipeline has produced the serving marts, verifies the dashboard has rows,
# and prints the dashboard URL. The data steps (ingest + transform) are
# skipped when gold.bq1_match_outliers is already promoted, so re-running
# this on a warm stack takes seconds.
#
# Usage: make start   (or: sh infra/scripts/boot.sh)
set -eu

cd "$(dirname "$0")/../.."

if [ ! -f .env ]; then
    echo "ERROR: .env not found - run 'cp .env.example .env' and set passwords first" >&2
    exit 1
fi

COMPOSE="docker compose --env-file .env -f infra/docker-compose.yml"
SUPERSET_PORT="$(grep -E '^SUPERSET_PORT=' .env | cut -d= -f2 || true)"
SUPERSET_PORT="${SUPERSET_PORT:-8088}"
DASH_URL="http://127.0.0.1:${SUPERSET_PORT}/superset/dashboard/bq1-match-outliers/"

PROBE="
from pipelines.common.iceberg import connect_polaris, table_exists
con = connect_polaris('svc_bi', alias='lake')
print('OK' if table_exists(con, 'gold', 'bq1_match_outliers') else 'NEED_PIPELINE')
"

step() { printf '\n=== %s ===\n' "$1"; }

step "Starting stack"
$COMPOSE up -d --build

step "Waiting for Superset health"
i=0
while ! curl -sf "http://127.0.0.1:${SUPERSET_PORT}/health" >/dev/null 2>&1; do
    i=$((i + 1))
    if [ "$i" -gt 60 ]; then
        echo "ERROR: Superset did not become healthy after 5 minutes" >&2
        exit 1
    fi
    sleep 5
done
echo "Superset healthy on port ${SUPERSET_PORT}"

step "Checking gold serving marts (as svc_bi)"
state=UNREACHABLE
i=0
while [ "$i" -lt 12 ]; do
    if out="$($COMPOSE --profile cli run --rm --no-deps pipeline python3 -c "$PROBE" 2>/dev/null)"; then
        state="$(printf '%s' "$out" | tail -n 1)"
        break
    fi
    i=$((i + 1))
    echo "Polaris catalog not reachable yet (attempt ${i}/12), retrying in 5s..."
    sleep 5
done
case "$state" in
    OK)            echo "gold.bq1_match_outliers already promoted - skipping pipeline" ;;
    NEED_PIPELINE) echo "gold marts missing - running the data pipeline" ;;
    *)             echo "ERROR: Polaris catalog never became reachable" >&2; exit 1 ;;
esac

if [ "$state" = "NEED_PIPELINE" ]; then
    if [ ! -f data/raw/manifest.json ]; then
        step "Fetching raw data (DS-01..DS-08)"
        set -a
        . ./.env
        set +a
        python3 pipelines/ingestion/fetch_data.py
    fi
    step "Ingesting Bronze"
    $COMPOSE --profile cli run --rm --no-deps pipeline python3 -m pipelines.ingestion.run_all
    step "Transforming (dbt Silver + Gold, CUSUM, WAP gate, promote)"
    $COMPOSE --profile cli run --rm --no-deps pipeline python3 -m pipelines.transform.run_dbt
fi

step "Verifying dashboard data"
$COMPOSE --profile cli run --rm --no-deps pipeline python3 -c "
from pipelines.common.iceberg import connect_polaris
con = connect_polaris('svc_bi', alias='lake')
n = con.execute('SELECT COUNT(*) FROM lake.gold.bq1_match_outliers').fetchone()[0]
m = con.execute(\"SELECT COUNT(*) FROM lake.gold.dataset_meta WHERE table_name = 'gold.bq1_match_outliers'\").fetchone()[0]
print(f'gold.bq1_match_outliers rows={n} freshness_rows={m}')
assert n > 0, 'gold.bq1_match_outliers promoted but empty'
"

step "Ready"
echo "Dashboard: ${DASH_URL}"
