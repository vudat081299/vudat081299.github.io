WITH team_season_rows AS (
    SELECT
        season_id,
        home_team_id AS team_id,
        season_pos_home AS season_pos,
        season_played_home AS season_played,
        season_win_home AS season_win,
        season_draw_home AS season_draw,
        season_loss_home AS season_loss,
        season_gf_home AS season_gf,
        season_ga_home AS season_ga,
        season_gd_home AS season_gd,
        season_points_home AS season_points,
        qual_rel_home AS qualification_or_relegation,
        home_trophies AS trophies_count,
        pl_winner_home AS is_pl_champion,
        fa_cup_winner_home AS is_fa_cup_winner,
        carabao_winner_home AS is_carabao_cup_winner,
        ucl_winner_home AS is_ucl_winner,
        match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}

    UNION ALL

    SELECT
        season_id,
        away_team_id AS team_id,
        season_pos_away AS season_pos,
        season_played_away AS season_played,
        season_win_away AS season_win,
        season_draw_away AS season_draw,
        season_loss_away AS season_loss,
        season_gf_away AS season_gf,
        season_ga_away AS season_ga,
        season_gd_away AS season_gd,
        season_points_away AS season_points,
        qual_rel_away AS qualification_or_relegation,
        away_trophies AS trophies_count,
        pl_winner_away AS is_pl_champion,
        fa_cup_winner_away AS is_fa_cup_winner,
        carabao_winner_away AS is_carabao_cup_winner,
        ucl_winner_away AS is_ucl_winner,
        match_date
    FROM {{ ref('stg_zenodo_epl_matches') }}
)
SELECT
    season_id,
    team_id,
    season_pos,
    season_played,
    season_win,
    season_draw,
    season_loss,
    season_gf,
    season_ga,
    season_gd,
    season_points,
    qualification_or_relegation,
    trophies_count,
    is_pl_champion,
    is_fa_cup_winner,
    is_carabao_cup_winner,
    is_ucl_winner
FROM team_season_rows
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY season_id, team_id
    ORDER BY match_date DESC
) = 1
