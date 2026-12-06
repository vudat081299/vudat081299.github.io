-- DQ-003 (soft upstream quirk): warn when raw source reports shots_on_target > shots (3 known rows in Zenodo DS-01)
{{ config(severity='warn') }}

SELECT match_id, home_shots, home_shots_on_target, away_shots, away_shots_on_target
FROM {{ ref('fact_match') }}
WHERE home_shots_on_target > home_shots
   OR away_shots_on_target > away_shots
