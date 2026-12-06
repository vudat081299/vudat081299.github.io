-- DQ-018: a tenure opened by a DS-08 row resolves to that row and starts on its date; a tenure starting inside a
-- club-season is opened by a DS-08 row at the club's first match after that row's vacancy (or appointment); every
-- first_match_date is one of the club's match dates
{{ config(severity='error', meta={'dq_id': 'DQ-018'}) }}

WITH t AS (
    SELECT * FROM {{ ref('dim_manager_tenure') }}
),
w AS (
    SELECT
        _revision_id,
        season_id,
        _source_row_num,
        vacancy_date,
        appointment_date
    FROM {{ ref('stg_wiki_manager_changes') }}
),
b AS (
    SELECT * FROM {{ ref('int_team_match_base') }}
),
season_first AS (
    SELECT team_id, season_id, MIN(match_date) AS first_date
    FROM b
    GROUP BY team_id, season_id
),
checked AS (
    SELECT
        t.tenure_id,
        t.start_source,
        t.tenure_start_date,
        t.first_match_date,
        fm.match_id AS first_match_id,
        w._revision_id AS w_revision_id,
        w.vacancy_date,
        w.appointment_date,
        t.first_match_date > sf.first_date AS is_in_season,
        (
            SELECT MIN(b2.match_date)
            FROM b b2
            WHERE b2.team_id = t.team_id
              AND b2.match_date > w.vacancy_date
              AND (t.start_source = 'unlisted_caretaker' OR b2.match_date >= w.appointment_date)
        ) AS expected_first_match_date
    FROM t
    LEFT JOIN w
        ON w._revision_id = t.start_ds08_revision_id
        AND w.season_id = t.start_ds08_season_id
        AND w._source_row_num = t.start_ds08_row_num
    LEFT JOIN b fm
        ON fm.team_id = t.team_id
        AND fm.match_date = t.first_match_date
    LEFT JOIN season_first sf
        ON sf.team_id = t.team_id
        AND sf.season_id = fm.season_id
)
SELECT *
FROM checked
WHERE first_match_id IS NULL
   OR (
        start_source IN ('ds08_appointment', 'unlisted_caretaker')
        AND (
            w_revision_id IS NULL
            OR tenure_start_date IS DISTINCT FROM
                CASE start_source WHEN 'unlisted_caretaker' THEN vacancy_date ELSE appointment_date END
        )
    )
   OR (
        is_in_season
        AND (
            start_source NOT IN ('ds08_appointment', 'unlisted_caretaker')
            OR first_match_date IS DISTINCT FROM expected_first_match_date
        )
    )
