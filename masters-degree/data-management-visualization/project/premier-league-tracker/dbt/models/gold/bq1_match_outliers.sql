-- Axes: goals, shots on target, cards, fouls (REQ-02). No xG in any score: 0 of 26 seasons usable (DQI-008, REQ-01).
-- Every mean, sd and quartile is computed within season_id: shots on target break at 2013-14 (DQI-014).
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
        CAST(NULL AS DOUBLE) AS xg_total,
        FALSE AS has_xg_data,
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
        AVG(total_goals) OVER s AS mean_goals,
        STDDEV_SAMP(total_goals) OVER s AS sd_goals,
        QUANTILE_CONT(total_goals, 0.25) OVER s AS q1_goals,
        QUANTILE_CONT(total_goals, 0.75) OVER s AS q3_goals,

        AVG(total_sot) OVER s AS mean_sot,
        STDDEV_SAMP(total_sot) OVER s AS sd_sot,
        QUANTILE_CONT(total_sot, 0.25) OVER s AS q1_sot,
        QUANTILE_CONT(total_sot, 0.75) OVER s AS q3_sot,

        AVG(weighted_cards) OVER s AS mean_cards,
        STDDEV_SAMP(weighted_cards) OVER s AS sd_cards,
        QUANTILE_CONT(weighted_cards, 0.25) OVER s AS q1_cards,
        QUANTILE_CONT(weighted_cards, 0.75) OVER s AS q3_cards,

        AVG(total_fouls) OVER s AS mean_fouls,
        STDDEV_SAMP(total_fouls) OVER s AS sd_fouls,
        QUANTILE_CONT(total_fouls, 0.25) OVER s AS q1_fouls,
        QUANTILE_CONT(total_fouls, 0.75) OVER s AS q3_fouls
    FROM base
    WINDOW s AS (PARTITION BY season_id)
),
z_scored AS (
    SELECT
        *,
        (total_goals - mean_goals) / NULLIF(sd_goals, 0) AS z_goals,
        -- shots on target; the name is kept for serving.yaml (REQ-02)
        (total_sot - mean_sot) / NULLIF(sd_sot, 0) AS z_shots_xg,
        (weighted_cards - mean_cards) / NULLIF(sd_cards, 0) AS z_cards,
        (total_fouls - mean_fouls) / NULLIF(sd_fouls, 0) AS z_fouls,
        (total_goals > q3_goals + 1.5 * (q3_goals - q1_goals)) AS iqr_flag_goals,
        (total_sot > q3_sot + 1.5 * (q3_sot - q1_sot)) AS iqr_flag_sot,
        (weighted_cards > q3_cards + 1.5 * (q3_cards - q1_cards)) AS iqr_flag_cards,
        (total_fouls > q3_fouls + 1.5 * (q3_fouls - q1_fouls)) AS iqr_flag_fouls
    FROM stats
),
flagged AS (
    SELECT
        *,
        COALESCE(ABS(z_goals) >= 2.0 OR iqr_flag_goals, FALSE) AS axis_goals,
        COALESCE(ABS(z_shots_xg) >= 2.0 OR iqr_flag_sot, FALSE) AS axis_sot,
        COALESCE(ABS(z_cards) >= 2.0 OR iqr_flag_cards, FALSE) AS axis_cards,
        COALESCE(ABS(z_fouls) >= 2.0 OR iqr_flag_fouls, FALSE) AS axis_fouls
    FROM z_scored
),
scored AS (
    SELECT
        *,
        SQRT(
            (
                COALESCE(POWER(z_goals, 2), 0)
                + COALESCE(POWER(z_shots_xg, 2), 0)
                + COALESCE(POWER(z_cards, 2), 0)
                + COALESCE(POWER(z_fouls, 2), 0)
            ) / NULLIF(
                (CASE WHEN z_goals IS NOT NULL THEN 1 ELSE 0 END)
                + (CASE WHEN z_shots_xg IS NOT NULL THEN 1 ELSE 0 END)
                + (CASE WHEN z_cards IS NOT NULL THEN 1 ELSE 0 END)
                + (CASE WHEN z_fouls IS NOT NULL THEN 1 ELSE 0 END),
                0
            )
        ) AS multi_axis_score,
        (axis_goals::INT + axis_sot::INT + axis_cards::INT + axis_fouls::INT) AS axes_flagged_count,
        CONCAT_WS(
            '; ',
            CASE WHEN axis_goals THEN 'goals' END,
            CASE WHEN axis_sot THEN 'shots_on_target' END,
            CASE WHEN axis_cards THEN 'cards' END,
            CASE WHEN axis_fouls THEN 'fouls' END
        ) AS outlier_reason
    FROM flagged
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
    z_fouls,
    multi_axis_score,
    axes_flagged_count,
    (axes_flagged_count >= 2) AS is_multi_axis_outlier,
    RANK() OVER (ORDER BY multi_axis_score DESC NULLS LAST) AS outlier_rank,
    NULLIF(outlier_reason, '') AS outlier_reason
FROM scored
