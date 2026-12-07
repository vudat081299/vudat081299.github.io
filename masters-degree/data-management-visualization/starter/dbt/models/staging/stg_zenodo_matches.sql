-- bronze.zenodo_matches_raw -> one row per match, renamed and cast. Same logic as
-- pipelines/transform/silver.py:build_fact_match (first half). Bronze is append-only: keep the newest load.
with src as (
    select * from {{ source('bronze', 'zenodo_matches_raw') }}
    qualify _ingested_at = max(_ingested_at) over ()
),

parsed as (
    select
        *,
        lpad(cast("Season" as varchar), 4, '0') as season_code,
        -- '18:30:' (one row in the file) -> '18:30'; anything without HH:MM stays NULL (DQ-108)
        nullif(regexp_extract(cast("Time" as varchar), '^\s*(\d{1,2}):(\d{2})', 1), '') as hh,
        nullif(regexp_extract(cast("Time" as varchar), '^\s*(\d{1,2}):(\d{2})', 2), '') as mm
    from src
)

select
    -- '0001' -> '2000-01', '2526' -> '2025-26' (pipelines/common/calendar.py:season_id)
    cast(2000 + cast(substr(season_code, 1, 2) as integer) as varchar) || '-' || substr(season_code, 3, 2) as season_id,
    make_date(cast("Year" as bigint), cast("Month" as bigint), cast("Day" as bigint))  as match_date,
    lpad(hh, 2, '0') || ':' || mm                                                     as kickoff_local,
    coalesce(hh is not null and not regexp_full_match(cast("Time" as varchar), '\d{2}:\d{2}'), false)
                                                                                      as kickoff_repaired,
    -- the file's WeekDay against the date (DQ-109)
    coalesce(cast("WeekDay" as varchar), '')
        <> strftime(make_date(cast("Year" as bigint), cast("Month" as bigint), cast("Day" as bigint)), '%a')
                                                                                      as weekday_mismatch,
    cast("Round" as bigint)                         as round,
    "HomeTeam"                                      as home_team,
    "AwayTeam"                                      as away_team,
    "Result"                                        as result,
    "Result-HalfTime"                               as ht_result,
    "Referee"                                       as referee,
    "HomeManager"                                   as home_manager_src,
    "AwayManager"                                   as away_manager_src,
    cast("HomeGoal" as bigint)                      as home_goals,
    cast("AwayGoal" as bigint)                      as away_goals,
    cast("HomeGoal-HalfTime" as bigint)             as ht_home_goals,
    cast("AwayGoal-HalfTime" as bigint)             as ht_away_goals,
    cast("HomeShot" as bigint)                      as home_shots,
    cast("AwayShot" as bigint)                      as away_shots,
    cast("HomeOnTargetShot" as bigint)              as home_sot,
    cast("AwayOnTargetShot" as bigint)              as away_sot,
    cast("HomeFoul" as bigint)                      as home_fouls,
    cast("AwayFoul" as bigint)                      as away_fouls,
    cast("HomeCorner" as bigint)                    as home_corners,
    cast("AwayCorner" as bigint)                    as away_corners,
    cast("HomeYellow" as bigint)                    as home_yellow,
    cast("AwayYellow" as bigint)                    as away_yellow,
    cast("HomeRed" as bigint)                       as home_red,
    cast("AwayRed" as bigint)                       as away_red,
    cast("XGHome" as double)                        as xg_home,        -- NULL stays NULL, never 0.0
    cast("XGAway" as double)                        as xg_away,
    cast("Attendance" as bigint)                    as attendance_reported,
    coalesce("IsDerby" = 'Yes', false)              as is_derby,
    coalesce("VAR" = 'Yes', false)                  as var_flag,
    _source_id, _ingested_at, _run_id, _schema_version, _row_in_file
from parsed
