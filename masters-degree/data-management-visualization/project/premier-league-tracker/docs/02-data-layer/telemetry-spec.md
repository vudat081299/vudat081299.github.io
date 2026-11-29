# 📡 DL-06 · Telemetry Spec
> 02 định nghĩa cần đo gì → 03 emit và expose qua bảng Iceberg `ops.*` (`contracts/serving.yaml`) → 02 trực quan hoá ở DL-07 (Apache Superset · `bi/superset/ops/`).

## ✉️ Envelope
`ts, run_id, job, layer, dataset, metric, value, unit, labels{}` — 1 record / metric / lần đo.

## 📊 Danh mục metric
| Nhóm | Metric | Đơn vị | Emit bởi | Tần suất |
|---|---|---|---|---|
| Hệ thống · hardware | `cpu_pct`, `mem_pct`, `disk_pct` theo container | % | infra exporter | 30s |
| Hệ thống · software | `job_duration_s`, `job_status`, `retry_count` | s · enum · count | Dagster / mỗi job | mỗi run |
| Data flow | `records_in`, `records_out`, `records_rejected` theo stage | count | mỗi job | mỗi run |
| Stream I/O (Phase 2) | `consumer_lag`, `throughput_msg_s`, `e2e_latency_s` (M-900) | msg · msg/s · s | Phase 2 streaming job | 30s |
| Data KPI | `freshness_min` theo dataset, `dq_pass_rate` | phút · % | DQ job | mỗi run |
| Business / product KPI | `matches_covered_pct`, `players_tracked`, TODO | % · count | batch job | daily |

Ngưỡng alert lấy từ NFR (PF-02).
