# Quyết định — gốc repo

Quyết định chủ trang đã chốt cho trang chủ và cho những gì vắt qua nhiều project.
Tra theo file: `python3 tools/decisions.py find <file>`.

<!-- index:start -->
- REPO-001 · Nội dung trước, UI sau · `repo`
- REPO-002 · Mô tả trên trang chủ chỉ nói chủ đề · `data/collection.json`
- REPO-003 · Trang chủ tự chứa, không dùng bộ web-builder · `index.html`
- REPO-006 · Các môn cao học giữ thứ tự hiện có · `data/collection.json`
- REPO-007 · Danh sách WITHHELD do chủ trang quyết, không ghi lý do · `tools/lint-collection.py`, `.github/workflows/deploy.yml`
- REPO-008 · Trang sách: cắt câu không mang kiến thức · `pages/*.html`, `cooking/*.html`
- REPO-009 · Mỗi gạch đầu dòng một commit · `repo`
- REPO-010 · Mặc định khoảng 5–7 agent một đợt · `repo`
- REPO-011 · Quyết định, việc dở, nhật ký: ba file riêng · `repo`
- REPO-012 · Mỗi project có bộ file bắt buộc · `repo`
- REPO-013 · Luật ở trong repo, memory chỉ giữ thiết lập máy · `repo`
- REPO-014 · Deploy chỉ chạy sau khi CI xanh · `.github/workflows/deploy.yml`
- REPO-016 · Tiêu đề tab và tên trang trên thanh trên cùng bằng tiếng Anh · `pages/*.html`, `cooking/*.html`, `masters-degree/**/*.html`
- REPO-017 · Hai lớp cổng: commit và CI · `tools/hooks/pre-commit`, `**/tools/check.sh`, `.github/workflows/gates.yml`
- REPO-018 · Tài liệu .md viết ngắn và thẳng · `repo`
- REPO-019 · Không chặn force-push ở GitHub · `repo`
- REPO-021 · Trang chủ có một danh sách ẩn, bật bằng ⇧? hoặc gõ ? vào ô tìm kiếm · `data/collection.json`, `index.html`
- REPO-022 · Trang chủ gom section thành ba khu, khu đầu là việc đang học · `data/collection.json`
- REPO-023 · Trang chủ đen, trắng, một màu xanh lá · `index.html`
- REPO-024 · Mọi trang theo theme hệ điều hành ở lần mở đầu · `repo`
- REPO-025 · Viền một hoặc hai cạnh thì không bo góc · `repo`
- REPO-026 · Trang dạy học đọc được ở hai độ sâu: khung xương và Đọc liền · `masters-degree/**`, `pages/*.html`
- REPO-027 · Khung xương đúng và đủ; tỉ lệ chữ chỉ là chỉ báo · `masters-degree/**`, `pages/*.html`
- REPO-028 · Sổ quyết định chỉ ghi hành vi; giao diện sống ở token và CSS · `repo`

Sổ của từng project: [`cashy/DECISIONS.md`](cashy/DECISIONS.md), [`facts/DECISIONS.md`](facts/DECISIONS.md), [`masters-degree/big-data-storage-processing/DECISIONS.md`](masters-degree/big-data-storage-processing/DECISIONS.md), [`masters-degree/class-schedule/DECISIONS.md`](masters-degree/class-schedule/DECISIONS.md), [`masters-degree/data-management-visualization/DECISIONS.md`](masters-degree/data-management-visualization/DECISIONS.md), [`masters-degree/data-science-roadmap/DECISIONS.md`](masters-degree/data-science-roadmap/DECISIONS.md), [`masters-degree/thesis-topic-selector/DECISIONS.md`](masters-degree/thesis-topic-selector/DECISIONS.md), [`md-annotate/DECISIONS.md`](md-annotate/DECISIONS.md), [`pages/DECISIONS.md`](pages/DECISIONS.md), [`step-planner/DECISIONS.md`](step-planner/DECISIONS.md), [`translation-drill/DECISIONS.md`](translation-drill/DECISIONS.md).
<!-- index:end -->

## REPO-001 · Nội dung trước, UI sau
08/09/2026 · `repo`

Khối lặp: chữ ở `data/*.json`, UI đọc bằng vòng lặp. Khối độc nhất: chữ ở HTML. Trang văn xuôi không tách.

## REPO-002 · Mô tả trên trang chủ chỉ nói chủ đề
08/09/2026 · `data/collection.json`

`desc` nói trang dạy gì, không kể trang có bộ phận hay tính năng gì. Đếm nội dung thì được ("~79 lối
ngụy biện"), đếm bộ phận trang thì không ("16 mô hình tương tác"). Trang công cụ: việc nó làm là chủ đề.

## REPO-003 · Trang chủ tự chứa, không dùng bộ web-builder
21/09/2026 · `index.html`

`index.html` có `<style>` riêng (prefix `ix-`), không link `web-builder.css`. Đừng ráp lại vào bộ.

## REPO-006 · Các môn cao học giữ thứ tự hiện có
21/09/2026 · `data/collection.json`

Không có luật xếp, vì repo không có tín hiệu học kỳ.

## REPO-007 · Danh sách WITHHELD do chủ trang quyết, không ghi lý do
21/09/2026 · `tools/lint-collection.py`, `.github/workflows/deploy.yml`

Trang trong `WITHHELD` không có trên trang chủ và không lên web (`--exclude` trong `deploy.yml`). Không ghi
lý do, vì repo public. Đừng thêm hay bỏ dòng nào mà không hỏi chủ trang.

## REPO-008 · Trang sách: cắt câu không mang kiến thức
07/09/2026 · `pages/*.html`, `cooking/*.html`

Trang đọc như sách: cắt credit công cụ, câu nói với người đặt trang, câu tự khen trang, câu độn.
Chi tiết: `.claude/rules/book-pages.md`.

## REPO-009 · Mỗi gạch đầu dòng một commit
14/08/2026 · `repo`

Yêu cầu nhiều gạch thì mỗi gạch một commit, cổng xanh ở mọi commit, push một lần cuối.

## REPO-010 · Mặc định khoảng 5–7 agent một đợt
24/09/2026 · `repo`

Ước lượng trước khi sinh agent; chủ trang nói số khác thì theo số ấy. Phiên chính tự làm bước ghép và soát cuối.

## REPO-011 · Quyết định, việc dở, nhật ký: ba file riêng
28/09/2026 · `repo`

Quyết định ở `DECISIONS.md`, việc dở ở `HANDOFF.md`, nhật ký ở `HISTORY.md`. Mỗi quyết định ghi phạm vi.

## REPO-012 · Mỗi project có bộ file bắt buộc
28/09/2026 · `repo`

Bản đồ project và bảng file bắt buộc ở CLAUDE.md gốc; luật dựng trang ở `.claude/rules/`.
`tools/lint-structure.py` kiểm.

## REPO-013 · Luật ở trong repo, memory chỉ giữ thiết lập máy
28/09/2026 · `repo`

Luật, quyết định, việc dở, mẹo làm việc: commit vào repo. Memory chỉ giữ thiết lập riêng của một máy.
Chuyện riêng tư không lên repo. Không chắc ghi vào đâu thì hỏi chủ trang.

## REPO-014 · Deploy chỉ chạy sau khi CI xanh
28/09/2026 · `.github/workflows/deploy.yml`

Deploy chạy sau khi "Cổng chất lượng" xanh trên một lần push vào `main`, và chỉ khi commit ấy còn là đầu `main`.

## REPO-016 · Tiêu đề tab và tên trang trên thanh trên cùng bằng tiếng Anh
03/08/2026 · `pages/*.html`, `cooking/*.html`, `masters-degree/**/*.html`

Link điều hướng và thân trang giữ tiếng Việt. Ngoại lệ: `<title>` của data-science-roadmap
(DS-016), `web-builder/templates/` (bản chép từ kit gốc, đồng bộ sẽ ghi đè). Nguồn: 7db789b.

## REPO-017 · Hai lớp cổng: commit và CI
29/09/2026 · `tools/hooks/pre-commit`, `**/tools/check.sh`, `.github/workflows/gates.yml` · thay cho REPO-015

Cổng của mỗi project là `tools/check.sh`. Commit chạy cổng gốc và cổng của project bị chạm; CI chạy tất cả.
Không có hook sau mỗi lần sửa file, không có pre-push. Vì: bộ bốn lớp phức tạp quá mức, và CI đã chặn deploy.

## REPO-018 · Tài liệu .md viết ngắn và thẳng
29/09/2026 · `repo`

Mỗi dòng một ý, chỉ ghi luật đang áp dụng, không kể lịch sử. Cách viết: CLAUDE.md gốc, mục *Viết tài liệu*.

## REPO-019 · Không chặn force-push ở GitHub
29/09/2026 · `repo`

Chủ trang để `main` cho phép force-push. Agent vẫn phải hỏi trước khi force-push (CLAUDE.md gốc, mục Git).

## REPO-021 · Trang chủ có một danh sách ẩn, bật bằng ⇧? hoặc gõ ? vào ô tìm kiếm
08/11/2026 · `data/collection.json`, `index.html` · thay cho REPO-020

Khoá `hold` trong `collection.json` là danh sách ẩn, chia nhóm: Money & Career (Wealth Roadmap, Hidden Curriculum,
Cashy), Projects (Web Builder, Loto), Reference (Fact, Scooter Maintenance). Máy tính: ⇧? (Shift +
phím `/`) bật bảng nổi, thả phím vẫn hiện; ⇧? lần nữa, bấm ra ngoài, nút đóng hoặc Esc thì ẩn. Điện thoại: gõ đúng
`?` vào ô tìm kiếm thì bảng hiện thành bottom sheet. Trang trong đó vẫn deploy; đây là giấu link, không phải bảo mật.

## REPO-022 · Trang chủ gom section thành ba khu, khu đầu là việc đang học
08/11/2026 · `data/collection.json` · thay cho REPO-005

Now studying: Master's Degree, Data & AI. Foundations: Science, Thinking & Communication, Book Summaries. Life &
Tools: Everyday, Cooking, Tools. Khu đầu được tô nổi để việc đang học dễ với tới nhất. Class Schedule đứng đầu
Master's Degree. Data & AI theo lộ trình: ML 101 → Mathematics for ML → ML & DL → Experimentation & Causal →
Working with AI. Đừng tự đổi.

## REPO-023 · Trang chủ đen, trắng, một màu xanh lá
08/11/2026 · `index.html`

Có theme sáng và tối; chưa chọn thì theo hệ điều hành (khoá `hub-theme`). Xanh lá chỉ cho thứ mắt cần tìm: khu
đang học, số section, chip phím khi rê, focus. Chữ nào cũng ≥ 4,5:1 trên nền thật của nó (`tools/smoke-index.js` đo).

## REPO-024 · Mọi trang theo theme hệ điều hành ở lần mở đầu
09/11/2026 · `repo`

Chưa lưu lựa chọn thì trang theo `prefers-color-scheme`, đặt trước lần vẽ đầu. Trang có nút đổi theme thì lựa
chọn đã lưu thắng. Trang chỉ có một theme phải làm thêm theme còn lại. `tools/smoke-theme.js` đo mọi trang.

## REPO-025 · Viền một hoặc hai cạnh thì không bo góc
15/11/2026 · `repo`

Khối chỉ có viền ở một hoặc hai cạnh (kể cả vạch bằng `box-shadow: inset`) thì để góc vuông, vì bo góc làm vạch
mỏng dần ở hai đầu. Viền đủ bốn cạnh thì bo góc tuỳ ý. Muốn nhấn một cạnh thì đổi sang viền đủ bốn cạnh hoặc
một chấm, nhãn màu.

## REPO-026 · Trang dạy học đọc được ở hai độ sâu: khung xương và Đọc liền
15/11/2026 · `masters-degree/**`, `pages/*.html`

Mặc định trang chỉ mở khung xương: mỗi mục một sơ đồ cơ chế và vài câu ý lõi, đủ thấy cả bài và dẫn người đọc
tự đi tìm chi tiết. Chi tiết nằm trong khối gập đặt ngay sau ý nó mở rộng; nút Đọc liền mở tất cả để đọc trọn
như một bài viết. Luật chi tiết và cách rà: `masters-degree/big-data-storage-processing/CLAUDE.md`.

## REPO-027 · Khung xương đúng và đủ; tỉ lệ chữ chỉ là chỉ báo
16/11/2026 · `masters-degree/**`, `pages/*.html`

Khung xương giữ mọi thứ cần để hiểu bài: cơ chế, các bước, con số và ví dụ mà lời giải thích dựa vào.
Chỉ chuyển vào khối gập thứ thật sự là chi tiết. Tỉ lệ chữ khung xương / cả bài chỉ để phát hiện bài lệch xa;
không cắt khung xương cho đạt con số, và bài vượt chỉ báo mà vẫn đúng, đủ, gọn thì giữ nguyên.

## REPO-028 · Sổ quyết định chỉ ghi hành vi; giao diện sống ở token và CSS
21/11/2026 · `repo`

`DECISIONS.md` chỉ ghi điều chủ trang chốt về nghiệp vụ, hành vi: app làm gì, luật, dữ liệu, luồng việc. Chi tiết
giao diện (màu, cỡ, bo góc, hình, khoảng cách, nét đứt hay liền, cao hàng) không ghi thành văn ở đâu: token và CSS là
nguồn duy nhất; đang đẹp thì đừng đổi. CSS gom theo component cha, dùng token thay số thô. Project khác md-annotate dọn
khi có phiên làm việc ở đó.
