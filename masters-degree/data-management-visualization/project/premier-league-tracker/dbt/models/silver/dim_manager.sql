WITH mgrs AS (
    SELECT home_manager_id AS manager_id, home_manager_raw AS manager_name_canonical, match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}
    WHERE home_manager_raw IS NOT NULL
    UNION ALL
    SELECT away_manager_id AS manager_id, away_manager_raw AS manager_name_canonical, match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}
    WHERE away_manager_raw IS NOT NULL
)
SELECT
    manager_id,
    manager_name_canonical
FROM mgrs
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY manager_id
    ORDER BY match_date DESC
) = 1
