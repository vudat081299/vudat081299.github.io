# 🔍 DL-04 · Provenance & Lineage

> Khuôn: `project/premier-league-tracker/docs/02-data-layer/provenance.md`. Lấy từ starter:
> `pipelines/ingestion/zenodo_matches.py` (cột nguồn gốc), `pipelines/transform/silver.py` (`PROVENANCE`),
> `orchestration/definitions.py` (`record`, `run_id`), `docs/data-model.md` (sơ đồ lineage).

## 🏷️ Cột provenance bắt buộc (bronze → silver)

| Cột | Kiểu | Ý nghĩa | Có ở |
|---|---|---|---|
| `_source_id` | string | ID nguồn trong DL-01 (`DS-01`) | `bronze.zenodo_matches_raw`, `silver.fact_match` |
| `_ingested_at` | timestamp UTC (ISO string) | lúc nạp | mọi bảng bronze, `silver.fact_match` |
| `_run_id` | string | Dagster `run_id` của lượt tạo dòng (`run_local`: id 12 ký tự) | mọi bảng bronze, `silver.fact_match`, mọi bảng `ops.*` |
| `_schema_version` | string | bản contract DL-02 dùng để kiểm, hiện `zenodo-22055597-v1.1.0` | `bronze.zenodo_matches_raw`, `silver.fact_match` |
| `_row_in_file` | int | số dòng trong file gốc, để lần ngược một dòng silver về đúng dòng CSV | `bronze.zenodo_matches_raw`, `silver.fact_match`, `quarantine.zenodo_matches_rejected` |
| `_event_ts` | timestamp UTC | giờ bóng lăn; ở batch là cột `kickoff_ts` của silver | `silver.fact_match` (`kickoff_ts`); luồng Phase 2 mang `_event_ts` |

- Wikipedia (DS-02) mang `_ingested_at`, `_run_id`; nguồn và bản trang nằm ở `bronze.wiki_manager_coverage.revision_id`
  và `data/bronze/manifest_wiki.csv`. Thiếu `_source_id`, `_schema_version` trên từng dòng: BE thêm khi nối contract
  `wiki_manager_changes.schema.json`.
- Gold không mang cột nguồn gốc theo dòng: lần ngược bằng snapshot Iceberg và `run_id` (dưới).

## 🌿 Lineage

- Đơn vị lineage = bảng Iceberg trong AP-03 (`contracts/datasets.yaml` của BE) + `dbt docs` + Iceberg `$snapshots`.
- File gốc → landing: `data/landing/DS-01/ingest_date=YYYY-MM-DD/<file>` + `.sha256`; `ops.ingest_checks` ghi
  `sha256`, `rows_in = rows_bronze + rows_rejected` cho mỗi lần nạp.
- Mỗi asset ghi một dòng vào `ops.pipeline_runs`: `run_id, asset, mode, finished_at, seconds, rows_out, tables`.
- Gold công bố qua WAP: `gold_staging.*` → `gold_audit` → `promote_gold`, mỗi bảng một commit Iceberg; snapshot id
  của mỗi bảng `gold.*` và `run_id` của lượt đóng băng ghi ở `starter/docs/data-freeze.md`.
- Sơ đồ: `starter/docs/data-model.md`, mục Lineage (DS → landing → bronze → silver → gold_staging → gold).

## 🔁 Kiểm lần ngược (để BE tự thử)

1. Lấy một dòng `gold.bq1_outliers_a` (có `match_id`).
2. `silver.fact_match` theo `match_id` → `_run_id`, `_row_in_file`.
3. `bronze.zenodo_matches_raw` theo `_run_id`, `_row_in_file` → dòng CSV gốc; `ops.ingest_checks` theo `run_id` → SHA-256 file.
