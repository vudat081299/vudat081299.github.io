WITH raw_src AS (
    SELECT * FROM {{ source('bronze', 'zenodo_epl_matches_raw') }}
),
typed AS (
    SELECT
        CASE
            WHEN LENGTH(TRIM(Season)) = 4 AND REGEXP_MATCHES(TRIM(Season), '^\d{4}$')
            THEN CONCAT('20', SUBSTR(TRIM(Season), 1, 2), '-', SUBSTR(TRIM(Season), 3, 2))
            ELSE TRIM(Season)
        END AS season_id,
        CAST(Year AS INTEGER) AS match_year,
        CAST(Month AS INTEGER) AS match_month,
        CAST(Day AS INTEGER) AS match_day,
        MAKE_DATE(CAST(Year AS INTEGER), CAST(Month AS INTEGER), CAST(Day AS INTEGER)) AS match_date,
        TRIM(WeekDay) AS week_day,
        RTRIM(TRIM(Time), ':') AS match_time,
        TRY_CAST(
            CONCAT(
                CAST(MAKE_DATE(CAST(Year AS INTEGER), CAST(Month AS INTEGER), CAST(Day AS INTEGER)) AS VARCHAR),
                ' ',
                COALESCE(NULLIF(RTRIM(TRIM(Time), ':'), ''), '15:00'),
                ':00'
            ) AS TIMESTAMP
        ) AS kickoff_ts,
        CAST(Round AS INTEGER) AS round_num,
        TRIM(HomeTeam) AS home_team_raw,
        TRIM(AwayTeam) AS away_team_raw,
        {{ slugify('HomeTeam') }} AS home_team_id,
        {{ slugify('AwayTeam') }} AS away_team_id,
        CAST(HomeGoal AS INTEGER) AS home_goals,
        CAST(AwayGoal AS INTEGER) AS away_goals,
        UPPER(TRIM(Result)) AS result,
        CAST("HomeGoal-HalfTime" AS INTEGER) AS home_goals_ht,
        CAST("AwayGoal-HalfTime" AS INTEGER) AS away_goals_ht,
        UPPER(TRIM("Result-HalfTime")) AS result_ht,
        CAST(Attendance AS INTEGER) AS attendance,
        {{ normalize_referee_name('Referee') }} AS raw_referee_name,
        CAST(HomeShot AS INTEGER) AS home_shots,
        CAST(AwayShot AS INTEGER) AS away_shots,
        CAST(HomeOnTargetShot AS INTEGER) AS home_shots_on_target,
        CAST(AwayOnTargetShot AS INTEGER) AS away_shots_on_target,
        CAST(HomeFoul AS INTEGER) AS home_fouls,
        CAST(AwayFoul AS INTEGER) AS away_fouls,
        CAST(HomeCorner AS INTEGER) AS home_corners,
        CAST(AwayCorner AS INTEGER) AS away_corners,
        CAST(HomeYellow AS INTEGER) AS home_yellow,
        CAST(AwayYellow AS INTEGER) AS away_yellow,
        CAST(HomeRed AS INTEGER) AS home_red,
        CAST(AwayRed AS INTEGER) AS away_red,
        CAST(XGHome AS DOUBLE) AS xg_home,
        CAST(XGAway AS DOUBLE) AS xg_away,
        COALESCE(LOWER(TRIM(IsDerby)) = 'yes', FALSE) AS is_derby,
        TRIM(HomeStadium) AS stadium_name,
        TRIM(HomeManager) AS home_manager_raw,
        TRIM(AwayManager) AS away_manager_raw,
        {{ slugify('HomeManager') }} AS home_manager_id,
        {{ slugify('AwayManager') }} AS away_manager_id,
        TRIM(HomeCity) AS home_city,
        TRIM(HomeRegion) AS home_region,
        TRIM(AwayCity) AS away_city,
        TRIM(AwayRegion) AS away_region,
        COALESCE(LOWER(TRIM(VAR)) = 'yes', FALSE) AS is_var_match,
        -- Season-end columns isolated here for fact_team_season_summary only (DQI-002)
        CAST(SeasonPosHome AS INTEGER) AS season_pos_home,
        CAST(SeasonPlayedHome AS INTEGER) AS season_played_home,
        CAST(SeasonWinHome AS INTEGER) AS season_win_home,
        CAST(SeasonDrawHome AS INTEGER) AS season_draw_home,
        CAST(SeasonLossHome AS INTEGER) AS season_loss_home,
        CAST(SeasonGFHome AS INTEGER) AS season_gf_home,
        CAST(SeasonGAHome AS INTEGER) AS season_ga_home,
        CAST(SeasonGDHome AS INTEGER) AS season_gd_home,
        CAST(SeasonPointsHome AS INTEGER) AS season_points_home,
        TRIM(QualificationOrRelegationHome) AS qual_rel_home,
        CAST(SeasonPosAway AS INTEGER) AS season_pos_away,
        CAST(SeasonPlayedAway AS INTEGER) AS season_played_away,
        CAST(SeasonWinAway AS INTEGER) AS season_win_away,
        CAST(SeasonDrawAway AS INTEGER) AS season_draw_away,
        CAST(SeasonLossAway AS INTEGER) AS season_loss_away,
        CAST(SeasonGFAway AS INTEGER) AS season_gf_away,
        CAST(SeasonGAAway AS INTEGER) AS season_ga_away,
        CAST(SeasonGDAway AS INTEGER) AS season_gd_away,
        CAST(SeasonPointsAway AS INTEGER) AS season_points_away,
        TRIM(QualificationOrRelegationAway) AS qual_rel_away,
        TRY_CAST(HomeTrophies AS INTEGER) AS home_trophies,
        TRY_CAST(AwayTrophies AS INTEGER) AS away_trophies,
        COALESCE(LOWER(TRIM(PremierLeagueHome)) = 'yes', FALSE) AS pl_winner_home,
        COALESCE(LOWER(TRIM(PremierLeagueAway)) = 'yes', FALSE) AS pl_winner_away,
        COALESCE(LOWER(TRIM(FACupHome)) = 'yes', FALSE) AS fa_cup_winner_home,
        COALESCE(LOWER(TRIM(FACupAway)) = 'yes', FALSE) AS fa_cup_winner_away,
        COALESCE(LOWER(TRIM(CarabaoCupHome)) = 'yes', FALSE) AS carabao_winner_home,
        COALESCE(LOWER(TRIM(CarabaoCupAway)) = 'yes', FALSE) AS carabao_winner_away,
        COALESCE(LOWER(TRIM(ChampionsLeagueHome)) = 'yes', FALSE) AS ucl_winner_home,
        COALESCE(LOWER(TRIM(ChampionsLeagueAway)) = 'yes', FALSE) AS ucl_winner_away,
        -- Provenance
        _source_id,
        _ingested_at,
        _run_id,
        _schema_version,
        _source_row_num
    FROM raw_src
)
SELECT
    CONCAT(season_id, '_', home_team_id, '_', away_team_id) AS match_id,
    *
FROM typed
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY season_id, home_team_id, away_team_id
    ORDER BY _ingested_at DESC, _source_row_num DESC
) = 1
