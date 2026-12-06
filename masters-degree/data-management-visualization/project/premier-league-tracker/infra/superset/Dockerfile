ARG SUPERSET_IMAGE=apache/superset:4.1.4-py311
FROM ${SUPERSET_IMAGE}

USER root
RUN pip install --no-cache-dir \
    duckdb==2.0.1 \
    duckdb-engine==0.17.0 \
    psycopg2-binary==2.9.10

COPY infra/superset/superset_config.py /app/pythonpath/superset_config.py
COPY infra/superset/init_superset.sh /app/init_superset.sh
RUN chmod +x /app/init_superset.sh

USER superset
RUN python3 -c "import duckdb; c = duckdb.connect(); c.execute('INSTALL httpfs; INSTALL avro; INSTALL iceberg; LOAD httpfs; LOAD avro; LOAD iceberg;')"
ENTRYPOINT ["/app/init_superset.sh"]
