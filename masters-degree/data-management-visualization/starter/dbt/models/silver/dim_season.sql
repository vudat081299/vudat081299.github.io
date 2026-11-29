-- One row per season: era, date span, how many matches fall in each crowd regime.
select
    season_id,
    any_value(era)                                         as era,
    cast(substr(season_id, 1, 4) as integer)               as start_year,
    min(match_date)                                        as first_match_date,
    max(match_date)                                        as last_match_date,
    count(*)                                               as matches,
    count(*) filter (where crowd_regime = 'closed_doors')  as matches_closed_doors,
    count(*) filter (where crowd_regime = 'capped')        as matches_capped,
    count(*) filter (where xg_home is not null and xg_away is not null) as matches_with_xg
from {{ ref('fact_match') }}
group by season_id
order by season_id
