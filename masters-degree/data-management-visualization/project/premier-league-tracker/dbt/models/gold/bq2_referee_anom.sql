WITH ref_matches AS (
    SELECT
        f.referee_id,
        dr.referee_name_canonical,
        'all_time' AS scope_key,
        (COALESCE(f.home_yellow, 0) + COALESCE(f.away_yellow, 0)) AS yellow_cards,
        (COALESCE(f.home_red, 0) + COALESCE(f.away_red, 0)) AS red_cards,
        (COALESCE(f.home_fouls, 0) + COALESCE(f.away_fouls, 0)) AS fouls
    FROM {{ ref('fact_match') }} f
    JOIN {{ ref('dim_referee') }} dr ON f.referee_id = dr.referee_id

    UNION ALL

    SELECT
        f.referee_id,
        dr.referee_name_canonical,
        ds.era_label AS scope_key,
        (COALESCE(f.home_yellow, 0) + COALESCE(f.away_yellow, 0)) AS yellow_cards,
        (COALESCE(f.home_red, 0) + COALESCE(f.away_red, 0)) AS red_cards,
        (COALESCE(f.home_fouls, 0) + COALESCE(f.away_fouls, 0)) AS fouls
    FROM {{ ref('fact_match') }} f
    JOIN {{ ref('dim_referee') }} dr ON f.referee_id = dr.referee_id
    JOIN {{ ref('dim_season') }} ds ON f.season_id = ds.season_id
),
agg AS (
    SELECT
        referee_id,
        referee_name_canonical,
        scope_key,
        COUNT(*) AS matches_officiated,
        (COUNT(*) >= 20) AS eligible_min_sample,
        AVG(CAST(yellow_cards AS DOUBLE)) AS yellow_per_match,
        AVG(CAST(red_cards AS DOUBLE)) AS red_per_match,
        AVG(CAST(fouls AS DOUBLE)) AS fouls_per_match,
        SUM(CAST(yellow_cards + red_cards AS DOUBLE)) / NULLIF(SUM(CAST(fouls AS DOUBLE)), 0) AS cards_per_foul,
        STDDEV_SAMP(CAST(yellow_cards AS DOUBLE)) AS sd_yellow,
        STDDEV_SAMP(CAST(red_cards AS DOUBLE)) AS sd_red
    FROM ref_matches
    GROUP BY referee_id, referee_name_canonical, scope_key
),
scope_stats AS (
    SELECT
        scope_key,
        SUM(CASE WHEN eligible_min_sample THEN matches_officiated ELSE 0 END) AS total_eligible_matches,
        COUNT(*) FILTER (WHERE eligible_min_sample) AS k_groups,
        SUM(CASE WHEN eligible_min_sample THEN yellow_per_match * matches_officiated ELSE 0 END)
            / NULLIF(SUM(CASE WHEN eligible_min_sample THEN matches_officiated ELSE 0 END), 0) AS league_mean_yellow,
        SUM(CASE WHEN eligible_min_sample THEN red_per_match * matches_officiated ELSE 0 END)
            / NULLIF(SUM(CASE WHEN eligible_min_sample THEN matches_officiated ELSE 0 END), 0) AS league_mean_red,
        AVG(CASE WHEN eligible_min_sample THEN sd_yellow END) AS pooled_sd_yellow,
        AVG(CASE WHEN eligible_min_sample THEN sd_red END) AS pooled_sd_red
    FROM agg
    GROUP BY scope_key
),
with_limits AS (
    SELECT
        a.referee_id,
        a.referee_name_canonical,
        a.scope_key,
        a.matches_officiated,
        a.eligible_min_sample,
        a.yellow_per_match,
        a.red_per_match,
        a.fouls_per_match,
        a.cards_per_foul,
        s.league_mean_yellow,
        0.05 AS alpha,
        CASE
            WHEN a.eligible_min_sample AND s.total_eligible_matches > a.matches_officiated THEN
                s.league_mean_yellow - SQRT(2.0 * LN(GREATEST(s.k_groups, 2) / 0.025))
                * COALESCE(s.pooled_sd_yellow, 0)
                * SQRT(CAST(s.total_eligible_matches - a.matches_officiated AS DOUBLE) / (s.total_eligible_matches * a.matches_officiated))
            ELSE NULL
        END AS anom_ldl_yellow,
        CASE
            WHEN a.eligible_min_sample AND s.total_eligible_matches > a.matches_officiated THEN
                s.league_mean_yellow + SQRT(2.0 * LN(GREATEST(s.k_groups, 2) / 0.025))
                * COALESCE(s.pooled_sd_yellow, 0)
                * SQRT(CAST(s.total_eligible_matches - a.matches_officiated AS DOUBLE) / (s.total_eligible_matches * a.matches_officiated))
            ELSE NULL
        END AS anom_udl_yellow,
        CASE
            WHEN a.eligible_min_sample AND s.total_eligible_matches > a.matches_officiated THEN
                GREATEST(
                    0.0,
                    s.league_mean_red - SQRT(2.0 * LN(GREATEST(s.k_groups, 2) / 0.025))
                    * COALESCE(s.pooled_sd_red, 0)
                    * SQRT(CAST(s.total_eligible_matches - a.matches_officiated AS DOUBLE) / (s.total_eligible_matches * a.matches_officiated))
                )
            ELSE NULL
        END AS anom_ldl_red,
        CASE
            WHEN a.eligible_min_sample AND s.total_eligible_matches > a.matches_officiated THEN
                s.league_mean_red + SQRT(2.0 * LN(GREATEST(s.k_groups, 2) / 0.025))
                * COALESCE(s.pooled_sd_red, 0)
                * SQRT(CAST(s.total_eligible_matches - a.matches_officiated AS DOUBLE) / (s.total_eligible_matches * a.matches_officiated))
            ELSE NULL
        END AS anom_udl_red
    FROM agg a
    JOIN scope_stats s ON a.scope_key = s.scope_key
)
SELECT
    referee_id,
    referee_name_canonical,
    scope_key,
    matches_officiated,
    eligible_min_sample,
    yellow_per_match,
    red_per_match,
    fouls_per_match,
    cards_per_foul,
    league_mean_yellow,
    anom_ldl_yellow,
    anom_udl_yellow,
    anom_ldl_red,
    anom_udl_red,
    alpha,
    CASE
        WHEN NOT eligible_min_sample THEN 'insufficient_sample'
        WHEN yellow_per_match > anom_udl_yellow OR red_per_match > anom_udl_red THEN 'above_udl'
        WHEN yellow_per_match < anom_ldl_yellow THEN 'below_ldl'
        ELSE 'within_limits'
    END AS anom_status
FROM with_limits
