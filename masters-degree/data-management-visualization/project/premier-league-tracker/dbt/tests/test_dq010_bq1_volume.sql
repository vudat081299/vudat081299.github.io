-- DQ-010: one bq1_match_outliers row per fact_match row (unique(match_id) is in models/gold/schema.yml)
{{ config(severity='error', meta={'dq_id': 'DQ-010'}) }}

WITH fm AS (SELECT COUNT(*) AS cnt FROM {{ ref('fact_match') }}),
     bq1 AS (SELECT COUNT(*) AS cnt FROM {{ ref('bq1_match_outliers') }})
SELECT fm.cnt AS fact_match_cnt, bq1.cnt AS bq1_cnt
FROM fm, bq1
WHERE bq1.cnt <> fm.cnt
