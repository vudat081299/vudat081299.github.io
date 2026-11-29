# 🧩 DL-03 · Data Model
> Tên bảng phải khớp AP-03 (`contracts/datasets.yaml`, Polaris Iceberg catalog `epl_lakehouse`).

| Bảng | Grain (1 dòng =) | Primary key | Join | Status |
|---|---|---|---|---|
| `silver.dim_player` | 1 cầu thủ | `player_id` | — | draft |
| `silver.dim_team` | 1 đội | `team_id` | — | draft |
| `silver.fact_match` | 1 trận | `match_id` | `team_id` (home/away) | draft |
| `silver.fact_player_match_stats` | 1 cầu thủ × 1 trận | (`player_id`, `match_id`) | dim_player, fact_match | draft |
| `silver.fact_match_event` | 1 sự kiện trong trận (batch JSON / Phase 2 stream) | `event_id` | `match_id`, `player_id` | draft |
| `gold.player_form` | 1 cầu thủ × 1 trận, rolling N trận | (`player_id`, `match_id`) | fact_player_match_stats | draft |
| `gold.player_anomaly` | 1 cầu thủ × 1 trận bị flag | (`player_id`, `match_id`) | player_form | draft |

## 🔗 Entity resolution
TODO — cách map ID giữa các nguồn về `player_id` / `team_id` canonical (Q-03).
