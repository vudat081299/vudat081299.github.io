# 📋 PF-02 · Requirements
> Status: draft · Contract: `AGENTS.md`

## 🧩 Functional
| ID | Requirement | Use case | Ưu tiên | Bằng chứng nghiệm thu |
|---|---|---|---|---|
| FR-01 | TODO | UC-01 | Must | DB-01 · chart C-xx |

## ⚡ Non-functional
| ID | Requirement | Target | Đo bằng (DL-06) |
|---|---|---|---|
| NFR-01 | Độ trễ speed layer — Phase 2 (event → serving view) | TODO (vd ≤ 60s) | `e2e_latency_s` |
| NFR-02 | Freshness của batch view | TODO (vd ≤ 24h) | `freshness_min` |
| NFR-03 | Volume tối thiểu | TODO | DL-01 cột `v3` |

## 🔗 Traceability với đề bài
| Yêu cầu đề bài | Bằng chứng | Module |
|---|---|---|
| Kiến trúc Open Lakehouse Medallion (Phase 1) + Lakehouse Lambda speed layer (Phase 2) | AP-01, AP-05 | 03 |
| Dữ liệu đạt 3V (volume · velocity · variety) | DL-01 (`contracts/sources.yaml`) | 02 |
| Dashboard trực quan hoá (Apache Superset) | DB-01, DB-03 (`bi/superset/product/`) | 04 |
| Thống kê + ML/AI | PF-03 (`contracts/metrics.yaml`), AP-05 (`dbt/models/gold/`, `pipelines/analytics/`) | 01, 03 |
| Bài toán: xu hướng (2.1), bất thường (2.2) | PF-01 UC-01, UC-02 | 01 |
