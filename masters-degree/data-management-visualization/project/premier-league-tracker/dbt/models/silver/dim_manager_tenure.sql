WITH team_mgr_matches AS (
    SELECT
        home_team_id AS team_id,
        home_manager_id AS manager_id,
        match_date,
        kickoff_ts,
        match_id
    FROM {{ ref('stg_zenodo_epl_matches') }}
    WHERE home_manager_id IS NOT NULL
    UNION ALL
    SELECT
        away_team_id AS team_id,
        away_manager_id AS manager_id,
        match_date,
        kickoff_ts,
        match_id
    FROM {{ ref('stg_zenodo_epl_matches') }}
    WHERE away_manager_id IS NOT NULL
),
with_prev AS (
    SELECT
        *,
        LAG(manager_id) OVER (
            PARTITION BY team_id
            ORDER BY match_date, kickoff_ts, match_id
        ) AS prev_manager_id
    FROM team_mgr_matches
),
with_spell_id AS (
    SELECT
        *,
        SUM(CASE WHEN prev_manager_id IS NULL OR prev_manager_id <> manager_id THEN 1 ELSE 0 END) OVER (
            PARTITION BY team_id
            ORDER BY match_date, kickoff_ts, match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS team_spell_num
    FROM with_prev
),
spells AS (
    SELECT
        team_id,
        manager_id,
        team_spell_num,
        MIN(match_date) AS tenure_start_date,
        MAX(match_date) AS tenure_end_date,
        COUNT(*) AS matches_managed
    FROM with_spell_id
    GROUP BY team_id, manager_id, team_spell_num
),
with_seq AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY team_id, manager_id
            ORDER BY tenure_start_date
        ) AS tenure_seq
    FROM spells
)
SELECT
    CONCAT(team_id, '_', manager_id, '_', CAST(tenure_seq AS VARCHAR)) AS tenure_id,
    team_id,
    manager_id,
    tenure_seq,
    tenure_start_date,
    tenure_end_date,
    matches_managed
FROM with_seq
