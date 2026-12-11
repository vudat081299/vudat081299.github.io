-- Conformed Silver fact table for DS-02 (football-data.co.uk pre-match market odds).
-- Grain: match_id (1:1 with silver.fact_match across all 26 seasons, 9,880 matches).
SELECT
    o.match_id,
    o.season_id,
    o.match_date,
    o.odds_source,
    o.odds_home,
    o.odds_draw,
    o.odds_away,
    o.bookmaker_overround,
    o.implied_prob_home,
    o.implied_prob_draw,
    o.implied_prob_away,
    o.implied_prob_actual,
    o.upset_surprisal,
    o.is_underdog_win,
    (o.fthg = fm.home_goals AND o.ftag = fm.away_goals) AS score_matches_ds01,
    (o.match_date = fm.match_date) AS date_matches_ds01,
    o._source_id,
    o._ingested_at,
    o._run_id,
    o._schema_version,
    o._source_row_num
FROM {{ ref('stg_football_data_odds') }} o
INNER JOIN {{ ref('fact_match') }} fm
    ON o.match_id = fm.match_id
