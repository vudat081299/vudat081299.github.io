-- BQ-2 input: cards per match with its referee and era (pipelines/analytics/anom.py:card_table).
-- The method (ANOM limits, simulated h, overdispersion) is Python: asset gold_bq2 -> gold_staging.bq2_*.
select
    match_id, season_id, era, referee,
    cast(home_yellow + away_yellow as double) as yellow,
    cast(home_red + away_red as double)       as red
from {{ ref('fact_match') }}
order by kickoff_ts nulls last, match_id
