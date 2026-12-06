WITH modes AS (
    SELECT 'decisive_only' AS sprt_mode, TRUE AS exclude_draws, 0.50 AS h0_p, 0.60 AS h1_p
    UNION ALL
    SELECT 'all_matches' AS sprt_mode, FALSE AS exclude_draws, 0.42 AS h0_p, 0.50 AS h1_p
),
matches_with_mode AS (
    SELECT
        f.season_id,
        ds.era_label,
        m.sprt_mode,
        f.match_id,
        f.match_date,
        f.kickoff_ts,
        (f.result = 'H') AS is_home_win,
        (f.result = 'D') AS is_draw,
        -- from silver crowd_regime (match date windows), never attendance (REQ-07); 'limited' is its own group (Q-03)
        f.crowd_regime,
        f.is_closed_doors,
        f.is_derby,
        f.attendance,
        m.h0_p,
        m.h1_p,
        m.exclude_draws,
        CASE
            WHEN m.exclude_draws AND f.result = 'D' THEN 0.0
            WHEN f.result = 'H' THEN LN(m.h1_p / m.h0_p)
            ELSE LN((1.0 - m.h1_p) / (1.0 - m.h0_p))
        END AS llr_step,
        CASE
            WHEN m.exclude_draws AND f.result = 'D' THEN NULL
            WHEN f.result = 'H' THEN 1.0
            ELSE 0.0
        END AS trial_outcome
    FROM {{ ref('fact_match') }} f
    JOIN {{ ref('dim_season') }} ds ON f.season_id = ds.season_id
    CROSS JOIN modes m
),
ordered AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY season_id, sprt_mode
            ORDER BY match_date, kickoff_ts, match_id
        ) AS match_seq,
        SUM(llr_step) OVER (
            PARTITION BY season_id, sprt_mode
            ORDER BY match_date, kickoff_ts, match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cum_llr,
        AVG(trial_outcome) OVER (
            PARTITION BY season_id, sprt_mode
            ORDER BY match_date, kickoff_ts, match_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS rolling_home_win_rate,
        LN((1.0 - 0.10) / 0.05) AS bound_a,
        LN(0.10 / (1.0 - 0.05)) AS bound_b
    FROM matches_with_mode
)
SELECT
    season_id,
    era_label,
    sprt_mode,
    match_id,
    match_date,
    match_seq,
    is_home_win,
    is_draw,
    crowd_regime,
    is_closed_doors,
    is_derby,
    attendance,
    h0_p,
    h1_p,
    exclude_draws,
    llr_step,
    cum_llr,
    bound_a,
    bound_b,
    CASE
        WHEN cum_llr >= bound_a THEN 'accept_h1_home_adv'
        WHEN cum_llr <= bound_b THEN 'accept_h0_no_adv'
        ELSE 'continue'
    END AS sprt_decision,
    rolling_home_win_rate,
    (rolling_home_win_rate - h0_p) AS home_advantage_index
FROM ordered
