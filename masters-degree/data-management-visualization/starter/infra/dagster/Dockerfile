# One image for Dagster, dbt, the Polaris bootstrap and the smoke test. Build context = starter/.
# The starter folder is bind-mounted at /opt/starter at run time, so code edits need no rebuild.
FROM python:3.13.18-slim

ENV PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1 PYTHONPATH=/opt/starter
COPY requirements.txt requirements-lake.txt /tmp/req/
# Behind a proxy that re-signs TLS: docker build --secret id=ca,src=<proxy-ca.crt> ... (infra/README.md, lỗi 3).
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip install -r /tmp/req/requirements.txt -r /tmp/req/requirements-lake.txt

# DuckDB downloads extensions on first use; bake them in so a run needs no internet.
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca CURL_CA_BUNDLE=/run/secrets/ca; fi; \
    python -c "import duckdb; c = duckdb.connect(); [c.execute(f'INSTALL {e}') for e in ('iceberg', 'httpfs', 'avro')]"

RUN mkdir -p /opt/dagster_home && printf 'telemetry:\n  enabled: false\n' > /opt/dagster_home/dagster.yaml
WORKDIR /opt/starter
