{% materialization iceberg_table, adapter='duckdb' %}
  {%- set target_relation = this -%}
  {%- if target.name != 'dev' -%}
    {%- do adapter.create_schema(target_relation) -%}
  {%- endif -%}

  {{ run_hooks(pre_hooks, inside_transaction=False) }}

  {%- call statement('drop_existing') -%}
    DROP TABLE IF EXISTS {{ target_relation }};
  {%- endcall -%}
  {% do adapter.commit() %}

  {%- call statement('main') -%}
    CREATE TABLE {{ target_relation }} AS (
      {{ sql }}
    );
  {%- endcall -%}

  {{ run_hooks(post_hooks, inside_transaction=False) }}

  {% do adapter.commit() %}

  {{ return({'relations': [target_relation]}) }}
{% endmaterialization %}
