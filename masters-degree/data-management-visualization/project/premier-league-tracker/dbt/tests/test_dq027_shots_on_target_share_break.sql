-- DQ-027: season share of shots on target moves by more than 0.10 from the previous season (series break, 1 known: 2013-14)
{{ config(severity='warn', meta={'dq_id': 'DQ-027'}) }}

WITH share AS (
    SELECT
        season_id,
        SUM(home_shots_on_target + away_shots_on_target)::DOUBLE / SUM(home_shots + away_shots) AS sot_share
    FROM {{ ref('fact_match') }}
    GROUP BY season_id
),
diffs AS (
    SELECT season_id, sot_share, sot_share - LAG(sot_share) OVER (ORDER BY season_id) AS share_change
    FROM share
)
SELECT *
FROM diffs
WHERE ABS(share_change) > 0.10
