# HANDOFF — data-management-visualization

Chỉ việc còn dở. Xong việc nào thì xoá nó khỏi đây.

## CHƯA LÀM

- Trang đồ án: các trích dẫn sách và bài báo ở `#nguon` chưa đối chiếu với bản in; độ đủ của bảng thay HLV Wikipedia ở các
  mùa cũ (2005/06 chỉ 3 dòng) chưa kiểm với nguồn thứ hai.

## NỢ

Giới hạn của hạ tầng trong `starter/infra/`. Trang đồ án đã ghi đúng như vậy; làm xong mục nào thì sửa trang.

- Metadata của Dagster và Superset nằm trong SQLite; tài liệu nhóm dùng Postgres. Postgres chỉ giữ Polaris.
- Không có luồng: compose không có Kafka, Spark (bước Phase 2 của mẫu).
- Không có bảo trì Iceberg (gộp file nhỏ, hết hạn snapshot, xoá file mồ côi): mỗi lượt `make run` thêm snapshot cho mọi bảng.
- Đường lùi `make up-lite` chưa có service Superset; trang chỉ ghi URI để tự nối.
- Chưa đo lại sau khi thêm panel: so từng bảng `gold.*` của `make run` với `run_local` (hiện 17 bảng trong `staged_tables`).

## CHỜ CHỦ TRANG

- Trang đồ án: phần hiện mặc định khoảng 13.600 chữ, đích của review là 7.500. Ý lõi các khái niệm, “Làm gì”, “Xong khi”
  và bốn BQ đã chừng ấy; muốn gần đích phải gập cả “Làm gì” hay phần kết quả của BQ. Chủ trang chọn giữ hay gập.
- Hỏi nhóm (trang đồ án, `#hoi-nhom`): tài liệu nhóm (README, `architecture.md`, `contracts/`) còn mô tả phần cầu thủ FPL
  (UC-01, UC-02). Phần ấy có còn trong phạm vi nộp không? Có thì thêm theo `#them-bq` (nguồn mới + BQ mới); không thì bỏ câu
  hỏi ở trang đồ án và ở đây.
- Báo nhóm (trang đồ án, `#hoi-nhom`): xG của bộ Zenodo từ 2019/20 không khớp trận (luật DQ-301); BQ-1 bộ B và
  BQ-3 hiệu số xG đã bỏ. Nhóm chọn bỏ xG hay thêm một nguồn xG thứ hai, và có báo lỗi cho tác giả bộ dữ liệu không.
