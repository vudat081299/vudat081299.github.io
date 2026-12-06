WITH matches AS (
    -- crowd regime windows of the closed-doors rule (docs/02-data-layer/data-model.md, Hygiene Rules)
    SELECT
        *,
        CASE
            WHEN match_date BETWEEN DATE '2020-12-02' AND DATE '2021-01-03' THEN 'limited'
            WHEN match_date BETWEEN DATE '2021-05-17' AND DATE '2021-05-23' THEN 'limited'
            WHEN match_date BETWEEN DATE '2020-06-17' AND DATE '2021-05-23' THEN 'closed_doors'
            ELSE 'normal'
        END AS crowd_regime
    FROM {{ ref('stg_zenodo_epl_matches') }}
)
SELECT
    s.match_id,
    s.season_id,
    s.match_date,
    s.kickoff_ts,
    s.week_day,
    s.round_num,
    s.home_team_id,
    s.away_team_id,
    b.referee_id,
    ht.tenure_id AS home_tenure_id,
    atn.tenure_id AS away_tenure_id,
    ht.manager_id AS home_manager_id,
    atn.manager_id AS away_manager_id,
    s.stadium_name,
    s.attendance,
    -- from the match date only, never from attendance (DQI-013)
    s.crowd_regime,
    s.crowd_regime = 'closed_doors' AS is_closed_doors,
    s.is_derby,
    s.is_var_match AS is_var_era,
    s.home_goals,
    s.away_goals,
    s.result,
    s.home_goals_ht,
    s.away_goals_ht,
    s.result_ht,
    s.home_shots,
    s.away_shots,
    s.home_shots_on_target,
    s.away_shots_on_target,
    s.home_fouls,
    s.away_fouls,
    s.home_corners,
    s.away_corners,
    s.home_yellow,
    s.away_yellow,
    s.home_red,
    s.away_red,
    s.xg_home,
    s.xg_away,
    s._source_id,
    s._ingested_at,
    s._run_id,
    s._schema_version,
    s._source_row_num
FROM matches s
LEFT JOIN {{ ref('bridge_referee_name') }} b
    ON s.raw_referee_name = b.raw_referee_name
LEFT JOIN {{ ref('int_team_match_tenure') }} ht
    ON s.match_id = ht.match_id
    AND s.home_team_id = ht.team_id
LEFT JOIN {{ ref('int_team_match_tenure') }} atn
    ON s.match_id = atn.match_id
    AND s.away_team_id = atn.team_id
