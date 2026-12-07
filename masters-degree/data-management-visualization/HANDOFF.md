# HANDOFF — data-management-visualization

Chỉ việc còn dở. Xong việc nào thì xoá nó khỏi đây.

## CHƯA LÀM

- Hình và panel chưa đạt luật biểu đồ của chính starter (`starter/docs/chart-rules.md`): 6 PNG ở `starter/results/fig/`
  và panel ở `starter/infra/superset/register.py` thiếu tiêu đề là câu trả lời (C-01), dòng nguồn (C-04), dòng bất định
  (C-05), nhãn số thật (C-09). Làm sau khi chủ trang chốt phạm vi (CHỜ CHỦ TRANG).
- `starter/docs/data-freeze.md`: id lượt chạy stack có trước phần lệch BQ-4; cần `make run` (Docker) rồi ghi id mới.

## NỢ

Giới hạn còn lại của `starter/`; trang đồ án và `starter/report/limitations.md` (S-xx) đã ghi đúng như vậy.

- Bronze (`zenodo_matches_raw`, `match_events`) không bao giờ gộp file: mỗi lần nạp thêm một snapshot.
- Quyền `TABLE_WRITE_DATA` của Polaris không tách thêm với sửa; quyền namespace của lô phủ cả hai bảng luồng.
- Không có lệnh xoá riêng trạng thái luồng (checkpoint, topic): hiện chỉ `make clean`.

## CHỜ CHỦ TRANG

- Phạm vi đồ án. Review đối kháng thấy trang và starter nặng ở hạ tầng (Iceberg, Polaris, RBAC, WAP, Dagster, dbt chạy
  song song `silver.py`, luồng Kafka/Spark) và ở độ chặt thống kê (MCD, BH, mô phỏng NB, OC/ASN), còn trực quan hoá — nửa
  môn — là phần mỏng nhất. Chỗ duy nhất đòi lakehouse là bảng traceability nháp của nhóm; Part 1 ghi DuckDB.
  Chủ trang chốt: đề bài có bắt lakehouse và streaming không (hỏi giảng viên nếu chưa rõ)?
  Không bắt thì: `run_local` + DuckDB là đường chính, stack thành phụ lục gập; bỏ luồng và `iceberg_maintenance`; giữ một
  bản Silver; phương pháp về mức brief, phần sâu gập; dồn công vào hình. Phần hiện của trang (khoảng 13.000 chữ) xuống
  khoảng 8.000. Quy mô: 2–4 phiên, sửa starter trước rồi trang và mẫu `step-planner/`.
- Hỏi nhóm (trang đồ án, `#hoi-nhom`): tài liệu nhóm (README, `architecture.md`, `contracts/`) còn mô tả phần cầu thủ FPL
  (UC-01, UC-02). Phần ấy có còn trong phạm vi nộp không? Có thì thêm theo `#them-bq` (nguồn mới + BQ mới); không thì bỏ câu
  hỏi ở trang đồ án và ở đây.
- Báo nhóm (trang đồ án, `#hoi-nhom`): xG của bộ Zenodo từ 2019/20 không khớp trận (luật DQ-301); BQ-1 bộ B và
  BQ-3 hiệu số xG đã bỏ. Nhóm chọn bỏ xG hay thêm một nguồn xG thứ hai, và có báo lỗi cho tác giả bộ dữ liệu không.
- Hỏi giảng viên: hạn nộp, thời lượng demo, sản phẩm nộp (`starter/docs/scope.md`, bảng TBD).
