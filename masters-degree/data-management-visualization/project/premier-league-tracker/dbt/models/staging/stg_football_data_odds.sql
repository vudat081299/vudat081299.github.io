-- Staging model for DS-02 (football-data.co.uk historical EPL results & pre-match bookmaker odds).
-- Extracts best-available 3-way odds (market average first, then bookmaker fallback) and computes
-- vig-normalized implied probabilities and Shannon surprisal (-log2(p_actual)) in bits.
WITH raw_src AS (
    SELECT * FROM {{ source('bronze', 'football_data_odds_raw') }}
),
normalized AS (
    SELECT
        CASE
            WHEN LENGTH(TRIM(season_code)) = 4 AND REGEXP_MATCHES(TRIM(season_code), '^\d{4}$')
            THEN CONCAT('20', SUBSTR(TRIM(season_code), 1, 2), '-', SUBSTR(TRIM(season_code), 3, 2))
            ELSE TRIM(season_code)
        END AS season_id,
        CASE
            WHEN LENGTH(SPLIT_PART(TRIM("Date"), '/', 3)) = 2
            THEN TRY_STRPTIME(TRIM("Date"), '%d/%m/%y')::DATE
            ELSE TRY_STRPTIME(TRIM("Date"), '%d/%m/%Y')::DATE
        END AS match_date,
        CASE TRIM(HomeTeam)
            WHEN 'Nott''m Forest' THEN 'Nottingham'
            WHEN 'Sheffield United' THEN 'Sheffield'
            ELSE TRIM(HomeTeam)
        END AS home_team_mapped,
        CASE TRIM(AwayTeam)
            WHEN 'Nott''m Forest' THEN 'Nottingham'
            WHEN 'Sheffield United' THEN 'Sheffield'
            ELSE TRIM(AwayTeam)
        END AS away_team_mapped,
        CAST(FTHG AS INTEGER) AS fthg,
        CAST(FTAG AS INTEGER) AS ftag,
        UPPER(TRIM(FTR)) AS ftr,
        -- Candidate 3-way odds triples (typed cols + extra_json)
        TRY_CAST(json_extract_string(extra_json, '$.AvgH') AS DOUBLE) AS avg_h,
        TRY_CAST(json_extract_string(extra_json, '$.AvgD') AS DOUBLE) AS avg_d,
        TRY_CAST(json_extract_string(extra_json, '$.AvgA') AS DOUBLE) AS avg_a,
        TRY_CAST(json_extract_string(extra_json, '$.BbAvH') AS DOUBLE) AS bbav_h,
        TRY_CAST(json_extract_string(extra_json, '$.BbAvD') AS DOUBLE) AS bbav_d,
        TRY_CAST(json_extract_string(extra_json, '$.BbAvA') AS DOUBLE) AS bbav_a,
        CAST(B365H AS DOUBLE) AS b365_h,
        CAST(B365D AS DOUBLE) AS b365_d,
        CAST(B365A AS DOUBLE) AS b365_a,
        TRY_CAST(json_extract_string(extra_json, '$.WHH') AS DOUBLE) AS wh_h,
        TRY_CAST(json_extract_string(extra_json, '$.WHD') AS DOUBLE) AS wh_d,
        TRY_CAST(json_extract_string(extra_json, '$.WHA') AS DOUBLE) AS wh_a,
        TRY_CAST(json_extract_string(extra_json, '$.IWH') AS DOUBLE) AS iw_h,
        TRY_CAST(json_extract_string(extra_json, '$.IWD') AS DOUBLE) AS iw_d,
        TRY_CAST(json_extract_string(extra_json, '$.IWA') AS DOUBLE) AS iw_a,
        TRY_CAST(json_extract_string(extra_json, '$.LBH') AS DOUBLE) AS lb_h,
        TRY_CAST(json_extract_string(extra_json, '$.LBD') AS DOUBLE) AS lb_d,
        TRY_CAST(json_extract_string(extra_json, '$.LBA') AS DOUBLE) AS lb_a,
        TRY_CAST(json_extract_string(extra_json, '$.GBH') AS DOUBLE) AS gb_h,
        TRY_CAST(json_extract_string(extra_json, '$.GBD') AS DOUBLE) AS gb_d,
        TRY_CAST(json_extract_string(extra_json, '$.GBA') AS DOUBLE) AS gb_a,
        TRY_CAST(json_extract_string(extra_json, '$.SBH') AS DOUBLE) AS sb_h,
        TRY_CAST(json_extract_string(extra_json, '$.SBD') AS DOUBLE) AS sb_d,
        TRY_CAST(json_extract_string(extra_json, '$.SBA') AS DOUBLE) AS sb_a,
        CAST(PSH AS DOUBLE) AS ps_h,
        CAST(PSD AS DOUBLE) AS ps_d,
        CAST(PSA AS DOUBLE) AS ps_a,
        _source_id,
        _ingested_at,
        _run_id,
        _schema_version,
        _source_row_num
    FROM raw_src
),
selected_odds AS (
    SELECT
        CONCAT(season_id, '_', {{ slugify('home_team_mapped') }}, '_', {{ slugify('away_team_mapped') }}) AS match_id,
        season_id,
        match_date,
        {{ slugify('home_team_mapped') }} AS home_team_id,
        {{ slugify('away_team_mapped') }} AS away_team_id,
        fthg,
        ftag,
        ftr,
        CASE
            WHEN avg_h > 1.0 AND avg_d > 1.0 AND avg_a > 1.0 THEN 'Avg'
            WHEN bbav_h > 1.0 AND bbav_d > 1.0 AND bbav_a > 1.0 THEN 'BbAv'
            WHEN b365_h > 1.0 AND b365_d > 1.0 AND b365_a > 1.0 THEN 'B365'
            WHEN wh_h > 1.0 AND wh_d > 1.0 AND wh_a > 1.0 THEN 'WH'
            WHEN iw_h > 1.0 AND iw_d > 1.0 AND iw_a > 1.0 THEN 'IW'
            WHEN lb_h > 1.0 AND lb_d > 1.0 AND lb_a > 1.0 THEN 'LB'
            WHEN gb_h > 1.0 AND gb_d > 1.0 AND gb_a > 1.0 THEN 'GB'
            WHEN sb_h > 1.0 AND sb_d > 1.0 AND sb_a > 1.0 THEN 'SB'
            WHEN ps_h > 1.0 AND ps_d > 1.0 AND ps_a > 1.0 THEN 'PS'
            ELSE NULL
        END AS odds_source,
        CASE
            WHEN avg_h > 1.0 AND avg_d > 1.0 AND avg_a > 1.0 THEN avg_h
            WHEN bbav_h > 1.0 AND bbav_d > 1.0 AND bbav_a > 1.0 THEN bbav_h
            WHEN b365_h > 1.0 AND b365_d > 1.0 AND b365_a > 1.0 THEN b365_h
            WHEN wh_h > 1.0 AND wh_d > 1.0 AND wh_a > 1.0 THEN wh_h
            WHEN iw_h > 1.0 AND iw_d > 1.0 AND iw_a > 1.0 THEN iw_h
            WHEN lb_h > 1.0 AND lb_d > 1.0 AND lb_a > 1.0 THEN lb_h
            WHEN gb_h > 1.0 AND gb_d > 1.0 AND gb_a > 1.0 THEN gb_h
            WHEN sb_h > 1.0 AND sb_d > 1.0 AND sb_a > 1.0 THEN sb_h
            WHEN ps_h > 1.0 AND ps_d > 1.0 AND ps_a > 1.0 THEN ps_h
            ELSE NULL
        END AS odds_home,
        CASE
            WHEN avg_h > 1.0 AND avg_d > 1.0 AND avg_a > 1.0 THEN avg_d
            WHEN bbav_h > 1.0 AND bbav_d > 1.0 AND bbav_a > 1.0 THEN bbav_d
            WHEN b365_h > 1.0 AND b365_d > 1.0 AND b365_a > 1.0 THEN b365_d
            WHEN wh_h > 1.0 AND wh_d > 1.0 AND wh_a > 1.0 THEN wh_d
            WHEN iw_h > 1.0 AND iw_d > 1.0 AND iw_a > 1.0 THEN iw_d
            WHEN lb_h > 1.0 AND lb_d > 1.0 AND lb_a > 1.0 THEN lb_d
            WHEN gb_h > 1.0 AND gb_d > 1.0 AND gb_a > 1.0 THEN gb_d
            WHEN sb_h > 1.0 AND sb_d > 1.0 AND sb_a > 1.0 THEN sb_d
            WHEN ps_h > 1.0 AND ps_d > 1.0 AND ps_a > 1.0 THEN ps_d
            ELSE NULL
        END AS odds_draw,
        CASE
            WHEN avg_h > 1.0 AND avg_d > 1.0 AND avg_a > 1.0 THEN avg_a
            WHEN bbav_h > 1.0 AND bbav_d > 1.0 AND bbav_a > 1.0 THEN bbav_a
            WHEN b365_h > 1.0 AND b365_d > 1.0 AND b365_a > 1.0 THEN b365_a
            WHEN wh_h > 1.0 AND wh_d > 1.0 AND wh_a > 1.0 THEN wh_a
            WHEN iw_h > 1.0 AND iw_d > 1.0 AND iw_a > 1.0 THEN iw_a
            WHEN lb_h > 1.0 AND lb_d > 1.0 AND lb_a > 1.0 THEN lb_a
            WHEN gb_h > 1.0 AND gb_d > 1.0 AND gb_a > 1.0 THEN gb_a
            WHEN sb_h > 1.0 AND sb_d > 1.0 AND sb_a > 1.0 THEN sb_a
            WHEN ps_h > 1.0 AND ps_d > 1.0 AND ps_a > 1.0 THEN ps_a
            ELSE NULL
        END AS odds_away,
        _source_id,
        _ingested_at,
        _run_id,
        _schema_version,
        _source_row_num
    FROM normalized
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY season_id, {{ slugify('home_team_mapped') }}, {{ slugify('away_team_mapped') }}
        ORDER BY _ingested_at DESC, _source_row_num DESC
    ) = 1
),
probs AS (
    SELECT
        *,
        (1.0 / odds_home) + (1.0 / odds_draw) + (1.0 / odds_away) AS inv_odds_sum
    FROM selected_odds
)
SELECT
    match_id,
    season_id,
    match_date,
    home_team_id,
    away_team_id,
    fthg,
    ftag,
    ftr,
    odds_source,
    odds_home,
    odds_draw,
    odds_away,
    (inv_odds_sum - 1.0) AS bookmaker_overround,
    (1.0 / odds_home) / NULLIF(inv_odds_sum, 0) AS implied_prob_home,
    (1.0 / odds_draw) / NULLIF(inv_odds_sum, 0) AS implied_prob_draw,
    (1.0 / odds_away) / NULLIF(inv_odds_sum, 0) AS implied_prob_away,
    CASE ftr
        WHEN 'H' THEN (1.0 / odds_home) / NULLIF(inv_odds_sum, 0)
        WHEN 'D' THEN (1.0 / odds_draw) / NULLIF(inv_odds_sum, 0)
        WHEN 'A' THEN (1.0 / odds_away) / NULLIF(inv_odds_sum, 0)
        ELSE NULL
    END AS implied_prob_actual,
    CASE ftr
        WHEN 'H' THEN -LOG2((1.0 / odds_home) / NULLIF(inv_odds_sum, 0))
        WHEN 'D' THEN -LOG2((1.0 / odds_draw) / NULLIF(inv_odds_sum, 0))
        WHEN 'A' THEN -LOG2((1.0 / odds_away) / NULLIF(inv_odds_sum, 0))
        ELSE NULL
    END AS upset_surprisal,
    CASE
        WHEN ftr = 'H' AND odds_home > odds_away THEN TRUE
        WHEN ftr = 'A' AND odds_away > odds_home THEN TRUE
        ELSE FALSE
    END AS is_underdog_win,
    _source_id,
    _ingested_at,
    _run_id,
    _schema_version,
    _source_row_num
FROM probs
