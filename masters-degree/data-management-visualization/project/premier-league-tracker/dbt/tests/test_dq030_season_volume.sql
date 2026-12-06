-- DQ-030: 380 matches per season and 19 home + 19 away matches per club-season
{{ config(severity='error', meta={'dq_id': 'DQ-030'}) }}

SELECT 'season' AS grain, season_id, NULL AS team_id, COUNT(*) AS matches
FROM {{ ref('fact_match') }}
GROUP BY season_id
HAVING COUNT(*) <> 380
UNION ALL
SELECT 'home', season_id, home_team_id, COUNT(*)
FROM {{ ref('fact_match') }}
GROUP BY season_id, home_team_id
HAVING COUNT(*) <> 19
UNION ALL
SELECT 'away', season_id, away_team_id, COUNT(*)
FROM {{ ref('fact_match') }}
GROUP BY season_id, away_team_id
HAVING COUNT(*) <> 19
