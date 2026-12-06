-- DQ-028: pairs of distinct referee_id whose canonical names are within 2 edits (lower case)
{{ config(severity='warn', meta={'dq_id': 'DQ-028'}) }}

WITH refs AS (
    SELECT DISTINCT referee_id, referee_name_canonical
    FROM {{ ref('bridge_referee_name') }}
)
SELECT a.referee_id AS referee_id_a, b.referee_id AS referee_id_b
FROM refs a
JOIN refs b
    ON a.referee_id < b.referee_id
WHERE LEVENSHTEIN(LOWER(a.referee_name_canonical), LOWER(b.referee_name_canonical)) <= 2
