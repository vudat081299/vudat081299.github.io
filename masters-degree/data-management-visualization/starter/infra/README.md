# Hạ tầng chạy được: MinIO + Polaris + Dagster + dbt + Superset

Mọi lệnh chạy ở thư mục `starter/`. Cần Docker (Docker Desktop trên macOS/Windows) có ít nhất 4 GB RAM trống
và khoảng 8 GB đĩa. Không cần cài Python, dbt hay Dagster trên máy: tất cả nằm trong image.

## Đường đi, theo thứ tự

| # | Lệnh | Thấy gì khi xanh | Thời gian | Công sức |
|---|---|---|---|---|
| 0 | Cài Docker, cấp cho nó ≥ 4 GB RAM | `docker info` không báo lỗi | 30–60 phút | một lần |
| 1 | `make up` | bảng 5 dịch vụ đều `(healthy)` | lần đầu 10–30 phút (tải ~4 GB, build 2 image); sau đó ~1 phút | chờ |
| 2 | `make smoke` | 17 dòng `PASS`, dòng cuối `smoke: 17/17 PASS` | ~5 giây | đọc kết quả |
| 3 | `make run ZENODO=/đường/dẫn/EPL.csv` | `RUN_SUCCESS`, rồi 14 dòng `PASS  superset: …` | ~90 giây (thêm ~60 giây lần đầu để lấy 26 trang Wikipedia) | đọc log |
| 4 | Mở http://127.0.0.1:8088, đăng nhập `admin` / mật khẩu trong `infra/.env` | Dashboards → "EPL product: four questions" (bảy panel, mỗi BQ một hàng) và "EPL data health" (bốn panel); biểu đồ BQ-4: đường 26 mùa, đáy ở 2020-21 | 2 phút | |
| 5 | Mở http://127.0.0.1:3000 | Dagster: job `epl_batch`, 13 asset, lịch `04:00 UTC`; mọi lượt chạy (cả `make run`) trong Runs | | |
| 5b | `make parity` | 21 dòng `PASS  gold.…`, dòng cuối `parity: 21/21 gold tables match run_local` | ~40 giây | đọc kết quả |
| 6 | `make test` | `117 passed, 6 skipped` sau `make run` (6 test dữ liệu thật đọc Parquet, stack để dữ liệu trong Iceberg; `123 passed` sau `make parity`, `make run-lite` hay `run_local`) và `Done. PASS=49 WARN=6 ERROR=0` của dbt | ~35 giây | |
| 7 | `make down` (giữ dữ liệu) hoặc `make clean` (xoá hết volume) | | ~10 giây | |

- `make up` tự chép `infra/.env.example` thành `infra/.env`; mật khẩu trong đó chỉ dùng cho máy mình. `infra/.env` làm từ bản
  `.env.example` cũ thì mọi lệnh `make` thêm khoá còn thiếu (in `infra/.env: added …`).
- Đã build image từ trước mà `requirements*.txt` hay một `Dockerfile` đổi: `make build` rồi `make up`. `make up` không tự
  build lại khi tag `epl-tools:dev`, `epl-superset:dev` đã có.
- Bỏ `ZENODO=` thì asset `bronze_zenodo_matches` tự tải CSV từ Zenodo (4,5 MB, kiểm SHA-256).
- Đầu ra mẫu của bước 2, 7 trên 17 dòng. `smoke.py` cắt chi tiết lỗi ở 140 ký tự; `…` là chỗ lược bớt ở đây:

      PASS  svc_ingest can write bronze  -- bronze.smoke_canary 0 -> 1 rows
      PASS  svc_bi denied READ on bronze  -- HTTP Error: GetTableInformation endpoint returned response code Forbidden_403 with message "Principal 'svc_bi' with activated PrincipalRoles
      PASS  svc_bi denied CREATE in gold  -- HTTP Error: Request to 'http://polaris:8181/api/catalog/v1/epl_lakehouse/namespaces/gold/tables' returned a non-200 status code (Forbidden_4
      PASS  svc_bi denied INSERT into gold  -- HTTP Error: HTTP PUT error uploading to 's3://epl-warehouse/warehouse/gold/smoke_canary/data/….parquet' (
      PASS  svc_transform denied WRITE on bronze  -- HTTP Error: HTTP PUT error uploading to 's3://epl-warehouse/warehouse/bronze/smoke_canary/data/….parquet'
      PASS  DuckDB reads Iceberg gold.smoke_canary as svc_bi  -- 2 rows
      PASS  svc_bi denied Iceberg maintenance on gold  -- TransactionContext Error: Failed to commit: Failed to commit Iceberg transaction: Request to 'http://polaris:8181/api/catalog/v1' returned a

- Dòng 2, 3 và dòng cuối bị từ chối ở Polaris (403 của catalog); hai dòng `HTTP PUT error` bị từ chối ở MinIO (403 của S3,
  nằm sau chỗ cắt).

- Đầu ra mẫu của bước 3 (bảng `ops.pipeline_runs`, một dòng mỗi asset, cùng `run_id` của Dagster):

      bronze_zenodo_matches  0.5 s   9880      silver_matches   9.2 s  69391 (dbt: PASS=47 WARN=8 ERROR=0)
      dq_gate                1.1 s   47        gold_bq1 7.5 s · gold_bq2 1.7 s · gold_bq3 7.3 s · gold_bq4 10.3 s
      gold_audit             1.5 s             promote_gold     4.0 s  (gold.* = 21 bảng)
      serving                0.0 s             iceberg_maintenance  13 s  (54 bảng của silver, gold_staging, gold, ops)

- `make parity` (bước 5b) chạy `python -m pipelines.run_local --offline` trong container `tools` trên đúng file CSV và cache
  Wikipedia mà `make run` để lại trong `data/`, rồi `infra/parity.py` đọc từng bảng `gold.*` bằng `svc_bi` và so với
  `data/gold/<bảng>.parquet`: tên cột, số dòng, rồi các dòng sau khi sắp theo mọi cột (số thực sai lệch tương đối ≤ 1e-9,
  thời gian theo UTC). Bốn bảng là nửa SQL của BQ (`bq1_match_totals`, `bq2_referee_cards`, `bq3_team_signal`,
  `bq4_season_results`) không có file Parquet trong `run_local`: vế local là hàm Python mà model dbt thay thế, chạy trên
  `data/silver`. Đầu ra mẫu:

      PASS  gold.bq1_outliers_a  -- 9880 rows, 24 columns
      PASS  gold.bq2_referee_cards  -- 9880 rows, 6 columns  (dbt model vs Python on silver)
      PASS  gold.bq3_cusum_path  -- 18810 rows, 12 columns
      parity: 21/21 gold tables match run_local

- Đo trên dữ liệu thật: 21/21 bảng bằng nhau (DQ-301 cách ly xG cả 7 mùa 2019-20..2025-26, BQ-1 biến thể B rỗng, BQ-3 chỉ
  còn tín hiệu gd). Hai chỗ lệch lần đo đầu đã sửa: `run_local` không ghi `gold.bq4_summary` (chỉ ghi CSV), và vế Python của
  `bq1_match_totals` thiếu cột `xg_usable` mà model dbt có. Sau `make parity`, `data/` có Parquet của `run_local`, nên
  `make test` chạy cả 6 test dữ liệu thật.

## Đường tối thiểu để nộp

Khi stack đầy đủ không lên kịp, nộp bằng đường này; nó cho cùng số liệu gold.

1. `make up-lite` rồi `make run-lite ZENODO=/đường/dẫn/EPL.csv`: Dagster, cùng đồ thị asset, ghi Parquet vào
   `data/` và `data/epl_local.duckdb`, vẽ 6 hình vào `results/fig/`; rồi `superset-lite-init` đăng ký hai dashboard trên
   Superset lite (http://127.0.0.1:8088). Không cần Polaris, MinIO, Postgres. Thấy gì khi xanh: `RUN_SUCCESS`, 13 dòng
   `PASS  superset: …` và một dòng `SKIP  superset: bronze is refused …` (lite không có principal nào để từ chối).
2. Không có cả Docker: `pip install -r requirements.txt -r requirements-lake.txt`, rồi
   `EPL_MODE=lite dagster dev -m orchestration.definitions`; hoặc chỉ `python -m pipelines.run_local`. Test không Docker:
   `python -m pytest && dbt build --project-dir dbt --profiles-dir dbt --target ci`; sau `run_local`, dbt trên dữ liệu
   thật: `dbt build --project-dir dbt --profiles-dir dbt --target lite`.
3. Báo cáo dùng `results/*.csv` và `results/fig/*.png`; ghi trong phần giới hạn là phần lakehouse chưa chạy.
4. Superset lite: kết nối "EPL local (read-only DuckDB)", URI `duckdb:////opt/starter/data/epl_local.duckdb?access_mode=read_only`
   (thư mục `data/` gắn chỉ-đọc vào container), `allow_dml = false`, cùng `CHARTS` của `register.py`. File có cả schema
   `bronze`, `silver`: lite không phân quyền như Polaris. `serving` ghi file mới rồi đổi tên, nên Superset đang mở file cũ
   không chặn lượt chạy sau. Metadata của Superset lite nằm trong SQLite trên volume `superset_lite_home`.

## Khi nào lùi

| Dấu hiệu | Lùi về |
|---|---|
| `make up` chưa có 5 dịch vụ `healthy` sau 2 giờ sửa | `make up-lite` |
| `make smoke` còn `FAIL` sau 1 giờ sửa | `make up-lite`; ghi dòng `FAIL` vào báo cáo |
| Máy có dưới 4 GB RAM trống cho Docker | `make up-lite` (hai container, ~800 MB) |
| `make run` đỏ ở `silver_matches` (dbt) mà `make test` xanh | sửa model; gấp thì `make up-lite` (silver bằng `silver.py`) |
| Superset không lên sau 1 giờ | giữ stack, nộp hình `results/fig/` từ `make run-lite` hay `python -m pipelines.run_local` |
| `make up-stream` hay `make smoke-stream` chưa xanh sau 2 giờ, hoặc Docker không còn ~1,5 GB RAM trống | bỏ luồng (`make down-stream`): Phase 2 tuỳ chọn, ghi vào giới hạn S-02 |

## Phiên bản đã chạy thật

| Thành phần | Bản |
|---|---|
| Postgres | `postgres:17.12-alpine` |
| MinIO | `pgsty/minio:RELEASE.2026-08-04T00-00-00Z` (cả `mc` cho minio-init) |
| Apache Polaris | `apache/polaris:1.9.0`, `apache/polaris-admin-tool:1.9.0`, lưu trên Postgres (`relational-jdbc`) |
| Python / Dagster | `python:3.13.18-slim`; `dagster` + `dagster-webserver` 1.13.30, `dagster-postgres` 0.29.30, `psycopg2-binary` 2.9.13 |
| dbt | `dbt-core` 1.11.17, `dbt-duckdb` 1.11.1 |
| DuckDB | 2.0.1 với extension `iceberg`, `httpfs`, `avro` cài sẵn trong image |
| Superset | `apache/superset:6.1.0-py312` + `duckdb` 2.0.1 + `duckdb-engine` 0.17.0 + `psycopg2-binary` 2.9.13 |
| Docker | Engine 29.9.3, Compose v5.7.1 |
| Kafka (Phase 2) | `apache/kafka:4.1.1`, KRaft một node |
| Spark (Phase 2) | `spark:4.1.4-scala2.13-java21-python3-ubuntu` + jar cài sẵn trong `infra/spark/Dockerfile` (kiểm SHA-1): `iceberg-spark-runtime-4.1_2.13` 1.12.0, `iceberg-aws-bundle` 1.12.0, `spark-sql-kafka-0-10_2.13` 4.1.4, `spark-token-provider-kafka-0-10_2.13` 4.1.4, `kafka-clients` 3.9.1, `commons-pool2` 2.12.1; Python 3.10 của image + `confluent-kafka` 2.16.1 |

RAM đo khi đang chạy: dagster ~560 MB, polaris ~480 MB, minio ~420 MB, superset ~260 MB, postgres ~95 MB (ba database); lite: dagster-lite ~555 MB, superset-lite ~250 MB.
Profile `streaming` thêm: stream ~950 MB khi đang nhận một mùa (700 MB lúc rảnh), kafka ~340 MB; container `replay` ~16 MB.

## Stack có gì

    postgres ── polaris-bootstrap ── polaris ── polaris-init ──┬── dagster   (127.0.0.1:3000)
    minio ───── minio-init ──────────┘                          └── superset  (127.0.0.1:8088) ── superset-init
    postgres ── postgres-init ── (dagster, superset chờ nó xong)

- `postgres/init.sh` (service `postgres-init`, chạy mỗi lần `make up`, chạy lại được): Postgres giữ ba database, mỗi cái
  một chủ: `polaris` (catalog, user `POSTGRES_USER`), `dagster`, `superset`. Mật khẩu của `dagster`, `superset` lấy từ
  `DAGSTER_PG_PASSWORD`, `SUPERSET_PG_PASSWORD` trong `infra/.env` và được đặt lại mỗi lần chạy. Không database nào mở cho
  `PUBLIC`: user `dagster` không kết nối được vào `polaris`.
- Dagster (`dagster/dagster.yaml`, chỉ service `dagster` gắn file này): run, event log, lịch trong database `dagster`
  (`dagster-postgres`). Lịch sử chạy còn sau `make down` / `make up`; `make run` (`dagster job execute`) và giao diện dùng
  chung một kho, nên lượt chạy bằng lệnh hiện trong Runs. `dagster-lite` và container `tools` giữ SQLite mặc định.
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
- Luồng (Kafka KRaft + Spark, profile `streaming`): tuỳ chọn Phase 2, thêm ~1,3 GB RAM; mục "Luồng (Phase 2, tuỳ chọn)"
  dưới đây. Tắt profile thì không service nào của nó chạy; `make up`, `make run` không đụng tới.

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

## Bảo trì Iceberg (quyết định)

- Vì sao cần: `DELETE` của DuckDB ghi file position-delete và giữ file dữ liệu cũ là file sống, nên mỗi lần thay bảng
  thêm hai snapshot và hai file vào snapshot hiện tại. Không bảo trì thì sau ba lượt `make run` một bảng gold có 5 snapshot,
  3 file dữ liệu và 2 file delete, và `ops.pipeline_runs` thêm ~14 snapshot mỗi lượt; đọc bảng chậm dần.
- Đã thử DuckDB 2.0.1 + Polaris 1.9.0: extension `iceberg` có `iceberg_rewrite_data_files` (gộp file, có gộp luôn file
  delete) và `iceberg_expire_snapshots`. Không có hàm xoá file mồ côi, và expire chỉ sửa metadata: file của snapshot đã
  hết hạn vẫn nằm trên MinIO. Không cần PyIceberg.
- Asset `iceberg_maintenance` (cuối đồ thị, sau `serving`; `LakeStore.maintain` trong `orchestration/lakehouse.py`), mỗi bảng
  của `silver`, `gold_staging`, `gold`, `ops`:
  1. hơn một file sống → `iceberg_rewrite_data_files(…, rewrite_all := true)`: một file dữ liệu, không còn file delete;
  2. `iceberg_expire_snapshots(…, older_than := now(), retain_last := N)`: giữ N snapshot mới nhất (`EPL_KEEP_SNAPSHOTS`,
     mặc định 4: đủ quay lui về bản của lượt trước bằng snapshot id);
  3. xoá file mồ côi: liệt kê thư mục của bảng trên MinIO bằng credential Polaris cấp cho đúng bảng ấy, xoá mọi file không
     snapshot, manifest hay file metadata nào còn giữ trỏ tới và cũ hơn `EPL_ORPHAN_MIN_AGE_MINUTES` (mặc định 0).
- Ghi lại: một dòng mỗi bảng mỗi lượt trong `ops.iceberg_maintenance` (snapshot và file trước / sau, số file gộp, snapshot
  hết hạn, file mồ côi đã xoá, số byte, `run_id`).
- Ai làm: `svc_transform` (có quyền ghi các namespace ấy). `svc_bi` bị Polaris trả 403 (dòng cuối của `make smoke`).
- `bronze`, `quarantine` không bảo trì: append-only, mỗi lần nạp và mỗi dòng bị loại là dấu vết từ file Zenodo tới bảng
  gold; giữ nguyên mọi snapshot. Giới hạn: quyền `TABLE_WRITE_DATA` của Polaris không tách "chỉ thêm" khỏi "sửa": đã thử,
  `svc_ingest` expire được snapshot (trên `ops.pipeline_runs`). Bronze append-only nhờ code (asset chỉ `INSERT`) và việc
  không cấp `TABLE_DROP`, không nhờ quyền.
- Mốc 0 phút an toàn vì chỉ job Dagster ghi các bảng này và job chạy từng asset một: file mồ côi không thể là file của một
  lượt ghi chưa commit. Có lượt Dagster khác đang chạy thì asset chỉ đếm file mồ côi, không xoá (`orphans_deleted` = false).
  Có tiến trình khác ghi catalog thì đặt `EPL_ORPHAN_MIN_AGE_MINUTES` lớn hơn thời gian một lượt ghi.
- Gộp file ở đây là gộp hết file của bảng thành một, không sắp lại dòng, không phân vùng; bảng lớn nhất (`silver.fact_team_match`,
  `gold.bq1_outliers_a`) dưới 1 MB nên một file là đủ.
- Đo trên stack (ZENODO như bước 3; lượt 1, 2 sau `make clean`, lượt 3 ở một lần dựng trước, cùng code):

  | Lượt | Bảng thay mỗi lượt (vd. `gold.bq4_home_table`): snapshot, file sống | `ops.pipeline_runs`: snapshot, file sống, file mồ côi đã xoá |
  |---|---|---|
  | 1 | 1 → 1, 1 → 1 (chưa có gì để làm) | 12 → 4, 12 → 1, 9 |
  | 2 | 3 → 4, 3 → 1 (2 file dữ liệu + 1 file delete gộp thành 1; snapshot gộp là cái thứ 4 nên chưa có gì hết hạn) | 17 → 4, 14 → 1, 50 |
  | 3 | 6 → 4, 3 → 1, xoá 9 file mồ côi mỗi bảng | 17 → 4, 14 → 1, 86 |

  Cả lượt 2: 54 bảng, file sống 162 → 52, 50 file mồ côi. Từ lượt 3 mỗi bảng thay đứng ở 4 snapshot và 1 file; không bảo
  trì thì sau lượt 3 là 5 snapshot, 5 file (3 dữ liệu, 2 delete) và tăng mãi. Asset chạy ~5 giây ở lượt 1, ~13 giây từ lượt 2.

- `make parity` sau lượt thứ hai (bảng gold đã qua một lần gộp file) vẫn 21/21: gộp file không đổi số nào.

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
- Metadata của Superset (user, kết nối, biểu đồ, dashboard) nằm trong database Postgres `superset`
  (`SQLALCHEMY_DATABASE_URI` trong `superset/superset_config.py`, dựng từ `SUPERSET_DB_*`); thiếu `SUPERSET_DB_HOST` (lite)
  thì SQLite trên volume.

## Luồng (Phase 2, tuỳ chọn)

Chỉ làm khi phần lô đã xanh (bước 1–6) và còn thời gian. Bốn BQ không cần phần này. Không có trận đang đá: script phát
lại các trận của một mùa theo ngày, đọc file Zenodo mà `make run` đã đưa vào `data/landing/`.

| # | Lệnh | Thấy gì khi xanh | Thời gian |
|---|---|---|---|
| L1 | `make up-stream` (sau ít nhất một `make run`) | bảng dịch vụ có thêm `kafka`, `stream` đều `(healthy)`; dòng `Spark UI http://127.0.0.1:4040` | lần đầu thêm ~5–15 phút (tải `spark` ~1 GB nén và `apache/kafka`, build `epl-stream:dev` tải 6 jar ~128 MB); sau đó ~30 giây |
| L2 | `make replay SEASON=2020-21` | `season 2020-21, 380 matches on 135 dates`, dòng cuối `sent 380 matches + 0 bad messages in 28.7 s` | ~35 giây |
| L3 | `make smoke-stream` | `smoke-stream (kafka): 3/3 PASS`, rồi `smoke-stream (lakehouse): 22/22 PASS` và ba dòng đầu bảng: Man City 86 điểm, Man United 74, Liverpool 69 | ~10 giây |
| L4 | `make replay SEASON=2020-21` lần nữa, rồi `make smoke-stream` | `2020-21: bronze 760 rows, 380 matches, played 760 = 2 x 380`: bronze giữ cả hai lần gửi, gold không đếm đôi | ~45 giây |
| L5 | `make replay SEASON=2020-21 BAD=3` | `make smoke-stream` in `epl.dlq.v1 -- 1 partitions, 3 messages` và ba dòng `dlq:` kèm lý do | ~45 giây |
| L6 | `make down-stream` (hoặc `make down`), rồi `make run ZENODO=…` | đúng như bước 3 của lô; `make parity` vẫn 21/21 | như bước 3 |

- `PACE=0` gửi một mùa trong dưới một giây; mặc định 0,2 giây mỗi ngày đấu để thấy bảng chạy dần (mở Spark UI, tab
  Structured Streaming).
- Đầu ra mẫu của `make smoke-stream` (lược):

      PASS  kafka topic epl.match.events.v1  -- 3 partitions, 383 messages
      PASS  kafka topic epl.dlq.v1  -- 1 partitions, 3 messages
            dlq: offset 117 of partition 2: home_goals: -1 < 0
      PASS  stream has read every message (lag 0)  -- newest committed micro-batch 6, lag 0
      PASS  svc_stream reads bronze.match_events  -- 380 rows
      PASS  svc_stream denied READ on silver.fact_match  -- HTTP Error: GetTableInformation endpoint returned response code Forbidden_403 …
      PASS  svc_stream denied LIST of gold  -- HTTP Error: GET request to endpoint '…/namespaces/gold/tables' returned an error response (HT…
      PASS  svc_stream denied CREATE in ops  -- HTTP Error: HEAD request to endpoint '…/namespaces/ops' returned an error response (HTTP 403)
      PASS  svc_stream denied DROP of bronze.match_events  -- TransactionContext Error: Failed to commit: …
      PASS  gold.match_live counts each match once  -- 2020-21: bronze 380 rows, 380 matches, played 760 = 2 x 380
      PASS  gold.match_live = match_live_sql on bronze (Spark vs DuckDB)  -- 20 rows, 13 columns
      PASS  every streamed match is in silver.fact_match, same score  -- 0 not found
      PASS  2020-21 final table = the file's end-of-season points and goal difference  -- 20/20 teams
            2020-21 #1 Man City: 38 played, 86 pts, GD +51, last match 2021-05-23

- Dòng "denied" của các bảng lô cần một `make run` trước (bảng phải có thật).

### Có gì

    kafka ── kafka-init (topic) ──┐
    polaris-init ── stream-init ──┴── stream (Spark, 127.0.0.1:4040)        replay (chạy rồi thoát)

- `kafka`: `apache/kafka` một node KRaft (broker và controller chung một tiến trình, không ZooKeeper), chỉ trong mạng
  compose, heap 256 MB, không tự tạo topic.
- `kafka-init`: topic `epl.match.events.v1` (3 partition, giữ 7 ngày) và `epl.dlq.v1` (1 partition, giữ 30 ngày), như
  `contracts/datasets.yaml` của nhóm. Chạy lại được.
- `stream-init` (`polaris/bootstrap.py --stream`, bằng root): tạo `bronze.match_events` (phân vùng `season_id`) và
  `gold.match_live`, schema lấy từ `pipelines/streaming/events.py`; tạo `svc_stream` và cấp quyền trên đúng hai bảng ấy.
- `stream`: `spark-submit --master local[2]`, một job `pipelines/streaming/job.py`, checkpoint trên volume
  `stream_checkpoint`; chết thì compose khởi động lại (`restart: on-failure:5`) và job chạy tiếp từ checkpoint.
- `replay`: cùng image `epl-stream:dev`; `make replay` gửi một mùa (`pipelines/streaming/replay.py`); lệnh mặc định là
  `pipelines/streaming/status.py` (phần Kafka của `make smoke-stream`).
- `make down-stream` dừng `stream`, `kafka`, giữ topic và checkpoint; `make down` dừng mọi thứ; `make clean` xoá cả hai volume.
- Đổi `infra/spark/Dockerfile`: `docker compose -f infra/docker-compose.yml --profile streaming build stream` (`make build`
  không build image của profile).

## Luồng: quyết định

- Spark ghi Iceberg qua Polaris bằng REST catalog và credential vending: header
  `X-Iceberg-Access-Delegation: vended-credentials`, `S3FileIO` của `iceberg-aws-bundle`. Container `stream` không có
  khoá S3 nào; MinIO nhận credential STS mà Polaris cấp cho đúng bảng. Đã chạy thật với Iceberg 1.12.0 + Polaris 1.9.0.
- Container không có internet lúc chạy: mọi jar nằm sẵn trong image, ghim bản và kiểm SHA-1; không `--packages`, không Ivy.
- Quyền của `svc_stream`: `TABLE_READ_PROPERTIES`, `TABLE_READ_DATA`, `TABLE_WRITE_DATA`, `TABLE_WRITE_PROPERTIES` trên
  `bronze.match_events` và `gold.match_live`, cấp theo bảng, không theo namespace. Không `TABLE_CREATE`, `TABLE_LIST`,
  `TABLE_DROP`: hai bảng do `stream-init` tạo bằng root. `make smoke-stream` kiểm 403 khi đọc bảng khác, liệt kê, tạo, xoá.
- Giới hạn: quyền namespace của lô vẫn phủ hai bảng này (`svc_ingest` ghi được `bronze.*`, `svc_transform` ghi được
  `gold.*`). Code của lô không đọc, không ghi chúng; quyền không chặn.
- Tin nhắn: mỗi trận một tin `full_time`, key `match_id` (cùng trận cùng partition), value là JSON theo
  `contracts/schemas/match_event.schema.json`. Chỉ tỉ số và hai đội; không trọng tài, HLV, khán giả.
  Nguồn gốc trong tin: `_source_id`, `_event_ts` (giờ bóng lăn theo file, file không có giờ hết trận), `_produced_at`,
  `_run_id` (một lần replay). Spark thêm `_kafka_topic`, `_kafka_partition`, `_kafka_offset`, `_kafka_ts`,
  `_stream_query_id`, `_stream_batch_id`, `_ingested_at`.
- Tin sai hợp đồng (không phải JSON, thiếu trường, sai kiểu, trường lạ) sang `epl.dlq.v1` kèm lý do, topic, partition, offset;
  micro-batch vẫn chạy tiếp. Ghi DLQ là ít nhất một lần.
- Đúng một lần vào bronze: Spark giữ offset trong checkpoint; commit bronze mang thuộc tính snapshot
  `epl.stream.batch = <query id>:<batch id>`; micro-batch chạy lại sau sự cố thấy thuộc tính ấy thì không ghi nữa (cách
  sink Iceberg của Flink giữ checkpoint id). Đã thử: xoá `commits/7` trong checkpoint, khởi động lại → log
  `"bronze": "skipped (batch already committed)"`, bronze vẫn 760 dòng, không offset nào hai lần.
- Phát lại không đếm đôi: mỗi micro-batch tính lại cả mùa có trong batch từ bronze (`events.match_live_sql`: tin mới nhất của
  mỗi `match_id`), rồi `MERGE INTO gold.match_live` theo `(season_id, team)`. Gửi lại một mùa: bronze có hai bản, gold như cũ.
  Sửa tỉ số một trận: gửi lại tin của `match_id` ấy, tin mới nhất thắng.
- Cùng câu SQL chạy trong Spark (job) và DuckDB (test, smoke); `make smoke-stream` so hai kết quả.
- Thứ hạng: điểm, hiệu số, bàn thắng, rồi tên đội. Giải dùng đối đầu sau bàn thắng; không làm ở đây.
- Số đo vận hành không vào `ops`: `svc_stream` chỉ có quyền trên hai bảng. Mỗi micro-batch in một dòng JSON
  (`docker compose -f infra/docker-compose.yml logs stream`: `records_in`, `records_valid`, `records_dlq`, `bronze`, `lag`,
  `duration_ms`) và ghi cùng các số ấy vào thuộc tính snapshot `epl.stream.*` của commit bronze
  (`iceberg_load_table_response` hay bảng `match_events.snapshots` của Spark đọc được).
- Lag = số tin trong topic sau offset của micro-batch; `status.py` tính từ checkpoint, không dùng consumer group.
- Bảo trì: `bronze.match_events` không bảo trì (append-only như bronze của lô; mỗi micro-batch một file, ba mùa ~41 file).
  `gold.match_live`: job expire snapshot mỗi 20 micro-batch, giữ 10 (`EPL_STREAM_EXPIRE_EVERY`, `EPL_STREAM_KEEP_SNAPSHOTS`).
  Hai bảng tạo với `write.metadata.delete-after-commit.enabled`: giữ 20 file metadata cũ (đo: 21 file `metadata.json`).
- Asset `iceberg_maintenance` của lô bỏ qua hai bảng (`STREAM_TABLES` trong `orchestration/lakehouse.py`): nó xoá file mồ
  côi ở tuổi 0 phút, có thể xoá file Spark đang ghi dở. `make parity` cũng bỏ qua `gold.match_live` (lô không có bản tương ứng).
- Tắt profile: không service nào của luồng chạy, lô không đọc bảng luồng; `make run` ra cùng số (đo lại sau khi có
  `match_live` trong gold: `RUN_SUCCESS`, dbt `PASS=47 WARN=8 ERROR=0`, `make parity` 21/21).
- RAM: driver 512 MB heap, `-XX:+UseSerialGC`, giới hạn metaspace, code cache, direct memory; `MALLOC_ARENA_MAX=2`.

| Phương án khác | Vì sao chưa | Khi nào chọn |
|---|---|---|
| Consumer Python ghi qua DuckDB bằng `svc_stream` | không cần JVM (~950 MB), nhưng tự lo offset, đúng-một-lần và MERGE | máy dưới 2 GB RAM trống cho Docker |
| Bảng `ops.stream_metrics` | `svc_stream` phải có quyền trên bảng thứ ba | khi cần panel Superset về luồng: cấp thêm một bảng append |
| Đọc `silver.fact_match` để phát lại | `svc_stream` phải đọc silver | khi phát lại dữ liệu đã làm sạch thay vì file thô |
| Flink | thêm một hệ thống; sink Iceberg của Flink có sẵn đúng-một-lần | luồng thật, độ trễ dưới giây |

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
| `make up-lite`: cổng 3000 hay 8088 bận | stack đầy đủ đang chạy | `make down` trước |
| `make run` đỏ ở `bronze_wiki_managers` (hay lúc tải Zenodo): `CERTIFICATE_VERIFY_FAILED` | mạng có proxy ký lại TLS; container không biết CA của proxy (`--secret ca` chỉ giúp lúc build) | chép CA bundle của proxy vào `data/ca.crt`, bỏ dấu `#` dòng `EPL_CA_BUNDLE` trong `infra/.env` (compose chuyển nó thành `REQUESTS_CA_BUNDLE` trong container), `make up` lại; hoặc chạy `python -m pipelines.run_local` một lần trên máy (venv) để có sẵn `data/cache/wikipedia/` và `data/bronze/raw/`, container đọc cùng thư mục |
| Lượt sau báo `raw file unchanged since the last load: bronze not appended` dù lượt trước đỏ | lượt trước đã ghi Bronze rồi mới đỏ ở bước sau | đúng như thiết kế: Bronze giữ lần nạp ấy; sửa lỗi rồi `make run` lại, các asset sau đọc lần nạp mới nhất |
| Polaris healthcheck: `curl: not found` | image Polaris không có curl | hỏi `/q/health/ready` bằng `/dev/tcp` của bash |
| Superset với metadata Postgres: `ModuleNotFoundError: No module named 'psycopg2'` | image `apache/superset` không kèm driver Postgres | `psycopg2-binary==2.9.13` trong `superset/Dockerfile`, `make build` |
| `infra/.env` cũ: `The "DAGSTER_PG_PASSWORD" variable is not set. Defaulting to a blank string.` | `infra/.env` chép từ `.env.example` trước khi có khoá mới | mọi lệnh `make` thêm khoá còn thiếu từ `.env.example` |
| `iceberg_expire_snapshots(…, retain_last := 2)` trả `deleted_snapshots` 0 | không truyền `older_than` thì chỉ snapshot đủ cũ mới được xét | thêm `older_than := now()::TIMESTAMP` |
| `iceberg_rewrite_data_files(…)` trả 0 file được gộp dù bảng có 4 file dữ liệu và 3 file delete | ngưỡng mặc định (số file tối thiểu, cỡ file) | `rewrite_all := true`, chỉ gọi khi bảng có hơn một file sống |
| Expire xong, file cũ vẫn trên MinIO | `iceberg_expire_snapshots` chỉ sửa metadata | `LakeStore.maintain` tự xoá file mồ côi |
| `make smoke`: `svc_bi denied Iceberg maintenance on gold  -- statement succeeded` | hàm bảng của DuckDB chỉ commit khi kết quả được đọc hết; `con.execute(sql)` chưa đọc | `con.execute(sql).fetchall()` |
| `make parity`: `gold.bq4_summary -- no run_local counterpart`; `gold.bq1_match_totals -- columns differ: only lake ['xg_usable']` | `sprt.main` chỉ ghi `results/bq4_summary.csv`; vế Python thiếu cột cờ của model dbt | `sprt.main` ghi thêm `gold/bq4_summary.parquet`; `parity.py` thêm `xg_usable` |
| `make up-stream`: `kafka-init` thoát mã 1, `MultipleArgumentsForOptionException: Found multiple arguments for option topic` | `kafka-topics.sh --describe` chỉ nhận một `--topic` | một biểu thức: `--topic 'epl[.].*'` |
| `docker pull spark:…`: `429 Too Many Requests` | Docker Hub giới hạn số lần tải | thử lại sau; hoặc `docker pull public.ecr.aws/docker/library/spark:<tag>` rồi `docker tag` về tên gốc |
| Container `stream` ~1,5 GB RAM | heap G1 640 MB giữ nguyên, cộng metaspace, code cache, vùng malloc | `--driver-memory 512m`, `-XX:+UseSerialGC`, giới hạn ngoài heap, `MALLOC_ARENA_MAX=2`: ~950 MB |
| Log `stream`: `WARN Spark3Util: Failed to load catalog: gold` khi expire snapshot | `table => 'gold.match_live'` bị đọc `gold` là tên catalog | tên đủ: `table => 'lake.gold.match_live'` |
| Log `stream`: `Inferring rest.auth.type=oauth2` | Iceberg 1.12 muốn khai rõ kiểu xác thực | `spark.sql.catalog.lake.rest.auth.type=oauth2` |
| Thử sự cố bằng tay (xoá `commits/N` của checkpoint): `SparkConcurrentModificationException … .N.crc already exists` | còn file `.N.crc` đi kèm | xoá cả `commits/N` lẫn `commits/.N.crc` |
| `make replay` lần đầu in `Failed to acquire idempotence PID … Coordinator load in progress: retrying` | Kafka vừa lên, coordinator chưa sẵn | không cần làm gì: producer tự thử lại |

## Đoạn nên trích lên trang

| Mục trang | File : chỗ | Nói gì |
|---|---|---|
| `#kien-truc` | `infra/docker-compose.yml`: service `polaris-bootstrap`, `polaris` | Polaris lưu trên Postgres, bootstrap một lần, healthcheck không cần curl |
| `#kien-truc` | `infra/polaris/bootstrap.py`: `ACCESS`, `create_catalog` | ba principal và quyền tối thiểu; storage config cho MinIO (`kmsUnavailable`, `pathStyleAccess`) |
| `#kien-truc` | `infra/smoke.py`: `denied`, `main` | thử khói: ghi bronze được, svc_bi bị chặn đọc bronze và ghi mọi nơi |
| `#kien-truc` | `Makefile`: `up`, `smoke`, `run`, `parity`, `up-lite` | năm lệnh của người học |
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
| `#tai-lap` | `infra/parity.py`: `compare`, `sql_halves`; `Makefile`: `parity` | so từng bảng gold với `run_local` |
| `#kien-truc` | `infra/postgres/init.sh`; `infra/dagster/dagster.yaml` | một database, một user mỗi service; Dagster trên Postgres |
| `#mo-hinh-du-lieu` | `orchestration/lakehouse.py`: `LakeStore.maintain`, `_orphans`; `definitions.py`: `iceberg_maintenance` | gộp file, hết hạn snapshot, xoá file mồ côi; bronze giữ nguyên |
| `#duong-toi-thieu` | `infra/docker-compose.yml`: `superset-lite`; `infra/superset/register.py`: `LITE` | Superset đọc `epl_local.duckdb` chỉ-đọc |
| `#luong` | `infra/docker-compose.yml`: `kafka`, `stream-init`, `stream`; `Makefile`: `up-stream`, `replay`, `smoke-stream` | profile `streaming`, tắt thì lô y như cũ |
| `#luong` | `infra/polaris/bootstrap.py`: `STREAM`, `create_stream_tables` | `svc_stream` chỉ có quyền trên hai bảng |
| `#luong` | `pipelines/streaming/job.py`: `make_process` | DLQ, đúng một lần vào bronze, MERGE gold |
| `#luong` | `pipelines/streaming/events.py`: `match_event`, `match_live_sql` | tin nhắn của một trận; bảng xếp hạng chạy dần, không đếm đôi |
