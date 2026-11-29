-- fact_team_match: exactly one home row and one away row per match.
select match_id, count(*) as n_rows, count(*) filter (where is_home) as n_home
from {{ ref('fact_team_match') }}
group by match_id
having count(*) <> 2 or count(*) filter (where is_home) <> 1
