-- DQ-008: fact_team_match has two rows per fact_match row and is unique on (match_id, team_id)
{{ config(severity='error', meta={'dq_id': 'DQ-008'}) }}

WITH fm AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_match') }}),
     ftm AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_team_match') }})
SELECT 'count' AS failure, NULL AS match_id, NULL AS team_id, ftm.cnt AS rows_found
FROM fm, ftm
WHERE ftm.cnt <> 2 * fm.cnt
UNION ALL
SELECT 'duplicate', match_id, team_id, COUNT(*)
FROM {{ ref('fact_team_match') }}
GROUP BY match_id, team_id
HAVING COUNT(*) > 1
