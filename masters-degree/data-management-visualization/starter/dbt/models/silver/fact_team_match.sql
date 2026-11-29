-- Long table: one row per (match, team), *_for = this team, *_against = the opponent.
-- Same as pipelines/transform/silver.py:build_team_match (UNION ALL of the home view and the away view).
with f as (select * from {{ ref('fact_match') }}),

sides as (
    {% for me, op, is_home in [('home', 'away', 'true'), ('away', 'home', 'false')] %}
    select
        match_id, season_id, era, match_date, kickoff_ts, round, referee, crowd_regime, fanless_window, is_derby,
        {{ me }}_team as team, {{ op }}_team as opponent, {{ is_home }} as is_home, {{ me }}_team_id as team_id,
        {% for m in ['goals', 'shots', 'sot', 'fouls', 'corners', 'yellow', 'red'] %}
        {{ me }}_{{ m }} as {{ m }}_for, {{ op }}_{{ m }} as {{ m }}_against,
        {% endfor %}
        xg_{{ me }} as xg_for, xg_{{ op }} as xg_against,
        {{ me }}_manager_src as manager_src
    from f
    {% if not loop.last %}union all{% endif %}
    {% endfor %}
),

scored as (
    select
        *,
        goals_for - goals_against as gd,
        xg_for - xg_against       as xgd,
        case when goals_for > goals_against then 'W'
             when goals_for = goals_against then 'D'
             when goals_for < goals_against then 'L' end as outcome
    from sides
)

select
    *,
    case outcome when 'W' then 3 when 'D' then 1 when 'L' then 0 end as points,
    row_number() over (partition by season_id, team order by kickoff_ts nulls last, match_id) as team_match_no
from scored
order by season_id, team, kickoff_ts nulls last, match_id
