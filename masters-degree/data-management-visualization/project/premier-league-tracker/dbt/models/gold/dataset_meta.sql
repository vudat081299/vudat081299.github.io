-- gold.bq3_team_cusum is built in Python after dbt: pipelines/analytics/bq3_cusum.py adds its row here
WITH match_stats AS (
    SELECT
        COUNT(*) AS match_count,
        COUNT(DISTINCT season_id) AS season_count,
        MIN(season_id) AS min_season,
        MAX(season_id) AS max_season,
        100.0 * COUNT(xg_home) / NULLIF(COUNT(*), 0) AS xg_non_null_pct
    FROM {{ ref('fact_match') }}
),
table_counts AS (
    SELECT 'gold.bq1_match_outliers' AS table_name, COUNT(*) AS row_count FROM {{ ref('bq1_match_outliers') }}
    UNION ALL
    SELECT 'gold.bq2_referee_anom' AS table_name, COUNT(*) AS row_count FROM {{ ref('bq2_referee_anom') }}
    UNION ALL
    SELECT 'gold.bq4_home_advantage_sprt' AS table_name, COUNT(*) AS row_count FROM {{ ref('bq4_home_advantage_sprt') }}
)
SELECT
    tc.table_name,
    CURRENT_TIMESTAMP AS last_updated_ts,
    tc.row_count,
    CONCAT(ms.min_season, ' .. ', ms.max_season, ' (', CAST(ms.season_count AS VARCHAR), ' seasons)') AS seasons_covered,
    ROUND(ms.xg_non_null_pct, 2) AS xg_non_null_pct,
    CONCAT_WS(
        '; ',
        'DQI-008: xG is not usable in any season, BQ-1 scores use no xG (xg_non_null_pct is raw coverage only)',
        'DQI-007: manager tenures come from DS-08 Wikipedia, break vs manager change is an observation only (L-01)',
        'DQI-013: closed doors from dated crowd windows, not attendance; 2020-21 limited-crowd matches are their own group'
    ) AS active_caveats
FROM table_counts tc
CROSS JOIN match_stats ms
