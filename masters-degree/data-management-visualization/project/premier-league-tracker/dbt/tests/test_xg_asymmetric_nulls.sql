-- DQ-006: warn on asymmetric xG nulls (known 1 row in Zenodo DS-01)
{{ config(severity='warn', meta={'dq_id': 'DQ-006'}) }}

SELECT *
FROM {{ ref('fact_match') }}
WHERE (xg_home IS NULL) <> (xg_away IS NULL)
