# 📡 DL-06 · Telemetry Spec

> Khuôn: `project/premier-league-tracker/docs/02-data-layer/telemetry-spec.md`. 02 định nghĩa cần đo gì → 03 (BE)
> ghi vào bảng Iceberg `ops.*` → 02 vẽ ở DL-07 (dashboard "EPL data health"). Bảng dưới ghi metric nào đã có bảng
> thật trong starter, metric nào BE còn phải ghi.

## ✉️ Envelope

Starter dùng bảng rộng, một dòng mỗi lần đo, thay cho envelope dài `ts, run_id, job, layer, dataset, metric, value, unit, labels{}`.
Hai cách tương đương; giữ bảng rộng vì Superset vẽ thẳng được. Muốn envelope dài thì BE thêm một view `ops.metrics_long`.

## 📊 Danh mục metric

| Nhóm | Metric | Bảng (đã có trong starter) | Ghi bởi | Tần suất |
|---|---|---|---|---|
| Hệ thống · software | `job_duration_s`, `job_status` | `ops.pipeline_runs` (`seconds`, một dòng mỗi asset; asset đỏ không có dòng) | mọi asset Dagster | mỗi run |
| Data flow | `records_in`, `records_out`, `records_rejected` | `ops.ingest_checks` (`rows_in`, `rows_bronze`, `rows_rejected`); `ops.pipeline_runs.rows_out` | `bronze_zenodo_matches`; mọi asset | mỗi run |
| Data KPI | `dq_pass_rate`, vi phạm theo luật | `ops.dq_results` (một dòng mỗi luật DL-05) | `dq_gate` | mỗi run |
| Data KPI | xG dùng được theo mùa (DQ-301) | `gold.dq_xg_seasons` | `dq_gate` | mỗi run |
| Lưu trữ | snapshot, file trước / sau, file mồ côi | `ops.iceberg_maintenance` | `iceberg_maintenance` | mỗi run |
| Data KPI | `freshness_min` theo dataset | chưa có: BE tính từ `max(_ingested_at)` của bronze | BE | mỗi run |
| Hệ thống · hardware | `cpu_pct`, `mem_pct` theo container | chưa có: ngoài phạm vi starter (đo tay bằng `docker stats`, ghi ở `infra/README.md`) | — | — |
| Stream I/O (Phase 2) | `consumer_lag`, `throughput_msg_s`, `e2e_latency_s` | theo phần luồng của starter (`infra/README.md`, mục Luồng) | job luồng | 30 s |
| Product KPI | `matches_covered_pct` | tính được: `count(silver.fact_match) / 9880` | — | mỗi run |

## 🚨 Ngưỡng

| Metric | Ngưỡng | Hành động |
|---|---|---|
| luật DQ `error` | > 0 vi phạm | dừng trước gold (WAP), báo luật nào |
| `rows_rejected` | > 0 | xem `quarantine.zenodo_matches_rejected` |
| `rows_in` | ≠ 9,880 khi SHA-256 không đổi | lỗi nạp |
| `gold_audit` | đỏ | `gold.*` giữ snapshot cũ; không promote |
| file sống mỗi bảng sau bảo trì | > 1 | bảo trì không chạy hay lỗi |

Ngưỡng độ trễ (NFR-01, NFR-02) do nhóm BQ chốt trong PF-02; chưa có số.
