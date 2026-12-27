# Quyết định — pages/

Quyết định chủ trang đã chốt cho từng trang trong `pages/`. Quyết định chung cho `pages/` và `cooking/` ở
`DECISIONS.md` gốc.

<!-- index:start -->
- PAGES-001 · Trang giải thích dễ hiểu mà đủ kiến thức · `pages/*.html`
- PAGES-003 · betting-strategy-lab: không có trên trang chủ nhưng vẫn lên web · `pages/betting-strategy-lab.html`
- PAGES-004 · ML 101 và Toán cho ML: đổi cấu trúc lớn thì chỉ đề xuất · `pages/machine-learning-101.html`, `pages/mathematics-for-machine-learning.html`
- PAGES-019 · ai-native-workflow: agent làm phần lớn vòng đời, người giữ phần quyết và kiểm · `pages/ai-native-workflow.html`
- PAGES-026 · probability-statistics: bên ngoài để ôn, chi tiết để học · `pages/probability-statistics.html`, `pages/data/probability-statistics.json`
- PAGES-027 · Tám trang tóm tắt sách chuyển sang Papers · `pages/books-in-brief.html`, `pages/seeing-like-a-state.html`, `pages/the-art-of-doing-science-and-engineering.html`, `pages/a-short-history-of-nearly-everything.html`, `pages/how-to-lie-with-statistics.html`, `pages/how-to-win-every-argument.html`, `pages/the-little-blue-reasoning-book.html`, `pages/how-money-works.html`
- PAGES-028 · Trang tiếng Anh chuyển sang Papers, thành khoá tám chương · `pages/english-from-the-ground-up.html`
- PAGES-029 · Trang khoa học, tư duy, kinh tế, nhạc, bếp và hai công cụ chuyển sang Papers · `pages/structured-speaking.html`, `pages/debate-argumentation.html`, `pages/psychology.html`, `pages/chemistry.html`, `pages/relativity.html`, `pages/cryptography.html`, `pages/finance-econ-rulebook.html`, `pages/jazz-piano-theory.html`, `pages/hidden-curriculum.html`, `cooking/vietnamese-home-cooking.html`, `cooking/korean-home-cooking.html`, `cooking/european-savoury.html`, `cooking/european-baking.html`, `cooking/food-fundamentals.html`, `json-analysis/index.html`, `read-excel-file-to-table/index.html`
<!-- index:end -->

## PAGES-001 · Trang giải thích dễ hiểu mà đủ kiến thức
09/09/2026 · `pages/*.html`

Dễ hiểu cho người không chuyên, và đủ, đúng kiến thức. Ý nào visualize được thì phải visualize. Khuôn "ba ô"
chỉ là một cách đã dùng, không bắt buộc.

## PAGES-003 · betting-strategy-lab: không có trên trang chủ nhưng vẫn lên web
21/09/2026 · `pages/betting-strategy-lab.html`

Trang nằm trong `UNLISTED` của `tools/lint-collection.py`. Đừng thêm `--exclude` cho nó trong `deploy.yml`.

## PAGES-004 · ML 101 và Toán cho ML: đổi cấu trúc lớn thì chỉ đề xuất
25/09/2026 · `pages/machine-learning-101.html`, `pages/mathematics-for-machine-learning.html`

Tách trang, tách hay đảo chương thì chỉ đề xuất, không tự làm. Danh sách đề xuất ở `pages/HANDOFF.md`.

## PAGES-019 · ai-native-workflow: agent làm phần lớn vòng đời, người giữ phần quyết và kiểm
08/11/2026 · `pages/ai-native-workflow.html`

Trang dạy dùng AI để agent làm nhiều nhất có thể suốt vòng đời phần mềm (dev, ship, bug, tính năng, bảo trì), con người còn giữ gì, và các công ty hàng đầu đã công bố cách làm nào.
Viết cho cả dev lẫn người không chuyên: đơn giản trước, sâu sau; ưu tiên sơ đồ và bảng, giao diện tối giản; thuật ngữ khó có popup mở bằng rê chuột, bàn phím và chạm.
Có bộ AI cho cả đội (file nào, để làm gì, thêm role ra sao) theo đúng cơ chế Claude Code, đối chiếu Codex; secret không bao giờ nằm trong file.

## PAGES-026 · probability-statistics: bên ngoài để ôn, chi tiết để học
08/12/2026 · `pages/probability-statistics.html`, `pages/data/probability-statistics.json`

Ngoại lệ của REPO-026 cho trang này. Bên ngoài mỗi bài chỉ có bối cảnh 1–2 câu (tình huống và câu hỏi bài trả
lời), biểu đồ, ý chính và công thức: đủ cho người đã biết vào ôn, và đủ ngữ cảnh để người mới hiểu biểu đồ nói gì.
Ý chính nói bản thân khái niệm (nó là gì, điều cốt lõi), không nói một hệ quả riêng của demo.
Details theo thứ tự: bài toán, khái niệm (định nghĩa từng thuật ngữ và ký hiệu), vì sao, công thức (giải thích từng
ký hiệu và điều kiện), ví dụ tính tay, đọc biểu đồ, thử, ứng dụng. Câu tự kiểm mở riêng ở Self-check.
Công thức viết bằng ký hiệu toán (TeX, KaTeX vẽ), không viết thành chữ thường.
Cả hai là lớp phủ: hiện đè lên trang, không làm dịch bố cục, đóng bằng nút × hoặc bấm lớp phủ phía sau.
Mặc định là tấm đáy trồi từ dưới lên: cao theo nội dung, tối đa 90% màn hình (không chạm đỉnh), cuộn bên trong,
rộng khoảng 50–60% màn hình máy tính. Nội dung ngắn không đáng một tấm đáy thì mở thành hộp giữa màn hình.
Component giao diện chép từ md-annotate. Mọi nút, nhãn bấm và tiêu đề lớp phủ viết bằng tiếng Anh.
Không câu nào in hai lần giữa bên ngoài và Details; cổng kiến thức kiểm.

## PAGES-027 · Tám trang tóm tắt sách chuyển sang Papers
26/12/2026 · `pages/books-in-brief.html`, `pages/seeing-like-a-state.html`, `pages/the-art-of-doing-science-and-engineering.html`, `pages/a-short-history-of-nearly-everything.html`, `pages/how-to-lie-with-statistics.html`, `pages/how-to-win-every-argument.html`, `pages/the-little-blue-reasoning-book.html`, `pages/how-money-works.html` · thay cho PAGES-023

Trang tóm tắt sách sống ở repo Papers (`https://vudat081299.github.io/Papers/`); trang sách mới cũng viết ở đó.
Tám file cũ ở đây chỉ chuyển hướng, giữ `#mục` của link cũ; không xoá, không đưa lại vào danh mục.
Trang khác muốn trỏ tới một cuốn thì link thẳng sang Papers.

## PAGES-028 · Trang tiếng Anh chuyển sang Papers, thành khoá tám chương
27/12/2026 · `pages/english-from-the-ground-up.html`

Khoá mới ở `https://vudat081299.github.io/Papers/english/`, hướng tới đọc bài báo và viết luận văn. File ở đây chỉ
chuyển hướng, đổi `#mục` cũ sang mục mới; không xoá, không đưa lại vào danh mục.

## PAGES-029 · Trang khoa học, tư duy, kinh tế, nhạc, bếp và hai công cụ chuyển sang Papers
27/12/2026 · `pages/structured-speaking.html`, `pages/debate-argumentation.html`, `pages/psychology.html`, `pages/chemistry.html`, `pages/relativity.html`, `pages/cryptography.html`, `pages/finance-econ-rulebook.html`, `pages/jazz-piano-theory.html`, `pages/hidden-curriculum.html`, `cooking/vietnamese-home-cooking.html`, `cooking/korean-home-cooking.html`, `cooking/european-savoury.html`, `cooking/european-baking.html`, `cooking/food-fundamentals.html`, `json-analysis/index.html`, `read-excel-file-to-table/index.html` · thay cho PAGES-002, PAGES-005, PAGES-025

Mười sáu trang sống ở repo Papers (`https://vudat081299.github.io/Papers/`); trang mới thuộc các chủ đề ấy cũng viết ở đó.
File cũ ở đây chỉ chuyển hướng, giữ `#mục` của link cũ; không xoá, không đưa lại vào danh mục hay danh sách ẩn.
Trang khác muốn trỏ tới một trang trong số này thì link thẳng sang Papers.
