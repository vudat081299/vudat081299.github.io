SELECT DISTINCT
    season_id,
    CAST(SUBSTR(season_id, 1, 4) AS INTEGER) AS start_year,
    (season_id >= '2018-19') AS has_xg_era,
    (season_id >= '2019-20') AS has_var_era,
    (season_id IN ('2019-20', '2020-21')) AS is_covid_season,
    CASE
        WHEN season_id < '2018-19' THEN 'pre_xg'
        WHEN season_id = '2018-19' THEN 'xg_pre_var'
        WHEN season_id = '2019-20' THEN 'var_covid_restart'
        WHEN season_id = '2020-21' THEN 'covid_season'
        ELSE 'post_covid_var'
    END AS era_label
FROM {{ ref('stg_zenodo_epl_matches') }}
ORDER BY season_id
