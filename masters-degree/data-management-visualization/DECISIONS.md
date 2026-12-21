# Quyết định — data-management-visualization

<!-- index:start -->
- DMV-002 · Một bản giao diện, màu trang chủ · `masters-degree/data-management-visualization/*.html`
- DMV-003 · Trang đồ án chú giải mọi thuật ngữ · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`
- DMV-004 · Đồ án ghi điều nhóm phải thống nhất · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`
- DMV-006 · Trang đồ án là trang học: nền tảng đứng yên, mỗi câu hỏi là một phần cắm · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`
- DMV-007 · Đồ án chỉ còn một trang: trang học · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`, `data/collection.json`
- DMV-008 · Trang môn theo bộ slide mới, đánh số theo số file · `masters-degree/data-management-visualization/data-management-visualization.html`, `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`
- DMV-009 · Chế độ Ôn thi: chín chương thi, mười đề 100 câu theo tỉ trọng, chấm điểm · `masters-degree/data-management-visualization/data-management-visualization.html`, `masters-degree/data-management-visualization/mock-exam.html`, `masters-degree/data-management-visualization/data/exam/**`
- DMV-010 · Thi thử ở trang riêng, mỗi lần một câu, giải thích tiếng Việt · `masters-degree/data-management-visualization/mock-exam.html`, `masters-degree/data-management-visualization/data-management-visualization.html`
<!-- index:end -->

## DMV-002 · Một bản giao diện, màu trang chủ
16/11/2026 · `masters-degree/data-management-visualization/*.html` · thay cho DMV-001

Chỉ giữ bản màu trang chủ, ở tên `data-management-visualization.html`. Bỏ bản kem và nút "Kem | Xanh".

## DMV-003 · Trang đồ án chú giải mọi thuật ngữ
23/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`

Mọi thuật ngữ, tên viết tắt chuyên ngành, tên công cụ hay tổ chức mà người mới không biết đều có chú giải khi rê hoặc chạm.
Thiếu thì thêm mục vào glossary; trang tự bọc lần đầu thuật ngữ xuất hiện trong mỗi đoạn.

## DMV-004 · Đồ án ghi điều nhóm phải thống nhất
25/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`

Đồ án ghi rõ những điều cả nhóm phải chốt, từ câu hỏi nghiệp vụ tới demo; mỗi pha ghi điều cần thống nhất trước khi làm.
Mỗi câu hỏi nghiên cứu ghi ai dùng kết quả để quyết định gì. Có mục kiến trúc, nói rõ vì sao không dùng kiến trúc dữ liệu lớn.

## DMV-006 · Trang đồ án là trang học: nền tảng đứng yên, mỗi câu hỏi là một phần cắm
29/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`

Chủ trang làm đồ án một mình, không chia vai. Đề tài: bốn câu hỏi nghiệp vụ (BQ-1…BQ-4) do thành viên product của nhóm đặt (Part 1), giữ nguyên văn, trên dữ liệu trận Premier League 2000/01–2025/26 của Zenodo, cộng bảng thay HLV từ Wikipedia.
Trang đồ án dạy khái niệm và dẫn việc từ đầu tới cuối theo thứ tự các bước của mẫu Step Planner `epl-performance-monitoring`; mẫu là sổ quản lý việc, `starter/` là đáp án mà hệ của chủ trang phải tái lập.
Nền tảng (nguồn, Bronze, Silver, cổng chất lượng, Gold, điều phối, dashboard) đứng yên khi câu hỏi đổi; thêm hay thay một BQ chỉ thêm phần của BQ ấy, cộng phần của một nguồn mới khi cần (Bronze, model Silver, luật DQ của nguồn ấy). Phần cầu thủ FPL của tài liệu nhóm chỉ làm khi nhóm xác nhận.

## DMV-007 · Đồ án chỉ còn một trang: trang học
29/11/2026 · `masters-degree/data-management-visualization/sports-monitoring-*`, `masters-degree/data-management-visualization/data/sports-monitoring-*.json`, `data/collection.json` · thay cho DMV-005

Trang chọn đề tài gỡ khỏi luồng chính; `sports-monitoring-build.html` là trang đồ án duy nhất, trang học của đồ án.
Trang chủ và trang môn trỏ thẳng trang đồ án; địa chỉ cũ của trang chọn đề tài chuyển sang mục tương ứng của trang đồ án, không còn nội dung riêng.
Trang đồ án chốt một phương án ở mỗi chỗ phải chọn, kèm phương án khác và lý do không chọn.

## DMV-008 · Trang môn theo bộ slide mới, đánh số theo số file
20/12/2026 · `masters-degree/data-management-visualization/data-management-visualization.html`, `masters-degree/data-management-visualization/sports-monitoring-build.*`, `masters-degree/data-management-visualization/data/sports-monitoring-build.json`

Trang môn dạy lại bộ slide mới, mười bảy file, theo thứ tự file; số bài là số file (2.1, 2.2, 3.2, 3.3, 4, 5.1, 5.2, 6, 7, 8, 9, 11, 14, 15, 16, 17). Id bài cũ giữ nguyên để link nơi khác không gãy; bài mới có id `b3-2`, `b3-3`, `b13`, `b14`.
Chỗ slide sai hay lỗi thời thì trang viết đúng và ghi `slide-note`; kiến thức chưa chắc thì kiểm nguồn rồi mới đưa vào.

## DMV-009 · Chế độ Ôn thi: chín chương thi, mười đề 100 câu theo tỉ trọng, chấm điểm
20/12/2026 · `masters-degree/data-management-visualization/data-management-visualization.html`, `masters-degree/data-management-visualization/mock-exam.html`, `masters-degree/data-management-visualization/data/exam/**`

Trang có hai chế độ: Giáo trình (đủ mọi bài) và Ôn thi (chỉ chín bài thi: 1, 2.1, 2.2, 3.2, 4, 5.1, 6, 7, 8, cộng lối vào trang thi thử). Chế độ nhớ ở trình duyệt; mở thẳng bằng `#on-thi`.
Ngân hàng câu hỏi tiếng Anh, bốn phương án một đáp án đúng, ở `data/exam/<chương>.json`; mười đề, mỗi đề 100 câu chia theo tỉ trọng chương (8, 10, 13, 13, 14, 13, 8, 12, 9). Ngoài đề cố định có đề ngẫu nhiên, luyện theo chương, làm lại câu sai.
Nộp bài thì chấm: số câu đúng, điểm thang 10, tỉ lệ từng chương, xem lại từng câu có giải thích; lưu lịch sử các lần làm. Bài đang làm giữ được khi tải lại trang.

## DMV-010 · Thi thử ở trang riêng, mỗi lần một câu, giải thích tiếng Việt
21/12/2026 · `masters-degree/data-management-visualization/mock-exam.html`, `masters-degree/data-management-visualization/data-management-visualization.html`

Thi thử nằm ở trang riêng `mock-exam.html`; trang môn ở chế độ Ôn thi chỉ còn lối vào, kèm bài làm dở hoặc điểm lần gần nhất. Địa chỉ cũ `#thi-thu` chuyển sang trang thi; lịch sử và bài làm dở giữ nguyên.
Làm bài và xem lại mỗi lần một câu, có lưới số câu để nhảy, đánh dấu xem lại, tiến độ và đồng hồ. Xem lại lọc được theo đúng, sai, bỏ trống, đánh dấu, chương.
Mỗi câu khi xem lại có giải thích tiếng Việt ngay dưới đáp án, giải thích tiếng Anh để phụ, nguồn slide và link về bài học. Luyện theo chương và làm lại câu sai được kiểm từng câu ngay; đề cố định và đề ngẫu nhiên chỉ chấm khi nộp.
