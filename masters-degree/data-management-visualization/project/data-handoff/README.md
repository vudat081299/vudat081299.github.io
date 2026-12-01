# Gói bàn giao phần data cho BE

Dùng cho môn làm theo nhóm (2 BQ → 2 data → 2 BE → 1 visualization). Phần data là thư mục `02-data-layer`
của tài liệu nhóm (`../premier-league-tracker/docs/02-data-layer/AGENTS.md`): định nghĩa dữ liệu là gì và thế nào
là đúng. Data không viết pipeline; BE viết. Mọi thứ dưới đây lấy từ `starter/`, nơi đã chạy thật từ đầu tới cuối.

## Giao gì, lấy từ đâu

| Mã | Giao cho BE | File trong team repo | Lấy từ đâu | BE dùng để |
|---|---|---|---|---|
| DL-01 | Sổ nguồn | `contracts/sources.yaml` | chép `contracts/sources.yaml` của gói này (đã điền từ `starter/docs/sources.md`, `zenodo_matches.py`) | tải, kiểm SHA-256, tốc độ gọi Wikipedia |
| DL-02 | Contract dòng thô | `contracts/schemas/*.schema.json` | `starter/contracts/schemas/zenodo_matches.schema.json` (chép nguyên) + `contracts/schemas/wiki_manager_changes.schema.json` của gói; Phase 2: `starter/contracts/schemas/match_event.schema.json` | kiểm từng dòng lúc nạp; dòng sai vào `quarantine.*` |
| DL-03 | Mô hình dữ liệu | `docs/02-data-layer/data-model.md` | chép `starter/docs/data-model.md` | dựng bảng silver, gold: grain, khoá, cột |
| DL-04 | Nguồn gốc, lineage | `docs/02-data-layer/provenance.md` | file cùng tên của gói | thêm cột `_source_id`, `_run_id`… vào mọi bảng bronze |
| DL-05 | Luật chất lượng | `contracts/dq-rules.yaml` | file cùng tên của gói (từ `quality.py`, `dbt/models/silver/schema.yml`) | viết `dbt test`, cổng WAP chặn trước gold |
| DL-06 | Cần đo gì | `docs/02-data-layer/telemetry-spec.md` | file cùng tên của gói | ghi bảng `ops.*` |
| DL-08 | Sổ lỗi dữ liệu | `docs/02-data-layer/issues.md` | chép `starter/docs/dq-issues.md` | biết cột nào hỏng, xử lý ở silver |
| kèm | Từ điển 85 cột | `docs/02-data-layer/data-dictionary.md` | chép `starter/docs/data-dictionary.md` | đặt tên, ép kiểu ở staging |

DL-07 (dashboard "EPL data health") là việc của data, làm sau khi BE giao lại bảng `ops.*`: mẫu có sẵn ở
`starter/infra/superset/register.py` (bốn panel data health trong `CHARTS`).

## Thứ tự giao

1. Đợt 1, để BE dựng bronze: DL-01, DL-02, data-dictionary. BE xong khi `bronze.zenodo_matches_raw` có 9.880 dòng,
   `ops.ingest_checks` có `rows_in = rows_bronze + rows_rejected`.
2. Đợt 2, để BE dựng silver và cổng: DL-03, DL-04, DL-05, DL-08. BE xong khi `dbt build` ra 0 vi phạm luật chặn và
   số vi phạm từng luật warn khớp cột `violations` trong `dq-rules.yaml`.
3. Đợt 3: DL-06. BE xong khi các bảng `ops.*` trong bảng metric có dữ liệu sau một lượt chạy.
4. BE giao lại `contracts/datasets.yaml` (AP-03) và `contracts/serving.yaml` (AP-04, phần `ops.*`) → data làm DL-07.

## Nhận lại từ BE: kiểm gì

- Số dòng: bronze 9.880; `silver.fact_match` 9.880; `silver.fact_team_match` 19.760; 520 đội–mùa.
- Luật: 0/10 luật chặn; DQ-103 7.023, DQ-104 86, DQ-106 521, DQ-201 137; DQ-301 cách ly xG 7 mùa.
- Quyền: `svc_bi` đọc bronze bị 403 (`make smoke` của starter có đủ 17 kiểm tra để so).
- Lần ngược một dòng gold về dòng CSV gốc theo `provenance.md`, mục "Kiểm lần ngược".

## Lệnh để tự lấy lại số (trong `starter/`)

    python -m pipelines.run_local                       # sinh data/ và results/
    sha256sum data/landing/DS-01/ingest_date=*/*.csv     # SHA-256 của DS-01
    cat data/bronze/manifest_wiki.csv                   # revision id 26 trang Wikipedia
    cat results/dq_report.csv                           # số vi phạm từng luật
    python -m pipelines.reporting.data_dictionary       # dựng lại docs/data-dictionary.md

## Sửa trong tài liệu nhóm khi giao

- Tên cột: dùng tên thật của file (`HomeGoal`, `HomeOnTargetShot`, `HomeYellow`, `XGHome`, `Referee`…), không dùng
  `FTHG`, `HY`, `xGH`, `ManagerStartDate`, `HomeAdvantageIndex`: file không có.
- File có 85 cột, không phải 65.
- Mẫu `dq-rules.yaml`, `sources.yaml`, `data-model.md` của nhóm còn viết cho đề tài cầu thủ FPL: thay bằng bản của gói.
- Không gửi `data/`, `results/` (giấy phép CC BY-NC); không ghi tên trọng tài, HLV vào tài liệu nhóm.
