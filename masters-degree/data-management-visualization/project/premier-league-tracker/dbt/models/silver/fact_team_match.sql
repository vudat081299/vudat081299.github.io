WITH unpivoted AS (
    SELECT
        match_id,
        season_id,
        match_date,
        kickoff_ts,
        round_num,
        home_team_id AS team_id,
        away_team_id AS opponent_team_id,
        TRUE AS is_home,
        home_manager_id AS manager_id,
        home_tenure_id AS tenure_id,
        home_goals AS goals_for,
        away_goals AS goals_against,
        (home_goals - away_goals) AS goal_diff,
        CASE
            WHEN result = 'H' THEN 3
            WHEN result = 'D' THEN 1
            ELSE 0
        END AS points_earned,
        home_shots AS shots_for,
        away_shots AS shots_against,
        home_shots_on_target AS shots_on_target_for,
        CASE
            WHEN home_shots > 0 THEN CAST(home_goals AS DOUBLE) / CAST(home_shots AS DOUBLE)
            ELSE NULL
        END AS shot_conversion,
        xg_home AS xg_for,
        xg_away AS xg_against,
        home_fouls AS fouls,
        home_yellow AS yellow_cards,
        home_red AS red_cards,
        is_closed_doors
    FROM {{ ref('fact_match') }}

    UNION ALL

    SELECT
        match_id,
        season_id,
        match_date,
        kickoff_ts,
        round_num,
        away_team_id AS team_id,
        home_team_id AS opponent_team_id,
        FALSE AS is_home,
        away_manager_id AS manager_id,
        away_tenure_id AS tenure_id,
        away_goals AS goals_for,
        home_goals AS goals_against,
        (away_goals - home_goals) AS goal_diff,
        CASE
            WHEN result = 'A' THEN 3
            WHEN result = 'D' THEN 1
            ELSE 0
        END AS points_earned,
        away_shots AS shots_for,
        home_shots AS shots_against,
        away_shots_on_target AS shots_on_target_for,
        CASE
            WHEN away_shots > 0 THEN CAST(away_goals AS DOUBLE) / CAST(away_shots AS DOUBLE)
            ELSE NULL
        END AS shot_conversion,
        xg_away AS xg_for,
        xg_home AS xg_against,
        away_fouls AS fouls,
        away_yellow AS yellow_cards,
        away_red AS red_cards,
        is_closed_doors
    FROM {{ ref('fact_match') }}
),
ordered AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY team_id
            ORDER BY match_date, kickoff_ts, match_id
        ) AS team_match_seq,
        LAG(tenure_id) OVER (
            PARTITION BY team_id
            ORDER BY match_date, kickoff_ts, match_id
        ) AS prev_tenure_id
    FROM unpivoted
)
SELECT
    match_id,
    team_id,
    season_id,
    match_date,
    kickoff_ts,
    round_num,
    team_match_seq,
    opponent_team_id,
    is_home,
    manager_id,
    tenure_id,
    (prev_tenure_id IS NOT NULL AND prev_tenure_id IS DISTINCT FROM tenure_id) AS is_manager_change,
    goals_for,
    goals_against,
    goal_diff,
    points_earned,
    shots_for,
    shots_against,
    shots_on_target_for,
    shot_conversion,
    xg_for,
    xg_against,
    fouls,
    yellow_cards,
    red_cards,
    is_closed_doors
FROM ordered
