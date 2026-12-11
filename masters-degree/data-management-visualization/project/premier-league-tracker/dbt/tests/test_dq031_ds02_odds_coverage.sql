-- DQ-031: On full-season builds, every silver.fact_match row must have a matching DS-02 odds row in silver.fact_match_odds.
{{ config(severity='error', meta={'dq_id': 'DQ-031'}) }}
SELECT
    fm.match_id,
    fm.season_id
FROM {{ ref('fact_match') }} fm
LEFT JOIN {{ ref('fact_match_odds') }} o
    ON fm.match_id = o.match_id
WHERE o.match_id IS NULL
