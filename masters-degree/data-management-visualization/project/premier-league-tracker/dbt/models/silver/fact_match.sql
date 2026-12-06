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
    s.home_manager_id,
    s.away_manager_id,
    s.stadium_name,
    s.attendance,
    COALESCE(s.attendance = 0, FALSE) AS is_closed_doors,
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
    s._schema_version
FROM {{ ref('stg_zenodo_epl_matches') }} s
LEFT JOIN {{ ref('bridge_referee_name') }} b
    ON s.raw_referee_name = b.raw_referee_name
LEFT JOIN {{ ref('dim_manager_tenure') }} ht
    ON s.home_team_id = ht.team_id
    AND s.home_manager_id = ht.manager_id
    AND s.match_date BETWEEN ht.tenure_start_date AND ht.tenure_end_date
LEFT JOIN {{ ref('dim_manager_tenure') }} atn
    ON s.away_team_id = atn.team_id
    AND s.away_manager_id = atn.manager_id
    AND s.match_date BETWEEN atn.tenure_start_date AND atn.tenure_end_date
