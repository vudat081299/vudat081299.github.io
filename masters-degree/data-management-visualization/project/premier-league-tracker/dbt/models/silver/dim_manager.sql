-- Managers holding at least one team-match in the DS-08 assignment, plus the placeholders 'unknown' and 'unlisted_caretaker' (NULL name)
WITH names AS (
    SELECT incoming_manager_id AS manager_id, incoming_manager_name AS manager_name, season_id, _source_row_num
    FROM {{ ref('stg_wiki_manager_changes') }}
    UNION ALL
    SELECT outgoing_manager_id, outgoing_manager_name, season_id, _source_row_num
    FROM {{ ref('stg_wiki_manager_changes') }}
),
latest_name AS (
    SELECT manager_id, ARG_MAX(manager_name, (season_id, _source_row_num)) AS manager_name_canonical
    FROM names
    GROUP BY manager_id
)
SELECT
    m.manager_id,
    CASE WHEN m.manager_id NOT IN ('unknown', 'unlisted_caretaker') THEN n.manager_name_canonical END AS manager_name_canonical,
    'DS-08' AS name_source
FROM (SELECT DISTINCT manager_id FROM {{ ref('int_team_match_tenure') }}) m
LEFT JOIN latest_name n USING (manager_id)
