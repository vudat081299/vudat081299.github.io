-- BQ-3 input: the monitored signals per team match, in match order within a team-season.
-- xgd only in seasons that pass DQ-301 (dq_xg_seasons.usable); elsewhere NULL (quarantined, never 0).
-- The method (baselines, tabular CUSUM, permutation base rate) is Python: asset gold_bq3 -> gold_staging.bq3_*.
select
    t.season_id, t.team, t.team_id, t.team_match_no, t.match_id, t.match_date, t.is_home,
    t.gd,
    case when q.usable then t.xgd end   as xgd,
    coalesce(q.usable, false)           as xg_usable,
    t.points
from {{ ref('fact_team_match') }} t
left join {{ ref('dq_xg_seasons') }} q using (season_id)
order by t.season_id, t.team, t.team_match_no
