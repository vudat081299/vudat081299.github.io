# HANDOFF — data-management-visualization

Chỉ việc còn dở. Xong việc nào thì xoá nó khỏi đây.

## CHƯA LÀM

- Trang 1 (`sports-monitoring-project.html`) còn tả kế hoạch cũ (lợi thế sân nhà trên football-data, nhóm bảy vai, Streamlit);
  trang 2 đã theo đề tài mới (bốn BQ trên dữ liệu Zenodo, mẫu `epl-performance-monitoring`, DMV-006). Chỉ nhãn thanh trang con và
  nút sang trang 2 đã đổi. Viết lại trang 1 khi chủ trang muốn.
- Trang 2: các trích dẫn sách và bài báo ở `#nguon` chưa đối chiếu với bản in; độ đủ của bảng thay HLV Wikipedia ở các mùa cũ
  (2005/06 chỉ 3 dòng) chưa kiểm với nguồn thứ hai.

## CHỜ CHỦ TRANG

### Hỏi nhóm (trang 2, `#hoi-nhom`)

- Tài liệu nhóm (README, `architecture.md`, `contracts/`) còn mô tả phần cầu thủ FPL (UC-01, UC-02). Phần ấy có còn trong phạm vi
  nộp không? Có thì thêm theo `#them-bq` (nguồn mới + BQ mới); không thì bỏ câu hỏi ở trang 2 và ở đây.

### Trang 1

Câu hỏi của trang đồ án `sports-monitoring-project.html`, mục `#can-xac-nhan` (ba phần: tin nhắn gửi giảng viên,
thư gửi football-data.co.uk, việc nhóm tự chốt). Có câu trả lời thì sửa trang (và `data/sports-monitoring-project.json`
nếu chạm dữ liệu), rồi xoá câu ấy ở trang và ở đây.

### Gửi giảng viên (tin nhắn `#gvMsg`, tám câu)

1. Đề bài đầy đủ, tiêu chí chấm; đề có trong danh sách không; được tự chọn môn thể thao không.
2. Hạn nộp, thời lượng thuyết trình, độ dài báo cáo, ngôn ngữ. Hạn nộp quyết định nút số tuần mặc định của lịch;
   thời lượng quyết định số phút trong `slides`.
3. "Demo" là app chạy trực tiếp, notebook hay video. Trang 2 đang chốt app Streamlit (`#demo`).
4. Có cần phần quản lý dữ liệu (đường ống, lineage) không; "Data Lineage & Provenance" có phải yêu cầu của giảng
   viên không; có bắt buộc HDFS, Spark hay NiFi không. Bắt buộc thì thêm bước vào P2 và ô vào `flow`.
5. Tỉ trọng điểm giữa phương pháp và quản lý dữ liệu cùng trực quan hoá. Bẫy 6 của trang trỏ câu này.
6. Có chấp nhận football-data.co.uk không (điều khoản: chỉ cho cá nhân, chỉ để dự đoán), repo có được công khai
   không. Không chấp nhận thì đổi "Chốt" ở `#top-3` sang B (hoặc C) theo cây chọn; song song, nhóm email
   football-data.co.uk (pha P0).
7. Có bắt buộc một bộ dữ liệu cho cả bốn phương pháp không; có cần dữ liệu Việt Nam không. Chưa kiểm nguồn
   V.League; C chỉ có đội tuyển quốc gia.
8. Chấm theo từng người hay cả nhóm. Theo từng người thì ghi rõ chương của từng vai trong `report`.

### Nhóm tự chốt

- Chủ trang đã chốt A (Premier League). Nếu giảng viên hay football-data.co.uk không đồng ý thì theo cây chọn ở `#chon`
  (trang 1) chuyển sang B; trang 2 khi ấy phải làm lại các bước dữ liệu (`#nguon-du-lieu` tới `#lam-sach`) và câu hỏi.
- Công cụ mặc định Python; ai chưa dùng Streamlit thì xem trước ở P0.
- Ai nhận vai nào; còn bao nhiêu tuần.
