-- DQ-003 (hard invariants) & DQ-004: non-negative goals/attendance, distinct teams, and goal/result consistency
SELECT *
FROM {{ ref('fact_match') }}
WHERE home_goals < 0
   OR away_goals < 0
   OR attendance < 0
   OR home_team_id = away_team_id
   OR NOT (
       (result = 'H' AND home_goals > away_goals)
       OR (result = 'D' AND home_goals = away_goals)
       OR (result = 'A' AND home_goals < away_goals)
   )
