-- One row per referee spelling as it appears in the file (DQ-202 lists spellings that may be one person).
select
    referee,
    count(*)            as matches,
    min(season_id)      as first_season,
    max(season_id)      as last_season,
    count(*) filter (where era = 'pre_var') as matches_pre_var,
    count(*) filter (where era = 'var')     as matches_var
from {{ ref('fact_match') }}
where referee is not null
group by referee
order by referee
