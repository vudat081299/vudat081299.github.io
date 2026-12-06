-- DQ-026: is_closed_doors follows crowd_regime (match date windows), never attendance
{{ config(severity='error', meta={'dq_id': 'DQ-026'}) }}

SELECT match_id, match_date, crowd_regime, is_closed_doors
FROM {{ ref('fact_match') }}
WHERE is_closed_doors IS DISTINCT FROM (crowd_regime = 'closed_doors')
