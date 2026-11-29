# 🎨 DB-01 · Dashboard Spec
> Status: draft · Contract: `AGENTS.md`

## 📏 Quy ước chung
- Header mỗi page: **freshness** + **coverage**.
- Mỗi chart: 1 câu hỏi, 1 caveat ngắn — 📐 cách đo · 🕳️ thiếu dữ liệu · 🔗 tương quan ≠ nhân quả.
- Mặc định per-90; filter chung: season, team, position, min minutes.

## 🖥️ Pages
| Page | Mục tiêu | Persona (PF-01) | View (AP-04) |
|---|---|---|---|
| P1 · Overview | Bức tranh tổng giải | TODO | TODO |
| P2 · Player profile | Phong độ 1 cầu thủ theo thời gian (UC-01) | TODO | player_form_batch |
| P3 · Anomalies | Cầu thủ / trận bất thường (UC-02) | TODO | TODO |
| P4 · Live (Phase 2) | Trận đang diễn ra (Phase 2 speed layer) | TODO | match_live |

## 📈 Charts
| ID | Page | Câu hỏi | Metric (PF-03) | View (AP-04) | Loại chart | Caveat |
|---|---|---|---|---|---|---|
| C-01 | P2 | TODO | M-001 | player_form_batch | line | TODO |
