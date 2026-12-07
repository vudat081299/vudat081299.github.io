# HANDOFF — data-management-visualization

Chỉ việc còn dở. Xong việc nào thì xoá nó khỏi đây.

## CHƯA LÀM

- Trang môn, hình 8.6 (`b8-nhieu-phan-phoi`): bốn tháng đều một đỉnh nên box, violin, strip kể cùng một chuyện. Cho một
  tháng hai cụm (ngày lạnh, ngày ấm) để thấy boxplot giấu hai đỉnh; sửa caption theo.
- Trang môn, hình lỗi màu ở `b9-loi-mau`: hàng "cầu vồng" đang dùng bảng màu định tính của trang, độ sáng gần phẳng, không cho
  thấy độ sáng nhảy. Vẽ thang cầu vồng thật (cần token màu riêng) kèm hàng xám cùng độ sáng.
- Trang môn, hình density hai giới ở `b8-vai-phan-phoi`: đường bắt đầu ở khoảng −5 tuổi; cắt tại 0 tuổi.
- Trang đồ án: các trích dẫn sách và bài báo ở `#nguon` chưa đối chiếu với bản in; độ đủ của bảng thay HLV Wikipedia ở các
  mùa cũ (2005/06 chỉ 3 dòng) chưa kiểm với nguồn thứ hai.
- Dữ liệu: `WeekDay` lệch ngày ở 1.843 dòng từ 2019/20 (`starter/docs/dq-issues.md`). Kiểm `Time` các mùa ấy với một lịch
  thi đấu thứ hai; nếu `Time` cũng lệch thì thứ tự trận trong một ngày của BQ-4 và `kickoff_ts` đổi. Sau đó quyết có thêm
  luật DQ-109 không (thêm luật thì số dbt ở `#so-phai-ra` đổi).

## NỢ

Giới hạn còn lại của `starter/`; trang đồ án và `starter/report/limitations.md` (S-xx) đã ghi đúng như vậy.

- Bronze (`zenodo_matches_raw`, `match_events`) không bao giờ gộp file: mỗi lần nạp thêm một snapshot.
- Quyền `TABLE_WRITE_DATA` của Polaris không tách thêm với sửa; quyền namespace của lô phủ cả hai bảng luồng.
- Không có lệnh xoá riêng trạng thái luồng (checkpoint, topic): hiện chỉ `make clean`.

## CHỜ CHỦ TRANG

- Trang môn, bản đồ môn (`#tong-quan`, `POS` trong JS, `mapV`): vẽ bài 8, 10, 11 là ba nhánh song song nhập lại ở bài 9,
  trong khi thứ tự trang là 9 → 10 → 11 → 12, bài 9 chỉ dựa vào 7, 8 và bài 11 dựa vào bài 10. Giữ ý "nhánh theo loại dữ liệu"
  hay vẽ 10, 11 thành nhánh rẽ sau bài 7 không nhập lại?
- Trang đồ án: phần hiện mặc định khoảng 13.600 chữ, đích của review là 7.500. Ý lõi các khái niệm, “Làm gì”, “Xong khi”
  và bốn BQ đã chừng ấy; muốn gần đích phải gập cả “Làm gì” hay phần kết quả của BQ. Chủ trang chọn giữ hay gập.
- Hỏi nhóm (trang đồ án, `#hoi-nhom`): tài liệu nhóm (README, `architecture.md`, `contracts/`) còn mô tả phần cầu thủ FPL
  (UC-01, UC-02). Phần ấy có còn trong phạm vi nộp không? Có thì thêm theo `#them-bq` (nguồn mới + BQ mới); không thì bỏ câu
  hỏi ở trang đồ án và ở đây.
- Báo nhóm (trang đồ án, `#hoi-nhom`): xG của bộ Zenodo từ 2019/20 không khớp trận (luật DQ-301); BQ-1 bộ B và
  BQ-3 hiệu số xG đã bỏ. Nhóm chọn bỏ xG hay thêm một nguồn xG thứ hai, và có báo lỗi cho tác giả bộ dữ liệu không.
- Hỏi giảng viên: hạn nộp, thời lượng demo, sản phẩm nộp (`starter/docs/scope.md`, bảng TBD).
