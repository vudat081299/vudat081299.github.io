ARG PYTHON_IMAGE=python:3.12-slim
FROM ${PYTHON_IMAGE}

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DAGSTER_HOME=/opt/dagster/dagster_home

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates postgresql-client \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    duckdb==2.0.1 \
    pyiceberg==0.12.0 \
    pyarrow==26.0.1 \
    boto3==1.44.15 \
    jsonschema==4.23.0 \
    beautifulsoup4==4.15.0 \
    lxml==6.2.1 \
    pandas==3.1.2 \
    dbt-core==1.9.4 \
    dbt-duckdb==1.11.1 \
    dagster==1.13.31 \
    dagster-webserver==1.13.31 \
    dagster-postgres==0.29.31 \
    dagster-dbt==0.29.31 \
    pytest==8.3.5

RUN python3 -c "import duckdb; c = duckdb.connect(); c.execute('INSTALL httpfs; INSTALL avro; INSTALL iceberg; LOAD httpfs; LOAD avro; LOAD iceberg;')"

RUN mkdir -p /opt/dagster/dagster_home
COPY infra/dagster/dagster.yaml /opt/dagster/dagster_home/dagster.yaml
COPY infra/dagster/workspace.yaml /opt/dagster/dagster_home/workspace.yaml

EXPOSE 3000
