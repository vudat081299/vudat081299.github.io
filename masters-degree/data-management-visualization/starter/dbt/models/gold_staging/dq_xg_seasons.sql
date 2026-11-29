-- DQ-301 per season, same numbers as pipelines/transform/quality.py:xg_season_check (one row per team-match):
-- corr(xG, goals) and corr(xG, shots on target) must both reach 0.3 (plausible), and xG must cover 95 % of
-- the season's team-matches (usable). Seasons that fail are quarantined: their xG is not analysed.
-- Used inside dbt by bq1_match_totals and bq3_team_signal; the published gold_staging.dq_xg_seasons is the
-- Python one written by the Dagster asset dq_gate.
with tm as (
    select season_id, xg_for as xg, goals_for as goals, sot_for as sot from {{ ref('fact_team_match') }}
),

per_season as (
    select
        season_id,
        count(*)                                                                    as team_matches,
        count(*) filter (where xg is not null and goals is not null and sot is not null) as with_xg,
        corr(xg, goals) filter (where xg is not null and goals is not null and sot is not null) as r_goals,
        corr(xg, sot)   filter (where xg is not null and goals is not null and sot is not null) as r_sot
    from tm
    group by season_id
)

select
    season_id, team_matches, with_xg,
    with_xg / team_matches                                       as coverage,
    case when with_xg >= 2 * {{ var('xg_min_matches', 10) }} then r_goals end as r_xg_goals,
    case when with_xg >= 2 * {{ var('xg_min_matches', 10) }} then r_sot end   as r_xg_sot,
    coalesce(with_xg >= 2 * {{ var('xg_min_matches', 10) }}
             and r_goals >= {{ var('xg_min_r', 0.3) }} and r_sot >= {{ var('xg_min_r', 0.3) }}, false) as plausible,
    coalesce(with_xg >= 2 * {{ var('xg_min_matches', 10) }}
             and r_goals >= {{ var('xg_min_r', 0.3) }} and r_sot >= {{ var('xg_min_r', 0.3) }}, false)
        and with_xg / team_matches >= {{ var('xg_min_coverage', 0.95) }}                 as usable
from per_season
order by season_id
