-- One row per team per match, from staging; the tenure assignment reads this, never fact_match / fact_team_match
SELECT match_id, home_team_id AS team_id, season_id, match_date, kickoff_ts
FROM {{ ref('stg_zenodo_epl_matches') }}
UNION ALL
SELECT match_id, away_team_id AS team_id, season_id, match_date, kickoff_ts
FROM {{ ref('stg_zenodo_epl_matches') }}
