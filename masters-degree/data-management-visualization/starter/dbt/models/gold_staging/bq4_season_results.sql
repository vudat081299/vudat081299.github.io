-- BQ-4 input: home wins, draws, away wins per season (pipelines/analytics/sprt.py:home_table, in SQL).
-- The method (Wald SPRT, OC/ASN simulation) is Python: asset gold_bq4 -> gold_staging.bq4_*.
with g as (
    select
        season_id,
        count(*)                                      as matches,
        count(*) filter (where result = 'H')          as home_wins,
        count(*) filter (where result = 'D')          as draws,
        count(*) filter (where result = 'A')          as away_wins,
        avg(cast(home_goals as double) - away_goals)  as mean_home_goal_diff
    from {{ ref('fact_match') }}
    group by season_id
)

select
    season_id, matches, home_wins, draws, away_wins,
    home_wins / matches                    as home_win_pct,
    draws / matches                        as draw_pct,
    away_wins / matches                    as away_win_pct,
    home_wins / (home_wins + away_wins)    as p_home_given_decisive,
    mean_home_goal_diff
from g
order by season_id
