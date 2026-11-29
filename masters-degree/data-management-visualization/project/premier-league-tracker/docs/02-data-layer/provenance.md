# 🔍 DL-04 · Provenance & Lineage

## 🏷️ Cột provenance bắt buộc (bronze → gold)
| Cột | Kiểu | Ý nghĩa |
|---|---|---|
| `_source_id` | string | ID nguồn trong DL-01 (vd `DS-01`) |
| `_ingested_at` | timestamp UTC | Thời điểm ingest |
| `_run_id` | string | ID lần chạy job tạo ra record |
| `_schema_version` | string | Version contract DL-02 dùng để validate |
| `_event_ts` | timestamp UTC | Thời điểm sự kiện / `kickoff_time` (batch và Phase 2 stream) |

## 🌿 Lineage
- Đơn vị lineage = Iceberg table trong AP-03 (`contracts/datasets.yaml`) + `dbt docs` + Iceberg `$snapshots`.
- Mỗi lần chạy, Dagster/job ghi 1 **run record** vào `ops.pipeline_runs`: `run_id, job, inputs[], outputs[], started_at, ended_at, status, records_in, records_out` (envelope ở DL-06).
- Graph: TODO — `dbt docs` DAG + AP-03 (`contracts/datasets.yaml`) + run records.
