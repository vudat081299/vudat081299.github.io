-- DQ-012: match_seq runs 1, 2, 3, ... within (season_id, sprt_mode) and never goes back in match_date
-- (not_null(match_seq, cum_llr, sprt_decision) is in models/gold/schema.yml)
{{ config(severity='error', meta={'dq_id': 'DQ-012'}) }}

WITH seq AS (
    SELECT
        season_id,
        sprt_mode,
        match_id,
        match_seq,
        match_date,
        LAG(match_seq) OVER w AS prev_seq,
        LAG(match_date) OVER w AS prev_date
    FROM {{ ref('bq4_home_advantage_sprt') }}
    WINDOW w AS (PARTITION BY season_id, sprt_mode ORDER BY match_seq)
)
SELECT *
FROM seq
WHERE match_seq <> COALESCE(prev_seq, 0) + 1
   OR match_date < prev_date
