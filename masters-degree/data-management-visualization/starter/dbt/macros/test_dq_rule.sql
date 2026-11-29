{#
  One generic test for every DQ rule of docs/dq-rules.md: returns the violating rows of fact_match.
  `violation` is a SQL predicate on fact_match plus these helper columns:
    n_season    matches in the season              n_home / n_away  home / away matches of the team in the season
    n_match_id  rows with the same match_id        n_pair           rows with the same (season, home, away)
    prev_attendance, prev_home_team                the row before in the file (_row_in_file order), for DQ-106
  Severity comes from the test config: error = DQ-0xx (blocks), warn = DQ-1xx (flags). Same ids as quality.py.
#}
{% test dq_rule(model, violation) %}
with m as (
    select
        *,
        count(*) over (partition by season_id)                       as n_season,
        count(*) over (partition by season_id, home_team)            as n_home,
        count(*) over (partition by season_id, away_team)            as n_away,
        count(*) over (partition by match_id)                        as n_match_id,
        count(*) over (partition by season_id, home_team, away_team) as n_pair,
        lag(attendance_reported) over (order by _row_in_file)        as prev_attendance,
        lag(home_team) over (order by _row_in_file)                  as prev_home_team
    from {{ model }}
)
select * from m where {{ violation }}
{% endtest %}
