-- DQ-003 (hard invariants): non-negative goals/attendance, distinct teams
{{ config(severity='error', meta={'dq_id': 'DQ-003'}) }}

SELECT *
FROM {{ ref('fact_match') }}
WHERE home_goals < 0
   OR away_goals < 0
   OR attendance < 0
   OR home_team_id = away_team_id
