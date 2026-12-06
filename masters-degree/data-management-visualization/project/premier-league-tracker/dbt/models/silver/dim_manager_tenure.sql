-- One row per tenure from the DS-08 assignment in int_team_match_tenure
WITH tenures AS (
    SELECT
        tenure_id,
        team_id,
        manager_id,
        tenure_seq,
        team_tenure_no,
        ARG_MIN(segment_start_date, (match_date, kickoff_ts, match_id)) AS tenure_start_date,
        ARG_MIN(start_source, (match_date, kickoff_ts, match_id)) AS start_source,
        ARG_MIN(is_caretaker, (match_date, kickoff_ts, match_id)) AS is_caretaker,
        ARG_MIN(ds08_revision_id, (match_date, kickoff_ts, match_id)) AS start_ds08_revision_id,
        ARG_MIN(ds08_season_id, (match_date, kickoff_ts, match_id)) AS start_ds08_season_id,
        ARG_MIN(ds08_row_num, (match_date, kickoff_ts, match_id)) AS start_ds08_row_num,
        ARG_MIN(gap_end_date, (match_date, kickoff_ts, match_id)) AS gap_end_date,
        MIN(spell_key) AS first_spell_key,
        MAX(spell_key) AS last_spell_key,
        MIN(match_date) AS first_match_date,
        MAX(match_date) AS last_match_date,
        COUNT(*) AS matches_managed
    FROM {{ ref('int_team_match_tenure') }}
    GROUP BY tenure_id, team_id, manager_id, tenure_seq, team_tenure_no
),
with_next AS (
    SELECT
        *,
        LEAD(start_ds08_revision_id) OVER w AS next_revision_id,
        LEAD(start_ds08_row_num) OVER w AS next_row_num,
        LEAD(first_spell_key) OVER w AS next_spell_key
    FROM tenures
    WINDOW w AS (PARTITION BY team_id ORDER BY team_tenure_no)
)
SELECT
    t.tenure_id,
    t.team_id,
    t.manager_id,
    t.tenure_seq,
    t.tenure_start_date,
    -- gap: its own appointment; otherwise the vacancy that opens the next tenure in the same spell
    CASE
        WHEN t.manager_id = 'unlisted_caretaker' THEN t.gap_end_date
        WHEN t.next_spell_key = t.last_spell_key THEN nx.vacancy_date
    END AS tenure_end_date,
    t.start_source,
    t.is_caretaker,
    t.first_match_date,
    t.last_match_date,
    t.matches_managed,
    t.start_ds08_revision_id,
    t.start_ds08_season_id,
    t.start_ds08_row_num
FROM with_next t
LEFT JOIN {{ ref('stg_wiki_manager_changes') }} nx
    ON nx._revision_id = t.next_revision_id
    AND nx._source_row_num = t.next_row_num
