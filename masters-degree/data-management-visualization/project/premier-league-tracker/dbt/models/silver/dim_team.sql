WITH team_rows AS (
    SELECT
        home_team_id AS team_id,
        home_team_raw AS team_name_canonical,
        COALESCE(NULLIF(home_city, ''), 'Unknown') AS city,
        COALESCE(NULLIF(home_region, ''), 'Unknown') AS region,
        match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}
    UNION ALL
    SELECT
        away_team_id AS team_id,
        away_team_raw AS team_name_canonical,
        COALESCE(NULLIF(away_city, ''), 'Unknown') AS city,
        COALESCE(NULLIF(away_region, ''), 'Unknown') AS region,
        match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}
)
SELECT
    team_id,
    team_name_canonical,
    city,
    region
FROM team_rows
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY team_id
    ORDER BY match_date DESC
) = 1
