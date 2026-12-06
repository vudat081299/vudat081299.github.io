-- DQ-004: result agrees with the full-time goals
{{ config(severity='error', meta={'dq_id': 'DQ-004'}) }}

SELECT *
FROM {{ ref('fact_match') }}
WHERE NOT (
    (result = 'H' AND home_goals > away_goals)
    OR (result = 'D' AND home_goals = away_goals)
    OR (result = 'A' AND home_goals < away_goals)
)
