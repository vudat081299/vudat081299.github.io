-- Tenure assignment per team-match from DS-08 (docs/02-data-layer/data-model.md, "Manager tenure from DS-08")
WITH team_seasons AS (
    -- spell_key is constant over a run of consecutive EPL seasons of a club
    SELECT
        team_id,
        season_id,
        DENSE_RANK() OVER (ORDER BY season_id)
            - ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY season_id) AS spell_key
    FROM (SELECT DISTINCT team_id, season_id FROM {{ ref('int_team_match_base') }})
),
events AS (
    SELECT
        w._revision_id,
        w._source_row_num,
        w.season_id AS ds08_season_id,
        ts.team_id,
        ts.spell_key,
        w.vacancy_date,
        w.appointment_date,
        w.outgoing_manager_id,
        w.incoming_manager_id,
        w.incoming_interim
    FROM {{ ref('stg_wiki_manager_changes') }} w
    JOIN team_seasons ts
        ON ts.team_id = w.team_id
        AND ts.season_id = w.season_id
),
matches AS (
    SELECT b.*, ts.spell_key
    FROM {{ ref('int_team_match_base') }} b
    JOIN team_seasons ts USING (team_id, season_id)
),
last_event AS (
    -- latest DS-08 row of the same club and spell whose vacancy is strictly before the match
    SELECT
        m.match_id,
        m.team_id,
        ARG_MAX(
            (e._revision_id, e._source_row_num),
            (e.vacancy_date, e.appointment_date, e.ds08_season_id, e._source_row_num)
        ) AS event_key
    FROM matches m
    JOIN events e
        ON e.team_id = m.team_id
        AND e.spell_key = m.spell_key
        AND e.vacancy_date < m.match_date
    GROUP BY m.match_id, m.team_id
),
spell_first AS (
    SELECT
        team_id,
        spell_key,
        ARG_MIN(outgoing_manager_id, (vacancy_date, appointment_date, ds08_season_id, _source_row_num)) AS outgoing_manager_id
    FROM events
    GROUP BY team_id, spell_key
),
segments AS (
    SELECT
        m.match_id,
        m.team_id,
        m.season_id,
        m.spell_key,
        m.match_date,
        m.kickoff_ts,
        e._revision_id AS ds08_revision_id,
        e.ds08_season_id,
        e._source_row_num AS ds08_row_num,
        e._revision_id IS NOT NULL AND m.match_date >= e.appointment_date AS is_appointed,
        CASE
            WHEN e._revision_id IS NULL THEN COALESCE(sf.outgoing_manager_id, 'unknown')
            WHEN m.match_date >= e.appointment_date THEN e.incoming_manager_id
            ELSE 'unlisted_caretaker'
        END AS manager_id,
        CASE
            WHEN e._revision_id IS NULL THEN 'spell_start'
            WHEN m.match_date >= e.appointment_date THEN 'ds08_appointment'
            ELSE 'unlisted_caretaker'
        END AS start_source,
        CASE
            WHEN e._revision_id IS NULL THEN FALSE
            WHEN m.match_date >= e.appointment_date THEN e.incoming_interim
            ELSE TRUE
        END AS is_caretaker,
        CASE
            WHEN e._revision_id IS NULL THEN NULL
            WHEN m.match_date >= e.appointment_date THEN e.appointment_date
            ELSE e.vacancy_date
        END AS segment_start_date,
        CASE WHEN e._revision_id IS NOT NULL AND NOT (m.match_date >= e.appointment_date) THEN e.appointment_date END AS gap_end_date
    FROM matches m
    LEFT JOIN last_event le USING (match_id, team_id)
    LEFT JOIN events e
        ON (e._revision_id, e._source_row_num) = le.event_key
    LEFT JOIN spell_first sf
        ON sf.team_id = m.team_id
        AND sf.spell_key = m.spell_key
),
ordered AS (
    SELECT
        *,
        COALESCE(
            ds08_revision_id || '#' || ds08_row_num || CASE WHEN is_appointed THEN '#in' ELSE '#gap' END,
            'start#' || spell_key
        ) AS segment_key,
        LAG(manager_id) OVER w AS prev_manager_id,
        LAG(season_id) OVER w AS prev_season_id
    FROM segments
    WINDOW w AS (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id)
),
flagged AS (
    -- a new tenure starts when the segment changes, unless the same named manager continues
    SELECT
        *,
        (LAG(segment_key) OVER w IS NULL
            OR (segment_key <> LAG(segment_key) OVER w
                AND NOT (manager_id = prev_manager_id AND manager_id NOT IN ('unknown', 'unlisted_caretaker')))
        ) AS is_new_tenure
    FROM ordered
    WINDOW w AS (PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id)
),
numbered AS (
    SELECT
        *,
        SUM(is_new_tenure::INTEGER) OVER (
            PARTITION BY team_id ORDER BY match_date, kickoff_ts, match_id
        ) AS team_tenure_no
    FROM flagged
),
sequenced AS (
    SELECT
        *,
        DENSE_RANK() OVER (PARTITION BY team_id, manager_id ORDER BY team_tenure_no) AS tenure_seq
    FROM numbered
)
SELECT
    match_id,
    team_id,
    season_id,
    match_date,
    kickoff_ts,
    CONCAT(team_id, '_', manager_id, '_', CAST(tenure_seq AS VARCHAR)) AS tenure_id,
    manager_id,
    tenure_seq,
    team_tenure_no,
    spell_key,
    start_source,
    is_caretaker,
    is_new_tenure,
    -- return-spell rule: a change only when the club's previous team-match is in the same or the immediately previous season
    COALESCE(is_new_tenure AND prev_season_id IN (
        season_id,
        CAST(CAST(LEFT(season_id, 4) AS INTEGER) - 1 AS VARCHAR) || '-' || SUBSTR(season_id, 3, 2)
    ), FALSE) AS is_manager_change,
    segment_start_date,
    gap_end_date,
    ds08_revision_id,
    ds08_season_id,
    ds08_row_num
FROM sequenced
