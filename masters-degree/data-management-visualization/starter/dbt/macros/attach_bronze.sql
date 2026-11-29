{#
  Puts bronze.zenodo_matches_raw into the DuckDB session, from where the target keeps it:
    ci   samples/zenodo_mini.csv + the provenance columns load_bronze() adds (self-made rows only)
    lite data/bronze/zenodo_matches_raw.parquet (pipelines.run_local or the lite Dagster run)
    dev  Iceberg table bronze.zenodo_matches_raw through Polaris, logged in as svc_transform
         (read-only on bronze: Polaris vends read-only S3 credentials for it).
#}
{% macro attach_bronze() %}
  {% set sql %}
    create schema if not exists bronze;
    {% if target.name == 'ci' %}
      create or replace view bronze.zenodo_matches_raw as
      select *, 'DS-01' as _source_id, cast(current_timestamp as varchar) as _ingested_at, 'ci' as _run_id,
             'zenodo-22055597-v1.1.0' as _schema_version, row_number() over () - 1 as _row_in_file
      from read_csv('samples/zenodo_mini.csv', header = true, types = {'Season': 'VARCHAR'});
    {% elif target.name == 'lite' %}
      create or replace view bronze.zenodo_matches_raw as
      select * from read_parquet('data/bronze/zenodo_matches_raw.parquet');
    {% else %}
      create or replace secret polaris_svc_transform (
        type iceberg,
        client_id '{{ env_var("POLARIS_CLIENT_ID") }}',
        client_secret '{{ env_var("POLARIS_CLIENT_SECRET") }}',
        oauth2_server_uri '{{ env_var("POLARIS_URI") }}/v1/oauth/tokens',
        oauth2_scope 'PRINCIPAL_ROLE:ALL');
      attach if not exists '{{ env_var("POLARIS_CATALOG", "epl_lakehouse") }}' as lake (
        type iceberg, secret polaris_svc_transform, endpoint '{{ env_var("POLARIS_URI") }}');
      create or replace view bronze.zenodo_matches_raw as select * from lake.bronze.zenodo_matches_raw;
    {% endif %}
  {% endset %}
  {% do run_query(sql) %}
{% endmacro %}
