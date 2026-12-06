-- DQ-005: pre-2018-19 xG must remain strictly NULL (never imputed)
SELECT *
FROM {{ ref('fact_match') }}
WHERE season_id < '2018-19'
  AND (xg_home IS NOT NULL OR xg_away IS NOT NULL)
