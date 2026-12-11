# 🎨 DB-01 · Dashboard Spec (Apache Superset)
> Status: active (BQ-1 implemented; BQ-2..BQ-4 planned) · Contract: [`AGENTS.md`](AGENTS.md)

## 📏 General Conventions
- **Serving isolation:** Every product dashboard reads ONLY `gold.*` Iceberg marts via `EPL Lakehouse (svc_bi)` (`duckdb:///:memory:` attached to Polaris as `svc_bi`; `bronze.*` and `silver.*` denied; SQL Lab disabled).
- **Mandatory header disclosure:** Every page displays freshness (`last_updated_ts`), season coverage (`seasons_covered`), row count, and `active_caveats` from `gold.dataset_meta`.
- **Observational register:** Every chart pairs one business question with explicit methodological and data-quality caveats (`DQI-xx`, `L-xx`), avoiding causal claims.
- **Accessibility:** WCAG AA contrast with Okabe-Ito colorblind-safe categorical palette (`#0072B2`, `#56B4E9`, `#E69F00`, `#D55E00`, `#009E73`, `#999999`), never relying on color alone.

## 🖥️ Pages (4-Act Narrative)
| Page | Business Question | Target Users | Serving Views (`AP-04`) | Bundle | Status |
|---|---|---|---|---|---|
| P1 · BQ-1 Match Outliers | Which individual matches are statistically anomalous across multiple dimensions simultaneously? | Broadcasters, journalists, analysts | `gold.bq1_match_outliers`, `gold.dataset_meta` | `bi/superset/product/bq1_match_outliers/` (`bq1-match-outliers`) | active |
| P2 · BQ-2 Referee ANOM | Do individual referees issue cards at rates differing significantly from the league mean? | PGMOB, analysts | `gold.bq2_referee_anom`, `gold.dataset_meta` | `bi/superset/product/bq2_referee_anom/` | planned |
| P3 · BQ-3 Team/Manager CUSUM | When did a club's performance structurally shift, and did it coincide with a manager change? | Club analysts | `gold.bq3_team_cusum`, `gold.dataset_meta` | `bi/superset/product/bq3_team_cusum/` | planned |
| P4 · BQ-4 Home Advantage SPRT | Is home advantage statistically real, and did it disappear in the 2020-21 closed-doors season? | League, broadcasters, analysts | `gold.bq4_home_advantage_sprt`, `gold.dataset_meta` | `bi/superset/product/bq4_home_advantage_sprt/` | planned |

## 📈 P1 · BQ-1 Match Outlier Detection Charts (`bq1-match-outliers`)

Structured as a **4-section multi-source flow** combining `DS-01` (Zenodo on-pitch match stats) and `DS-02` (Football-Data.co.uk pre-match bookmaker odds, 9,880/9,880 matched via `silver.fact_match_odds`): Overview & KPIs -> Section 1 Club Breakdown & 5-Axis Stat Combinations -> Section 2 On-Pitch Score vs. Market Upset, Paired Stat Maps & Top-15 5-Stat Heatmap -> Section 3 Season, Era, Monthly, Derby & Crowd Patterns -> Section 4 Searchable Top-500 Table -> Method, Freshness & Caveats Footer.

**Native filters** (applied across analytical charts over `gold.bq1_match_outliers`; excluded from all-time summary cards `C-04`, `C-09`, and `C-14` governance metadata): `Season` (`season_id`), `Era` (`era_display`), `Flagged Stats` (`outlier_tier_5`), `Stat Combination` (`outlier_reason_5_display`), `Home Team` (`home_team_name`), `Away Team` (`away_team_name`), `Referee` (`referee_name`), `Derby Match` (`derby_label`).

| ID | Section | Chart | Question Answered | View (`gold.*`) | Superset Viz | Caveats |
|---|---|---|---|---|---|---|
| C-01 | Overview | Total Matches | Total matches evaluated under active filters (`9,880` unfiltered; 100% matched across `DS-01` + `DS-02`) | `gold.bq1_match_outliers` | `big_number_total` | `DS-01`, `DS-02` (`DQ-031`) |
| C-02 | Overview | 5-Axis Outliers | Count of matches flagged on >=2 of 5 stats (`173`: `139` on-pitch + `34` single-stat market upsets) | `gold.bq1_match_outliers` | `big_number_total` | `DQI-008`, `DQI-014` |
| C-03 | Overview | Outlier Share (%) | Dynamic % of selected matches flagged on >=2 of 5 stats (`1.75%` overall; `3.42%` in `2020-21`) | `gold.bq1_match_outliers` | `big_number_total` | Filter-responsive (`DQI-008`) |
| C-04 | Sec 1 | Top 12 Clubs in 5-Axis Outliers | Which clubs appear most in 5-axis outliers (`Arsenal` 26, `Man City` 26, `Chelsea` 22 with 10 market upsets)? | `gold.bq1_match_outliers` (virtual unpivot) | `echarts_timeseries_bar` | Top 12 clubs by raw appearances across 26 seasons |
| C-05 | Sec 1 | Most Common Stat Combinations (173 Matches) | Which `[2x]` and `[3x]` combinations across all 5 stats trigger together? | `gold.bq1_match_outliers` | `echarts_timeseries_bar` | `z_shots_xg` = shots on target, no xG (`DQI-008`) |
| C-06 | Sec 2 | On-Pitch Score (DS-01) vs. Market Upset (DS-02) | How do on-pitch extremes compare to pre-match odds (`5` games hit both, `34` stat+upset pairs, `134` on-pitch only, `239` pure shocks)? | `gold.bq1_match_outliers` | `bubble_v2` | Plots `412` notable matches (`is_multi_axis_5 OR is_upset_outlier`); paired with spotlight card |
| C-07 | Sec 2 | Goals vs. Cards Z-Scores (173 Matches) | How do Goals and Weighted Cards separate the 173 five-axis outliers? | `gold.bq1_match_outliers` | `bubble_v2` | Plots `173` five-axis outliers (`z_goals` vs `z_cards`); threshold `|z| >= 2.0` |
| C-08 | Sec 2 | Shots on Target vs. Fouls Z-Scores (173 Matches) | How do Shots on Target and Fouls separate high-shot clean games from high-foul matches? | `gold.bq1_match_outliers` | `bubble_v2` | Completes all 4 on-pitch stats across `173` matches |
| C-09 | Sec 2 | Top 15 Ranked Matches Across All 5 Stats | How do all 5 stats (`Goals`, `SoT`, `Cards`, `Fouls`, `Upset`) behave for the top 15 matches? | `gold.bq1_match_outliers` (virtual unpivot) | `heatmap_v2` | `75` cells with exact scorelines; paired with low-scoring vs 10-goal examples |
| C-10 | Sec 3 | 5-Axis Outliers by Season (2000/01 to 2025/26) | How many 5-axis outliers occurred per season and era (dashed `6.65` avg; peaks `2020/21` 13, `2013/14` 12)? | `gold.bq1_match_outliers` | `echarts_timeseries_bar` | Within-season scaling (`DQI-014`) |
| C-11 | Sec 3 | Outlier Rate (%) by Era | How did 5-axis rates compare across eras (`2.63%` VAR restart, `3.42%` COVID) vs `1.75%` avg? | `gold.bq1_match_outliers` | `echarts_timeseries_bar` | `L-01`; season counts `(1s)/(5s)/(18s)` explicit |
| C-12 | Sec 3 | Outlier Rate (%) by Month of the Season | How do 5-axis rates vary from August to May (`2.40%` Aug-Oct, `1.91%` Dec vs `1.22%` Mar-Apr)? | `gold.bq1_match_outliers` | `echarts_timeseries_bar` | Paired with Derby (`2.16%` vs `1.71%`) & crowd regime notes |
| C-13 | Sec 4 | Top 500 Ranked Matches | Which specific matches rank highest, with exact scorelines, referee, derby, implied win %, odds source, and all 5 Z-scores? | `gold.bq1_match_outliers` | `table` | Top 500 by `outlier_rank_5`; `L-01` observational |
| C-14 | Footer | Dataset Freshness & Coverage (`gold.dataset_meta`) | Live update timestamp, row count, season span, raw xG coverage paired with `DS-01`+`DS-02`/`DQI-008`/`DQI-014`/`L-01` notes | `gold.dataset_meta` | `table` | Governance footer (Rule 3) |
