# 🔎 DB-02 · Query Needs
> Product dashboard (`04`) read requirements mapped to `contracts/serving.yaml` (`AP-04`, principal `svc_bi`).

| ID | Charts | Serving View (`gold.*`) | Filters | Aggregation / Query Pattern | Target Latency (p95) | Status |
|---|---|---|---|---|---|---|
| QN-01 | C-01..C-03 | `gold.bq1_match_outliers` | `season_id`, `era_display`, `outlier_tier_5`, `outlier_reason_5_display`, `home_team_name`, `away_team_name`, `referee_name`, `derby_label` | `COUNT(*)`, `SUM(is_multi_axis_5)`, dynamic 5-axis `%` share (`DS-01` + `DS-02`) | `<= 1s` | active |
| QN-02 | C-04, C-05 | `gold.bq1_match_outliers` | `is_multi_axis_5 = TRUE` (club unpivot + sorted 5-axis combinations) | Top-12 club breakdown (`Goals or Shots`, `Cards`, `Includes Market Upset`) and sorted `[2x]`/`[3x]` 5-axis combinations | `<= 1s` | active |
| QN-03 | C-06..C-09 | `gold.bq1_match_outliers` | `is_multi_axis_5 OR is_upset_outlier` (`412` cross-source bubble), `is_multi_axis_5` (`173` on-pitch bubbles), Top 15 by `outlier_rank_5` (heatmap) | Cross-source `multi_axis_score` vs `z_upset`, paired on-pitch bubbles, and 5-axis heatmap unpivot (`75` cells with scorelines) | `<= 1s` | active |
| QN-04 | C-10..C-12 | `gold.bq1_match_outliers` | `is_multi_axis_5 = TRUE` (seasonal) + native filters | Seasonal 5-axis count by era (`6.65` avg), era rate % (`1.75%` avg), and calendar-month rate (`season_month`) | `<= 1s` | active |
| QN-05 | C-13 | `gold.bq1_match_outliers` | Native filters + table search | Raw top-500 rows ordered by `outlier_rank_5 ASC` (scoreline, referee, derby, implied win %, odds source, 5 Z-scores) | `<= 1s` | active |
| QN-06 | C-14 | `gold.dataset_meta` | `table_name = 'gold.bq1_match_outliers'` | Single-row freshness & coverage lookup (`last_updated_ts`, `row_count`, `seasons_covered`, `xg_non_null_pct`) | `<= 1s` | active |
| QN-07 | P2 (BQ-2) | `gold.bq2_referee_anom` | `scope_key`, `eligible_min_sample`, `anom_status` | Referee card/foul rates vs `anom_ldl_*` / `anom_udl_*` decision limits | `<= 1s` | planned |
| QN-08 | P3 (BQ-3) | `gold.bq3_team_cusum` | `team_name_canonical`, `season_id`, `is_caretaker`, `break_near_manager_change` | Chronological team CUSUM traces overlaid with `DS-08` manager changes | `<= 2s` | planned |
| QN-09 | P4 (BQ-4) | `gold.bq4_home_advantage_sprt` | `season_id`, `era_label`, `sprt_mode`, `crowd_regime`, `is_derby` | Sequential `cum_llr` vs `bound_a` / `bound_b` and `home_advantage_index` | `<= 2s` | planned |
