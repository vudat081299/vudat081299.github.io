-- DQ-009: fact_team_season_summary is unique on (season_id, team_id) with 20 clubs per season
{{ config(severity='error', meta={'dq_id': 'DQ-009'}) }}

WITH tss AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_team_season_summary') }}),
     seasons AS (SELECT COUNT(*) AS cnt FROM {{ ref('dim_season') }})
SELECT 'count' AS failure, NULL AS season_id, NULL AS team_id, tss.cnt AS rows_found
FROM tss, seasons
WHERE tss.cnt <> 20 * seasons.cnt
UNION ALL
SELECT 'duplicate', season_id, team_id, COUNT(*)
FROM {{ ref('fact_team_season_summary') }}
GROUP BY season_id, team_id
HAVING COUNT(*) > 1
