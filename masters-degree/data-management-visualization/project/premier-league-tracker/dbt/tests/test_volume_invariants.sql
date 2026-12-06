-- DQ-008 & DQ-010: structural volume invariants (no hardcoded row counts)
WITH fm AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_match') }}),
     ftm AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_team_match') }}),
     bq1 AS (SELECT COUNT(*) AS cnt FROM {{ ref('bq1_match_outliers') }})
SELECT fm.cnt AS fact_match_cnt, ftm.cnt AS fact_team_match_cnt, bq1.cnt AS bq1_cnt
FROM fm, ftm, bq1
WHERE ftm.cnt <> 2 * fm.cnt
   OR bq1.cnt <> fm.cnt
