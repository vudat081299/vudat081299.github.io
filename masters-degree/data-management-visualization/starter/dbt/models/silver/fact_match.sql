-- One row per match. Same columns, order and row order as pipelines/transform/silver.py:build_fact_match.
with s as (select * from {{ ref('stg_zenodo_matches') }}),

ids as (
    select
        *,
        -- team_id = lowercase slug of the Zenodo name (pipelines/common/teams.py:team_id)
        trim(regexp_replace(lower(home_team), '[^a-z0-9]+', '-', 'g'), '-') as home_team_id,
        trim(regexp_replace(lower(away_team), '[^a-z0-9]+', '-', 'g'), '-') as away_team_id,
        -- local wall-clock time in London -> instant in UTC (BST/GMT handled by the tz database)
        timezone('Europe/London', cast(match_date as timestamp) + cast(kickoff_local || ':00' as interval))
            as kickoff_ts,
        -- crowd regime by DATE, never by the Attendance column (pipelines/common/calendar.py)
        case
            when match_date between date '2020-12-02' and date '2021-01-03'
              or match_date between date '2021-05-17' and date '2021-05-23' then 'capped'
            when match_date between date '2020-06-17' and date '2021-05-23' then 'closed_doors'
            else 'normal'
        end as crowd_regime
    from s
)

select
    season_id || '_' || lpad(cast(round as varchar), 2, '0') || '_' || home_team_id || '_' || away_team_id
        as match_id,
    season_id,
    case when season_id >= '2019-20' then 'var' else 'pre_var' end as era,
    match_date, kickoff_ts, round, home_team, away_team,
    kickoff_local, kickoff_repaired, weekday_mismatch, result, ht_result, referee, home_manager_src, away_manager_src,
    home_team_id, away_team_id,
    home_goals, away_goals, ht_home_goals, ht_away_goals, home_shots, away_shots, home_sot, away_sot,
    home_fouls, away_fouls, home_corners, away_corners, home_yellow, away_yellow, home_red, away_red,
    xg_home, xg_away, attendance_reported, is_derby, var_flag,
    crowd_regime,
    crowd_regime <> 'normal' as fanless_window,
    _source_id, _ingested_at, _run_id, _schema_version, _row_in_file
from ids
order by kickoff_ts nulls last, match_id
