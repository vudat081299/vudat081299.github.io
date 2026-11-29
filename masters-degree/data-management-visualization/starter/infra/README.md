# Hạ tầng chạy được: MinIO + Polaris + Dagster + dbt + Superset

Mọi lệnh chạy ở thư mục `starter/`. Cần Docker (Docker Desktop trên macOS/Windows) có ít nhất 4 GB RAM trống
và khoảng 8 GB đĩa. Không cần cài Python, dbt hay Dagster trên máy: tất cả nằm trong image.

## Đường đi, theo thứ tự

| # | Lệnh | Thấy gì khi xanh | Thời gian | Công sức |
|---|---|---|---|---|
| 0 | Cài Docker, cấp cho nó ≥ 4 GB RAM | `docker info` không báo lỗi | 30–60 phút | một lần |
| 1 | `make up` | bảng 5 dịch vụ đều `(healthy)` | lần đầu 10–30 phút (tải ~4 GB, build 2 image); sau đó ~1 phút | chờ |
| 2 | `make smoke` | 16 dòng `PASS`, dòng cuối `smoke: 16/16 PASS` | ~5 giây | đọc kết quả |
| 3 | `make run ZENODO=/đường/dẫn/EPL.csv` | `RUN_SUCCESS`, rồi 14 dòng `PASS  superset: …` | ~75 giây (thêm ~60 giây lần đầu để lấy 26 trang Wikipedia) | đọc log |
| 4 | Mở http://127.0.0.1:8088, đăng nhập `admin` / mật khẩu trong `infra/.env` | Dashboards → "EPL product: four questions" (bảy panel, mỗi BQ một hàng) và "EPL data health" (bốn panel); biểu đồ BQ-4: đường 26 mùa, đáy ở 2020-21 | 2 phút | |
| 5 | Mở http://127.0.0.1:3000 | Dagster: job `epl_batch`, 12 asset, lịch `04:00 UTC` | | |
| 6 | `make test` | `91 passed, 6 skipped` sau `make run` (6 test dữ liệu thật đọc Parquet, stack để dữ liệu trong Iceberg; `97 passed` sau `make run-lite` hay `run_local`) và `Done. PASS=49 WARN=6 ERROR=0` của dbt | ~40 giây | |
| 7 | `make down` (giữ dữ liệu) hoặc `make clean` (xoá hết volume) | | ~10 giây | |

- `make up` tự chép `infra/.env.example` thành `infra/.env`; mật khẩu trong đó chỉ dùng cho máy mình.
- Bỏ `ZENODO=` thì asset `bronze_zenodo_matches` tự tải CSV từ Zenodo (4,5 MB, kiểm SHA-256).
- Đầu ra mẫu của bước 2, 6 trên 16 dòng. `smoke.py` cắt chi tiết lỗi ở 140 ký tự; `…` là chỗ lược bớt ở đây:

      PASS  svc_ingest can write bronze  -- bronze.smoke_canary 0 -> 1 rows
      PASS  svc_bi denied READ on bronze  -- HTTP Error: GetTableInformation endpoint returned response code Forbidden_403 with message "Principal 'svc_bi' with activated PrincipalRoles
      PASS  svc_bi denied CREATE in gold  -- HTTP Error: Request to 'http://polaris:8181/api/catalog/v1/epl_lakehouse/namespaces/gold/tables' returned a non-200 status code (Forbidden_4
      PASS  svc_bi denied INSERT into gold  -- HTTP Error: HTTP PUT error uploading to 's3://epl-warehouse/warehouse/gold/smoke_canary/data/….parquet' (
      PASS  svc_transform denied WRITE on bronze  -- HTTP Error: HTTP PUT error uploading to 's3://epl-warehouse/warehouse/bronze/smoke_canary/data/….parquet'
      PASS  DuckDB reads Iceberg gold.smoke_canary as svc_bi  -- 1 rows

- Hai dòng đầu bị từ chối ở Polaris (403 của catalog); hai dòng `HTTP PUT error` bị từ chối ở MinIO (403 của S3, nằm sau chỗ cắt).

- Đầu ra mẫu của bước 3 (bảng `ops.pipeline_runs`, một dòng mỗi asset, cùng `run_id` của Dagster):

      bronze_zenodo_matches  0.5 s   9880      silver_matches   9.2 s  69391 (dbt: PASS=47 WARN=8 ERROR=0)
      dq_gate                1.1 s   47        gold_bq1 7.5 s · gold_bq2 1.7 s · gold_bq3 7.3 s · gold_bq4 10.3 s
      gold_audit             1.5 s             promote_gold     4.0 s  (gold.* = 21 bảng)

- Số trong gold khớp `python -m pipelines.run_local` trên cùng dữ liệu: các bảng có ở cả hai đường bằng nhau từng dòng (DQ-301 cách ly
  xG cả 7 mùa 2019-20..2025-26, BQ-1 biến thể B rỗng, BQ-3 chỉ còn tín hiệu gd).

## Đường tối thiểu để nộp

Khi stack đầy đủ không lên kịp, nộp bằng đường này; nó cho cùng số liệu gold.

1. `make up-lite` rồi `make run-lite ZENODO=/đường/dẫn/EPL.csv`: Dagster, cùng đồ thị asset, ghi Parquet vào
   `data/` và `data/epl_local.duckdb`, vẽ 6 hình vào `results/fig/`. Không cần Polaris, MinIO, Superset.
2. Không có cả Docker: `pip install -r requirements.txt -r requirements-lake.txt`, rồi
   `EPL_MODE=lite dagster dev -m orchestration.definitions`; hoặc chỉ `python -m pipelines.run_local`.
3. Báo cáo dùng `results/*.csv` và `results/fig/*.png`; ghi trong phần giới hạn là phần lakehouse chưa chạy.
4. Superset trên đường này (tuỳ chọn): kết nối URI `duckdb:////<đường dẫn tuyệt đối>/data/epl_local.duckdb?access_mode=read_only`
   (image phải có DuckDB 2.0.1, như `infra/superset/Dockerfile`).

## Khi nào lùi

| Dấu hiệu | Lùi về |
|---|---|
| `make up` chưa có 5 dịch vụ `healthy` sau 2 giờ sửa | `make up-lite` |
| `make smoke` còn `FAIL` sau 1 giờ sửa | `make up-lite`; ghi dòng `FAIL` vào báo cáo |
| Máy có dưới 4 GB RAM trống cho Docker | `make up-lite` (một container, ~600 MB) |
| `make run` đỏ ở `silver_matches` (dbt) mà `make test` xanh | sửa model; gấp thì `make up-lite` (silver bằng `silver.py`) |
| Superset không lên sau 1 giờ | giữ stack, nộp hình `results/fig/` từ `make run-lite` |

## Phiên bản đã chạy thật

| Thành phần | Bản |
|---|---|
| Postgres | `postgres:17.12-alpine` |
| MinIO | `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` (cả `mc` cho minio-init) |
| Apache Polaris | `apache/polaris:1.9.0`, `apache/polaris-admin-tool:1.9.0`, lưu trên Postgres (`relational-jdbc`) |
| Python / Dagster | `python:3.13.18-slim`; `dagster` + `dagster-webserver` 1.13.30 |
| dbt | `dbt-core` 1.11.17, `dbt-duckdb` 1.11.1 |
| DuckDB | 2.0.1 với extension `iceberg`, `httpfs`, `avro` cài sẵn trong image |
| Superset | `apache/superset:6.1.0-py312` + `duckdb` 2.0.1 + `duckdb-engine` 0.17.0 |
| Docker | Engine 29.9.3, Compose v5.7.1 |

RAM đo khi đang chạy: dagster ~550 MB, polaris ~350 MB, superset ~220 MB, minio ~200 MB, postgres ~40 MB.

## Stack có gì

    postgres ── polaris-bootstrap ── polaris ── polaris-init ──┬── dagster   (127.0.0.1:3000)
    minio ───── minio-init ──────────┘                          └── superset  (127.0.0.1:8088) ── superset-init

- `minio/init.sh`: bucket `epl-warehouse` và user `polaris-sts`; chỉ Polaris có mật khẩu MinIO.
- `polaris/bootstrap.py`: catalog `epl_lakehouse` trên `s3://epl-warehouse/warehouse`, sáu namespace
  `bronze`, `silver`, `gold_staging`, `gold`, `quarantine`, `ops`, ba principal (bảng `ACCESS`):

  | Principal | Được làm |
  |---|---|
  | `svc_ingest` | ghi thêm `bronze`, `quarantine`, `ops` (không xoá bảng bronze) |
  | `svc_transform` | đọc `bronze`; ghi `silver`, `gold_staging`, `gold`, `quarantine`, `ops` |
  | `svc_bi` | chỉ đọc `gold`, `ops` |

- Polaris cấp credential S3 ngắn hạn theo từng bảng (STS của MinIO), nên quyền chặn ở cả catalog lẫn S3:
  `svc_transform` đọc bronze được nhưng ghi thì MinIO trả 403.
- Credential của ba principal nằm trong volume `polaris_credentials`; Superset chỉ gắn thư mục `svc_bi/`.
  Dagster và smoke không nhận biến root nào của `.env`.
- Streaming (Kafka KRaft + Spark, profile `streaming` trong kiến trúc nhóm) không có ở đây: tuỳ chọn Phase 2,
  thêm ~1,5 GB RAM. Chỉ làm khi phần lô đã xanh và còn thời gian.

## dbt ghi vào Iceberg thế nào (quyết định)

- dbt không ghi Iceberg. dbt build trong DuckDB, rồi một Python asset chép kết quả vào Polaris.
- Vì sao: thử với DuckDB 2.0.1 + Polaris 1.9.0, extension `iceberg` làm được `CREATE TABLE AS`, `INSERT`,
  `DELETE`, `DROP`, `BEGIN/COMMIT`, nhưng báo `CREATE OR REPLACE not supported in DuckDB-Iceberg`, mà
  materialization `table` của dbt-duckdb cần đúng lệnh đó (hoặc `ALTER … RENAME`).
- Luồng của asset `silver_matches` (`orchestration/definitions.py`):
  1. `dbt build` target `dev`: `on-run-start` (`dbt/macros/attach_bronze.sql`) gắn Polaris với quyền
     `svc_transform` và đọc `bronze.zenodo_matches_raw` thẳng từ Iceberg.
  2. Model và test chạy trong một file DuckDB tạm (`/tmp/epl_dbt_<run>/build.duckdb`), không phải `:memory:`:
     `:memory:` mất khi tiến trình dbt thoát, mà bước chép chạy sau đó.
  3. Test `error` (DQ-001…010) đỏ thì dbt thoát mã 1, asset đỏ, không bảng nào được chép.
  4. `LakeStore.publish_build` gắn file tạm chỉ-đọc và chép từng bảng vào `lake.silver.*`, `lake.gold_staging.*`.
- Thay một bảng đã có (`LakeStore._put`): `BEGIN; DELETE FROM t; INSERT INTO t …; COMMIT;` là một commit
  Iceberg; người đọc thấy snapshot cũ tới khi commit xong; bảng giữ lịch sử để quay lui theo snapshot id.
  Bảng mới hoặc đổi cột: `DROP` + `CREATE TABLE AS`.
- WAP: các asset BQ ghi `gold_staging.*` → `gold_audit` kiểm (thiếu bảng, BQ không ra dòng nào) →
  `promote_gold` chép sang `gold.*`. Một bước đỏ thì `promote_gold` không chạy, Superset vẫn đọc gold cũ.
  Đã thử: xoá `gold_staging.bq4_oc_asn` rồi chạy `gold_audit`, `promote_gold` → audit đỏ, promote bỏ qua,
  snapshot của `gold.bq4_home_table` giữ nguyên.
- Mỗi bảng ghi từ pandas có thêm cột `_row_order`; `LakeStore.read` sắp theo nó. Iceberg không giữ thứ tự dòng,
  mà BQ-3 (hoán vị có seed) và BQ-1 (MCD) cho số khác khi thứ tự đầu vào đổi.
- Logic khó viết bằng SQL giữ ở Python: `managers.py` (vòng lặp trên lịch đấu từng đội → `silver.manager_events`),
  bốn phương pháp BQ (MCD, ANOM, CUSUM, SPRT), DQ-201 và DQ-202. dbt làm phần còn lại của silver, test DQ, và
  nửa SQL của từng BQ (`gold_staging.bq1_match_totals`, `bq2_referee_cards`, `bq3_team_signal`, `bq4_season_results`).
- `tests/infra/test_dbt_parity.py`: dbt trên `samples/` cho `fact_match`, `fact_team_match`, đầu vào BQ và DQ-301
  bằng đúng `silver.py`, `quality.py`. Trên dữ liệu thật `fact_match` (9 880 dòng) và `fact_team_match`
  (19 760 dòng) cũng bằng, và DQ-301 của dbt chỉ ra đúng 7 mùa như `quality.py`.

## Superset

- Kết nối "EPL lakehouse (svc_bi)": URI `duckdb:///:memory:`, `allow_dml = false`.
- Mỗi kết nối DuckDB mới chạy `attach_polaris` (`superset/superset_config.py`): đăng nhập Polaris bằng `svc_bi`,
  `ATTACH … (TYPE iceberg, READ_ONLY)` thành `lake`, tạo view `gold.<bảng>`, `ops.<bảng>` để ô chọn bảng thấy.
- Ba lớp chỉ-đọc: Polaris không cấp quyền ghi cho `svc_bi`; ATTACH `READ_ONLY`; Superset chặn DML.
- `superset/register.py` (chạy cuối `make run`, danh sách `CHARTS`): tạo kết nối, một dataset mỗi bảng, mười một biểu
  đồ và hai dashboard, rồi tự kiểm 14 dòng: SELECT gold ra 26 dòng; INSERT bị chặn; SELECT bronze bị Polaris trả 403;
  mỗi biểu đồ có dữ liệu.
- Panel của một BQ là một dòng trong `CHARTS`. Panel tạo trên giao diện Superset bị `make run` sau đó bỏ khỏi bố cục.
- Không panel nào có cột tên trọng tài hay HLV; `tests/infra/test_registry.py` kiểm điều này và kiểm mỗi BQ có panel.

  | Dashboard | Biểu đồ | Dataset | Cột |
  |---|---|---|---|
  | `epl-product` | BQ-1 bảng trận bị cờ | `gold.bq1_outliers_a` | z từng chiều, `d2`, `p_value`, `pattern`; lọc `flagged` |
  | `epl-product` | BQ-2 đường O/E và giới hạn | `gold.bq2_referee_anom` | trục `expected`; `ratio`, `ldl_adjusted`, `udl_adjusted`; trước VAR, thẻ vàng |
  | `epl-product` | BQ-2 bảng trọng tài ngoài giới hạn | `gold.bq2_summary` | mỗi thời kỳ × thẻ vàng/đỏ: `strict_adjusted`, `lenient_adjusted`, `lenient_detectable`, `phi` |
  | `epl-product` | BQ-3 cột trùng thay HLV so với nền | `gold.bq3_summary` | `mgr_coincide_share`, `mgr_null_mean_share`, `mgr_null_p95_share` |
  | `epl-product` | BQ-3 bảng báo động, có ô tìm đội | `gold.bq3_alarms` | `team`, `season_id`, `alarm`, `alarm_date`, `change_match_no`, `near_manager_change`, `manager_event_match_no` |
  | `epl-product` | BQ-4 đường theo mùa | `gold.bq4_home_table` | `p_home_given_decisive` theo `season_id` |
  | `epl-product` | BQ-4 bảng SPRT theo mùa và cửa sổ không khán giả | `gold.bq4_sprt_runs` | `decision`, `stop_decisive_no`, `stop_match_no`, `stop_date`, `p_hat`, `binom_p_full` |
  | `epl-data-health` | cột vi phạm DQ | `gold.dq_results` | `violations` theo `rule_id` |
  | `epl-data-health` | bảng xG theo mùa (DQ-301) | `gold.dq_xg_seasons` | `coverage`, `r_xg_goals`, `r_xg_sot`, `usable` |
  | `epl-data-health` | bảng nạp và quarantine | `ops.ingest_checks` | `rows_in`, `rows_bronze`, `rows_rejected`, `landing` |
  | `epl-data-health` | bảng lượt chạy | `ops.pipeline_runs` | `asset`, `seconds`, `rows_out`, `run_id` |

- `make export-bi` ghi hai dashboard (kèm biểu đồ, dataset, kết nối, không mật khẩu) vào `bi/superset/epl_dashboards.zip`;
  `make import-bi` nạp lại file ấy. Bố cục ghi `uuid` của từng biểu đồ: thiếu nó thì lần nạp lại thêm mỗi biểu đồ lần nữa.
- Metadata của Superset (kết nối, biểu đồ, dashboard) nằm trong SQLite trên volume `superset_home`.

## Lỗi đã gặp khi dựng

| Lỗi | Vì sao | Sửa |
|---|---|---|
| `minio/minio`: `object not found`; `quay.io/minio/minio`: `401 UNAUTHORIZED` | MinIO thôi phát image cộng đồng từ 2025 | dùng `pgsty/minio` (bản cộng đồng, cùng server, có sẵn `mc`) |
| `polaris-bootstrap`: `ERROR: no schema has been selected to create in` (3F000) | mặc định `currentSchema=POLARIS_SCHEMA`, script không tự tạo schema | `QUARKUS_DATASOURCE_JDBC_ADDITIONAL_JDBC_PROPERTIES_CURRENTSCHEMA: public` |
| `docker build`: `CERTIFICATE_VERIFY_FAILED` khi `pip install` | mạng có proxy ký lại TLS | `docker build --secret id=ca,src=<ca.crt> …`; Dockerfile đọc secret `ca` nếu có |
| DuckDB đọc bảng: `invalid resource 'arn:aws:kms:…' (Service: Sts, Status Code: 400)` | Polaris thêm khoá KMS vào session policy, MinIO từ chối | `"kmsUnavailable": true` trong storage config (`bootstrap.py`) |
| `CREATE OR REPLACE not supported in DuckDB-Iceberg` | extension chưa có lệnh này | `DELETE` + `INSERT` trong một transaction, hoặc `DROP` + `CREATE` |
| `Table with name "wiki_manager_changes" already exists!` | `duckdb_tables()` chỉ liệt kê namespace Iceberg đã được chạm tới, nên tưởng bảng chưa có | hỏi Polaris bằng `SHOW TABLES FROM lake.<namespace>` |
| Dagster: `Cannot annotate context parameter with type AssetExecutionContext` | `from __future__ import annotations` biến chú thích thành chuỗi | bỏ dòng đó trong `definitions.py` |
| `Table with name "pipeline_runs" already exists!` khi hai asset bronze chạy song song | hai tiến trình cùng tạo một bảng Iceberg | job dùng `in_process_executor`: asset chạy lần lượt |
| `superset:6.1.0` không cài được `duckdb==2.0.1` | tag mặc định chạy Python 3.10, DuckDB 2.0 cần ≥ 3.11 | `apache/superset:6.1.0-py312` |
| Thêm kết nối Superset: `'NoneType' object has no attribute 'fetchall'` | cursor của `duckdb-engine` trả `None` từ `execute` | `cur.execute(...)` rồi `cur.fetchall()` |
| `GET /api/v1/chart/<id>/data/` trả 400 | biểu đồ tạo qua API chưa có `query_context` | `register.py` lưu kèm `query_context` |
| `make import-bi` xong, mỗi dashboard có mỗi biểu đồ hai lần | bố cục thiếu `uuid` của biểu đồ, bản xuất không nối được ô với biểu đồ | `register.py` ghi `uuid` vào `meta` của từng ô |
| BQ-3 trên Iceberg ra `mgr_null_mean_share` 0,05039 thay vì 0,05097 | sau `DELETE` + `INSERT` và khi bronze có nhiều lần nạp, Iceberg trả dòng theo thứ tự khác | cột `_row_order`, `read()` sắp theo nó |
| `make run` đỏ ở asset bronze sau khi thêm cột | bảng bronze append-only đã có schema cũ | máy dev: `make clean` rồi `make up`; dữ liệu thật: `ALTER TABLE … ADD COLUMN` trước |
| `make up-lite`: cổng 3000 bận | stack đầy đủ đang chạy | `make down` trước |
| `make run` đỏ ở `bronze_wiki_managers` (hay lúc tải Zenodo): `CERTIFICATE_VERIFY_FAILED` | mạng có proxy ký lại TLS; container không biết CA của proxy (`--secret ca` chỉ giúp lúc build) | chép CA bundle của proxy vào `data/ca.crt`, bỏ dấu `#` dòng `EPL_CA_BUNDLE` trong `infra/.env` (compose chuyển nó thành `REQUESTS_CA_BUNDLE` trong container), `make up` lại; hoặc chạy `python -m pipelines.run_local` một lần trên máy (venv) để có sẵn `data/cache/wikipedia/` và `data/bronze/raw/`, container đọc cùng thư mục |
| Lượt sau báo `raw file unchanged since the last load: bronze not appended` dù lượt trước đỏ | lượt trước đã ghi Bronze rồi mới đỏ ở bước sau | đúng như thiết kế: Bronze giữ lần nạp ấy; sửa lỗi rồi `make run` lại, các asset sau đọc lần nạp mới nhất |
| Polaris healthcheck: `curl: not found` | image Polaris không có curl | hỏi `/q/health/ready` bằng `/dev/tcp` của bash |

## Đoạn nên trích lên trang

| Mục trang | File : chỗ | Nói gì |
|---|---|---|
| `#kien-truc` | `infra/docker-compose.yml`: service `polaris-bootstrap`, `polaris` | Polaris lưu trên Postgres, bootstrap một lần, healthcheck không cần curl |
| `#kien-truc` | `infra/polaris/bootstrap.py`: `ACCESS`, `create_catalog` | ba principal và quyền tối thiểu; storage config cho MinIO (`kmsUnavailable`, `pathStyleAccess`) |
| `#kien-truc` | `infra/smoke.py`: `denied`, `main` | thử khói: ghi bronze được, svc_bi bị chặn đọc bronze và ghi mọi nơi |
| `#kien-truc` | `Makefile`: `up`, `smoke`, `run`, `up-lite` | bốn lệnh của người học |
| `#thu-nap` | `orchestration/definitions.py`: `bronze_zenodo_matches` | bronze append-only, bỏ qua khi file không đổi, `_run_id` = run của Dagster |
| `#lam-sach` | `dbt/models/staging/stg_zenodo_matches.sql` | sửa giờ `18:30:`, ép kiểu, lấy lần nạp mới nhất |
| `#lam-sach` | `dbt/models/silver/fact_match.sql` | `timezone('Europe/London', …)` ra UTC, lịch khán giả theo ngày, `match_id` |
| `#mo-hinh-du-lieu` | `dbt/models/silver/fact_team_match.sql` | UNION ALL nhà/khách, `team_match_no` bằng `row_number()` |
| `#lam-sach` | `dbt/macros/test_dq_rule.sql` + `dbt/models/silver/schema.yml` dòng 16–117 | mỗi luật DQ một test, `error` chặn, `warn` gắn cờ |
| `#lam-sach` | `dbt/models/gold_staging/dq_xg_seasons.sql` + `dbt/models/gold_staging/schema.yml` (test `dq_301_…`) | DQ-301 bằng SQL: `corr()` theo mùa, cách ly xG |
| `#kien-truc` | `orchestration/definitions.py`: `run_dbt`, `silver_matches` | dbt build vào file tạm rồi chép sang Iceberg |
| `#kien-truc` | `orchestration/lakehouse.py`: `connect`, `LakeStore._put` | ATTACH Polaris bằng một principal; thay bảng trong một commit |
| `#kiem-chung` | `orchestration/definitions.py`: `dq_gate`, `gold_audit` | cổng DQ, DQ-301 cách ly, audit của WAP |
| `#kiem-chung` | `orchestration/lakehouse.py`: `LakeStore.promote`; `definitions.py`: `promote_gold` | publish: gold cũ phục vụ tới khi commit mới xong |
| `#them-bq` | `pipelines/analytics/__init__.py`: `BQ`, `BQS`; `orchestration/definitions.py`: `bq_asset` | thêm BQ = một module + một dòng; Dagster tự sinh asset |
| `#truc-quan` | `infra/superset/superset_config.py`: `attach_polaris`; `infra/superset/register.py`: `register` | Superset đọc gold qua Polaris bằng svc_bi, chỉ đọc; mười một panel, hai dashboard |
| `#tai-lap` | `orchestration/lakehouse.py`: `_reference_dtypes`, `conform`, cột `_row_order` | vì sao số trên Iceberg bằng số của `run_local` |
