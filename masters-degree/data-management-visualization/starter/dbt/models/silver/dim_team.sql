-- One row per club that played in the data. wiki_names = Wikipedia spellings that map to it
-- (seed team_name_map.csv, generated from pipelines/common/teams.py:WIKI_TO_ZENODO; a test keeps them equal).
with seen as (
    select team_id, team, min(season_id) as first_season, max(season_id) as last_season,
           count(distinct season_id) as seasons
    from {{ ref('fact_team_match') }}
    group by team_id, team
),

wiki as (
    select team_id, string_agg(wiki_name, '; ' order by wiki_name) as wiki_names
    from {{ ref('team_name_map') }}
    group by team_id
)

select seen.team_id, seen.team as team_name, wiki.wiki_names, first_season, last_season, seasons
from seen left join wiki using (team_id)
order by team_id
