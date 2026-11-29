-- BQ-1 input: per-match totals of both teams (pipelines/analytics/outliers.py:match_totals).
-- xg is kept only in seasons that pass DQ-301 (dq_xg_seasons.usable); elsewhere it is NULL (quarantined).
-- The method (robust z, MCD, Benjamini-Hochberg) is Python: asset gold_bq1 -> gold_staging.bq1_outliers_*.
select
    f.match_id, f.season_id, f.match_date, f.home_team, f.away_team, f.home_goals, f.away_goals,
    cast(f.home_goals + f.away_goals as double)                                as goals,
    cast(f.home_sot + f.away_sot as double)                                    as sot,
    cast(f.home_fouls + f.away_fouls as double)                                as fouls,
    cast(f.home_yellow + f.away_yellow + f.home_red + f.away_red as double)    as cards,
    case when q.usable then f.xg_home + f.xg_away end                          as xg,
    coalesce(q.usable, false)                                                  as xg_usable
from {{ ref('fact_match') }} f
left join {{ ref('dq_xg_seasons') }} q using (season_id)
order by f.kickoff_ts nulls last, f.match_id
