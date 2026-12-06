{% macro slugify(expr) -%}
  TRIM(LOWER(REGEXP_REPLACE(TRIM(COALESCE({{ expr }}, 'unknown')), '[^a-zA-Z0-9]+', '_', 'g')), '_')
{%- endmacro %}

{% macro normalize_referee_name(expr) -%}
  TRIM(REGEXP_REPLACE(TRIM(COALESCE({{ expr }}, 'Unknown')), '\s+', ' ', 'g'))
{%- endmacro %}

{% macro manager_slug(expr) -%}
  TRIM(LOWER(REGEXP_REPLACE(STRIP_ACCENTS(REGEXP_REPLACE({{ expr }}, '\(.*?\)', '', 'g')), '[^a-zA-Z0-9]+', '_', 'g')), '_')
{%- endmacro %}

{% macro manager_name(expr) -%}
  TRIM(REGEXP_REPLACE(REGEXP_REPLACE({{ expr }}, '\(.*?\)', '', 'g'), '\s+', ' ', 'g'))
{%- endmacro %}
