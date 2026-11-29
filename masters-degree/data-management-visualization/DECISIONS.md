# Quyết định — data-management-visualization

<!-- index:start -->
- DMV-002 · Một bản giao diện, màu trang chủ · `masters-degree/data-management-visualization/*.html`
- DMV-003 · Trang đồ án chú giải mọi thuật ngữ · `masters-degree/data-management-visualization/sports-monitoring-project.*`, `masters-degree/data-management-visualization/data/sports-monitoring-project.json`
- DMV-004 · Đồ án ghi điều nhóm phải thống nhất · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`
- DMV-005 · Đồ án có hai trang con: chọn đề tài, rồi làm đề tài A · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`
- DMV-006 · Trang 2 là trang học: nền tảng đứng yên, mỗi câu hỏi là một phần cắm · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`
<!-- index:end -->

## DMV-002 · Một bản giao diện, màu trang chủ
16/11/2026 · `masters-degree/data-management-visualization/*.html` · thay cho DMV-001

Chỉ giữ bản màu trang chủ, ở tên `data-management-visualization.html`. Bỏ bản kem và nút "Kem | Xanh".

## DMV-003 · Trang đồ án chú giải mọi thuật ngữ
23/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-project.*`, `masters-degree/data-management-visualization/data/sports-monitoring-project.json`

Mọi thuật ngữ, tên viết tắt chuyên ngành, tên công cụ hay tổ chức mà người mới không biết đều có chú giải khi rê hoặc chạm.
Thiếu thì thêm mục vào glossary; trang tự bọc lần đầu thuật ngữ xuất hiện trong mỗi đoạn.

## DMV-004 · Đồ án ghi điều nhóm phải thống nhất
25/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`

Đồ án ghi rõ những điều cả nhóm phải chốt, từ câu hỏi nghiệp vụ tới demo; mỗi pha ghi điều cần thống nhất trước khi làm.
Mỗi câu hỏi nghiên cứu ghi ai dùng kết quả để quyết định gì. Có mục kiến trúc, nói rõ vì sao không dùng kiến trúc dữ liệu lớn.

## DMV-005 · Đồ án có hai trang con: chọn đề tài, rồi làm đề tài A
25/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`

Trang 1 dạy đi từ đề tài tới phương án và những điều phải chốt trước khi làm; trang 2 hướng dẫn làm đề tài A từ đầu tới cuối và là khung dùng lại cho dự án sau.
Trang 2 chốt một phương án ở mỗi chỗ phải chọn, kèm phương án khác và lý do không chọn; chỗ giải thích được bằng sơ đồ thì có sơ đồ.
Trang chủ chỉ có một mục đồ án, trỏ trang 1; hai trang nối nhau bằng thanh trang con.

## DMV-006 · Trang 2 là trang học: nền tảng đứng yên, mỗi câu hỏi là một phần cắm
29/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`

Chủ trang làm đồ án một mình, không chia vai. Đề tài: bốn câu hỏi nghiệp vụ (BQ-1…BQ-4, nguyên văn của chủ trang) trên dữ liệu trận Premier League 2000/01–2025/26 của Zenodo, cộng bảng thay HLV từ Wikipedia.
Trang 2 dạy khái niệm và dẫn việc từ đầu tới cuối theo thứ tự các bước của mẫu Step Planner `epl-performance-monitoring`; mẫu là sổ quản lý việc, `starter/` là đáp án mà hệ của chủ trang phải tái lập.
Nền tảng (nguồn, Bronze, Silver, cổng chất lượng, Gold, điều phối, dashboard) đứng yên khi câu hỏi đổi; thêm hay thay một BQ chỉ thêm phần của BQ ấy, và một nguồn mới khi cần. Phần cầu thủ FPL của tài liệu nhóm chỉ làm khi nhóm xác nhận.
