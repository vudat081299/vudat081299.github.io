# Superset + DuckDB 2.0.1 (same version as the pipeline: an older DuckDB cannot read what 2.0 writes).
# The default 6.1.0 tag runs Python 3.10, which DuckDB 2.0 no longer supports, so take the py312 build.
# psycopg2: Superset's own metadata lives in Postgres (superset_config.py); the image ships no Postgres driver.
FROM apache/superset:6.1.0-py312

USER root
# Behind a proxy that re-signs TLS: docker build --secret id=ca,src=<proxy-ca.crt> (infra/README.md, lỗi 3).
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi; \
    uv pip install --python /app/.venv/bin/python --no-cache duckdb==2.0.1 duckdb-engine==0.17.0 requests==2.34.2 \
      psycopg2-binary==2.9.13
RUN --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca CURL_CA_BUNDLE=/run/secrets/ca; fi; \
    mkdir -p /app/duckdb_extensions && /app/.venv/bin/python -c "import duckdb; c = duckdb.connect(config={'extension_directory': '/app/duckdb_extensions'}); [c.execute(f'INSTALL {e}') for e in ('iceberg', 'httpfs', 'avro')]" \
    && chown -R superset /app/duckdb_extensions

COPY superset_config.py /app/pythonpath/superset_config.py
COPY register.py entrypoint.sh /app/epl/
USER superset
CMD ["/bin/sh", "/app/epl/entrypoint.sh"]
