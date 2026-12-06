WITH base AS (
    SELECT
        f.match_id,
        f.season_id,
        ds.era_label,
        f.match_date,
        ht.team_name_canonical AS home_team_name,
        atn.team_name_canonical AS away_team_name,
        (f.home_goals + f.away_goals) AS total_goals,
        ABS(f.home_goals - f.away_goals) AS abs_goal_diff,
        (f.home_shots + f.away_shots) AS total_shots,
        (f.home_shots_on_target + f.away_shots_on_target) AS total_sot,
        CASE
            WHEN f.xg_home IS NOT NULL AND f.xg_away IS NOT NULL
            THEN (f.xg_home + f.xg_away)
            ELSE NULL
        END AS xg_total,
        (f.xg_home IS NOT NULL AND f.xg_away IS NOT NULL) AS has_xg_data,
        (f.home_fouls + f.away_fouls) AS total_fouls,
        (f.home_yellow + f.away_yellow) AS total_yellow,
        (f.home_red + f.away_red) AS total_red,
        ((f.home_yellow + f.away_yellow) + 2 * (f.home_red + f.away_red)) AS weighted_cards
    FROM {{ ref('fact_match') }} f
    JOIN {{ ref('dim_season') }} ds ON f.season_id = ds.season_id
    JOIN {{ ref('dim_team') }} ht ON f.home_team_id = ht.team_id
    JOIN {{ ref('dim_team') }} atn ON f.away_team_id = atn.team_id
),
stats AS (
    SELECT
        *,
        AVG(total_goals) OVER () AS mean_goals,
        STDDEV_SAMP(total_goals) OVER () AS sd_goals,
        QUANTILE_CONT(total_goals, 0.25) OVER () AS q1_goals,
        QUANTILE_CONT(total_goals, 0.75) OVER () AS q3_goals,

        AVG(xg_total) OVER () AS mean_xg,
        STDDEV_SAMP(xg_total) OVER () AS sd_xg,
        AVG(total_shots) OVER () AS mean_shots,
        STDDEV_SAMP(total_shots) OVER () AS sd_shots,
        QUANTILE_CONT(total_shots, 0.25) OVER () AS q1_shots,
        QUANTILE_CONT(total_shots, 0.75) OVER () AS q3_shots,

        AVG(weighted_cards) OVER () AS mean_cards,
        STDDEV_SAMP(weighted_cards) OVER () AS sd_cards,
        QUANTILE_CONT(weighted_cards, 0.25) OVER () AS q1_cards,
        QUANTILE_CONT(weighted_cards, 0.75) OVER () AS q3_cards
    FROM base
),
z_scored AS (
    SELECT
        *,
        (total_goals - mean_goals) / NULLIF(sd_goals, 0) AS z_goals,
        CASE
            WHEN has_xg_data THEN (xg_total - mean_xg) / NULLIF(sd_xg, 0)
            ELSE (total_shots - mean_shots) / NULLIF(sd_shots, 0)
        END AS z_shots_xg,
        (weighted_cards - mean_cards) / NULLIF(sd_cards, 0) AS z_cards,
        (total_goals > q3_goals + 1.5 * (q3_goals - q1_goals)) AS iqr_flag_goals,
        (total_shots > q3_shots + 1.5 * (q3_shots - q1_shots)) AS iqr_flag_shots,
        (weighted_cards > q3_cards + 1.5 * (q3_cards - q1_cards)) AS iqr_flag_cards
    FROM stats
),
scored AS (
    SELECT
        *,
        SQRT(
            (
                COALESCE(POWER(z_goals, 2), 0)
                + COALESCE(POWER(z_shots_xg, 2), 0)
                + COALESCE(POWER(z_cards, 2), 0)
            ) / NULLIF(
                (CASE WHEN z_goals IS NOT NULL THEN 1 ELSE 0 END)
                + (CASE WHEN z_shots_xg IS NOT NULL THEN 1 ELSE 0 END)
                + (CASE WHEN z_cards IS NOT NULL THEN 1 ELSE 0 END),
                0
            )
        ) AS multi_axis_score,
        (
            (CASE WHEN ABS(z_goals) >= 2.0 OR iqr_flag_goals THEN 1 ELSE 0 END)
            + (CASE WHEN ABS(z_shots_xg) >= 2.0 OR iqr_flag_shots THEN 1 ELSE 0 END)
            + (CASE WHEN ABS(z_cards) >= 2.0 OR iqr_flag_cards THEN 1 ELSE 0 END)
        ) AS axes_flagged_count,
        CONCAT_WS(
            '; ',
            CASE WHEN ABS(z_goals) >= 2.0 OR iqr_flag_goals THEN 'goals' END,
            CASE WHEN ABS(z_shots_xg) >= 2.0 OR iqr_flag_shots THEN 'shots_xg' END,
            CASE WHEN ABS(z_cards) >= 2.0 OR iqr_flag_cards THEN 'cards' END
        ) AS outlier_reason
    FROM z_scored
)
SELECT
    match_id,
    season_id,
    era_label,
    match_date,
    home_team_name,
    away_team_name,
    total_goals,
    abs_goal_diff,
    total_shots,
    total_sot,
    xg_total,
    has_xg_data,
    total_fouls,
    total_yellow,
    total_red,
    z_goals,
    z_shots_xg,
    z_cards,
    multi_axis_score,
    axes_flagged_count,
    (axes_flagged_count >= 2) AS is_multi_axis_outlier,
    RANK() OVER (ORDER BY multi_axis_score DESC NULLS LAST) AS outlier_rank,
    NULLIF(outlier_reason, '') AS outlier_reason
FROM scored
