# `masters-degree/data-management-visualization/` — môn IT5425

- `data-management-visualization.html` (trang môn): tự chứa, dạy lại môn Data Management and Visualization theo
  đúng thứ tự mười ba file slide (1, 2.1, 2.2, 3 … 12). Mở thẳng là chạy.
- Đồ án có một trang, `sports-monitoring-build.html` (DMV-006, DMV-007): trang học, bốn câu hỏi trên 26 mùa
  Premier League. Chữ lặp ở `data/sports-monitoring-build.json`. Tài liệu nhóm chép ở `project/premier-league-tracker/`.
- `sports-monitoring-project.html` chỉ còn là trang chuyển hướng sang trang đồ án: `http-equiv="refresh"`, JS đổi
  hash cũ sang id mới (bảng `MAP`), một link thường. Đừng thêm nội dung vào đó, đừng link tới nó.
- Chỉ nạp font Google. Không build. Trang chủ có mục trang môn và mục đồ án (trỏ trang đồ án); hero trang môn có
  nút sang trang đồ án.
- Không có cổng riêng. Cổng tĩnh của `pages/` chạy tay được, với đường dẫn tuyệt đối:
  `python3 pages/tools/lint-pages.py "$PWD/masters-degree/data-management-visualization/<file>"`.
- Đo hai chế độ đọc (chạy tay, không phải cổng):
  `python3 masters-degree/data-management-visualization/tools/measure-modes.py <file> -v`.

## Bảng màu (DMV-002)

- Một bản giao diện, màu trang chủ: đen, trắng, một xanh lá, tiêu đề Space Grotesk.
- Năm màu: trắng, đen, xanh lá, trắng pha xanh (`--a-soft`), đen pha xanh (`--a`). Cả hai phần dùng `--a` làm `--acc`.
- Xanh tươi `--green` / `--green-hi` chỉ cho chi tiết nhỏ (gạch nhãn, thanh tiến độ, mục đang đọc, gạch chân link,
  mục đã xem); không tô khối lớn. Trong `.map`, `--a` đổi sang `--green-hi` cho tuyến A.
- Hình, `.demo`, `summary` đóng và `.f-bg` nằm trong thẻ trắng nên tô `--inset` (trắng ở theme sáng);
  không đặt `--bg` xám trong thẻ trắng.

## Cấu trúc trang môn

- Thứ tự: thanh trên → `#tong-quan` (hero, cách đọc, lộ trình gợi ý, thẻ câu hỏi từng bài, bản đồ môn) →
  Phần A (bài 1–5) → Phần B (bài 6–12) → `#nguon`.
- Một bài là `<section class="chap part-a|part-b" data-no data-short data-map>`. Mục lục, thẻ câu hỏi, số phút,
  ga trên bản đồ, dòng tiến độ, link bài trước/sau, số hình và số liệu hero đều do JS dựng; đừng viết tay.
- Toạ độ ga trên bản đồ khai trong JS theo id bài (`POS`); thêm bài thì thêm toạ độ.
- Thứ tự trong bài: `.chap-head` (`h2`, `p.chap-q`, `p.chap-links`) → `.skel` (bản đồ bài) → `.chap-tools` (JS điền)
  → `.nodes` (mỗi khái niệm một `article.node`, luôn mở) → `.recap` → `details.quiz`.
- `p.chap-links`: "Dựa vào: … · Dùng lại ở: …", link tới bài hoặc mục khác.
- Hộp trong `.skel` ứng với một mục thì bọc bằng `<a href="#<id mục>" class="sk">` (cả rect lẫn chữ).
- Dòng đầu mỗi `.demo`: `<p class="try"><b>Thử:</b> …</p>`.
- `figcaption` không tự ghi số; JS thêm "Hình <bài>.<k>" và id `hinh-<bài>-<k>` cho figure chưa có id.
- `id` trong bài bắt đầu bằng id của bài: `b1-…`, `b2-1-…`, `b12-…`. Không đổi id đã có: nơi khác link vào.

## Hai độ sâu: khung xương và Đọc liền (REPO-026)

- Mục: `article.node` > `header.node-h` (`span.node-k`, `h3.node-t`) + `div.node-body`. Không dùng `section` cho mục.
- Phần luôn mở của mục: tối đa một hình cơ chế, rồi 1–3 câu ý lõi. Không bảng, code, danh sách, `h4`, ghi chú slide.
- Chi tiết: `details.more` > `summary` + `div.more-body`, đặt ngay sau ý nó mở rộng; một mục có nhiều khối được; không lồng.
- Nhãn `summary` nói rõ bên trong có gì, tốt nhất là câu người đọc sẽ hỏi tiếp; không ghi "Xem thêm".
- Khung xương đứng một mình: không trỏ tới thứ chỉ có trong khối gập; thuật ngữ ở câu lõi, recap, câu quiz được giải
  nghĩa ngay ở phần mở.
- Mở hết thì đọc liền: câu đầu khối gập nối từ ý ngay trên, không lặp, không định nghĩa lại.
- Cỡ khung xương khoảng 25–35% số chữ của bài: chỉ báo để phát hiện bài lệch xa, đo bằng `tools/measure-modes.py`;
  không cắt khung xương cho đạt số (REPO-027).
- Trong một mục và trong một khối gập: hình trước, chữ sau; đoạn văn tối đa ba câu.
- Ghi chú đối chiếu slide: `<p class="slide-note">` cuối `more-body` của khối nó đối chiếu; CSS thêm nhãn "Đối chiếu slide".

## Giao diện

- Màu chỉ khai ở token `:root` / `[data-theme="dark"]`, chép lại bản sáng trong `@media print`.
- Bảng màu biểu đồ `--c1…--c6` trầm: lục, lam than, vàng đất, mận, xám, xanh đá. Chú giải gọi tên màu phải khớp.
- Chữ trắng `.t-on` trên `--c1…--c6`, `--a`, `--b` đạt 4.5:1 ở theme sáng; đổi token thì tính lại.
- SVG tô bằng lớp `f-*`, `s-*`, `t-*`; không ghi mã màu. Mũi tên dùng chung: `url(#arr)`, `url(#arr-a)`, `url(#arr-b)`.
- Marker cố định 8 đơn vị hình (`markerUnits="userSpaceOnUse"`, `refX="4"`): đầu nhọn nằm 4.8 đơn vị sau điểm cuối
  của nét. Nét có mũi tên dừng ở mép đích − 6 (đầu nhọn cách mép 1.2); nét không mũi tên chạm đúng mép hộp.
- Mỗi `path` mang marker chỉ có một nét con (một `M`); nhiều nhánh thì nhiều `path`.
- Nhãn chữ trong hình không nằm đè lên nét.
- `rect.s-line` dùng `--stroke` (3:1 với nền); `path`/`line` `.s-line` giữ `--line-2` cho lưới.
- SVG có `min-width` theo bề rộng viewBox (JS gán `--vbw`), hẹp hơn thì cuộn ngang kèm gợi ý; `.fit` bỏ min-width.
- Ở ≤ 600px, `.skel` hiện danh sách mục do JS dựng; hình bản đồ bài mở bằng nút "Xem bản đồ bài".
- localStorage: `hub-theme` (theme, chỉ ghi khi bấm nút), `dmv-opened` (mục đã xem), `dmv-read-all` (công tắc Đọc liền).
- Mục tính "đã xem" khi nằm trên màn hình ít nhất 1,5 giây; khi in thì không tính.
- Đọc liền mở mọi `details` trừ `details.quiz` và giữ chỗ đang đọc; đáp án quiz chỉ mở khi in.
- Link, hash, `#hinh-…` tới id nằm trong khối gập: JS mở mọi khối tổ tiên rồi cuộn tới.
- In: `beforeprint` mở mọi `details`, `afterprint` trả lại.
- Viền một hoặc hai cạnh thì không bo góc (REPO-025).

## Nội dung

- Không ghi tên giảng viên hay người soạn slide.
- Slide chỉ có hình mà mang kiến thức thì vẽ lại bằng SVG, không nhúng ảnh.
- Kiến thức đề cương có mà slide không dạy: mục ngắn trong bài gần nhất, `p.slide-note` ghi theo đề cương nằm trong khối
  gập của mục ấy.

## Đồ án `sports-monitoring-build.html` (DMV-006, DMV-007)

- Trang đọc JSON bằng `fetch`: chạy `python3 -m http.server` ở gốc repo. Mở bằng `file://` thì `#notice` hiện.
- Chỉ trường tên kết thúc bằng `_html` vào `innerHTML`, kể cả mảng; JS ném lỗi nếu trường khác bị đưa vào.
- Thuật ngữ và nguồn gập chung trong `details#phu-luc`; link hay hash tới đích trong khối gập thì `openTo` mở khối.
- Trang học, một người làm. Mẫu “Giám sát Premier League 2000–2026” (`epl-performance-monitoring`) của
  `step-planner/` là checklist và chỗ người làm ghi (PLAN-047): giải thích, lệnh, số đích chỉ ở trang này, mẫu trỏ
  tới neo. `starter/` là đáp án tham chiếu.
- Hai tầng: nền tảng (nguồn → Bronze → Silver → cổng DQ → Gold qua WAP → Dagster → Superset) và câu hỏi
  (mỗi BQ một phần cắm). Thêm BQ chỉ chạm tầng câu hỏi; nguồn mới thì thêm Bronze, model Silver và luật DQ của nguồn ấy.
- Thứ tự theo các bước của mẫu: `#khoi-dong` → `#bai-toan` (có `#hoi-nhom`) → `#tang-nen` → `#nguon-du-lieu`,
  `#kien-truc`, `#thu-nap`, `#lam-sach`, `#mo-hinh-du-lieu` → `#tang-cau-hoi` → `#so-bq`, `#eda`,
  `#ke-hoach-phan-tich`, `#kiem-chung`, `#phuong-phap` (`#bq-1`…`#bq-4`), `#truc-quan`, `#them-bq` → `#tang-ra`
  → `#gioi-han`, `#demo`, `#bao-cao`, `#tai-lap` (`#xong`) → `#repo`, `#quyet-dinh`, `#kiem-so`, `#phu-luc`.
- Mẫu ở `step-planner/` link vào các id trên; id phải nằm tĩnh trong HTML (lint của step-planner tìm `id="…"`).
  Không đổi, không bỏ id; còn giữ `#lich`, `#vai` cho link cũ. Hash cũ chuyển qua `MOVED` trong JS.
- Mỗi mục (`steps[]`): phần hiện (câu hỏi, vào → ra, khái niệm, “Làm gì”, “Chốt”, “Xong khi”, công sức
  `effort_html`); phần gập (ví dụ số của khái niệm, phương án khác của chốt, bẫy, code). `h2` trùng `steps[].title`.
- “Làm gì” ghi lệnh thật của starter (`make …`, `dbt …`, `dagster …`) và điều phải thấy khi xanh, theo `starter/infra/README.md`.
- `#khoi-dong` có `#cong-suc` (bảng dựng từ `effort_html`), `#duong-toi-thieu` (`min_path_html`), `#khi-nao-lui` (`fallback`).
  Ba chỗ ấy theo các mục cùng tên của `starter/infra/README.md`; README đổi thì sửa theo.
- Hạ tầng trên trang dạy đúng quyết định của `starter/infra/`: dbt build vào file DuckDB tạm rồi asset Python chép sang
  Iceberg; thay bảng bằng `BEGIN; DELETE; INSERT; COMMIT`; cột `_row_order`; WAP `gold_staging` → `gold_audit` →
  `promote_gold`; RBAC ba principal và credential vending. Đổi thì đổi ở starter trước, rồi trang và mẫu.
- Bảng panel ở `#truc-quan` (`panels`) theo `CHARTS` của `starter/infra/superset/register.py`; thêm BQ thì theo luật
  "một module + một dòng `BQ(...)` (+ model dbt `gold_staging/<id>_*.sql`)", `tests/infra/test_registry.py` giữ luật ấy.
- Khái niệm (`learn[]`): `core_html` 1–3 câu luôn hiện; `more_html` là ví dụ số nhỏ trong khối gập.
- Mỗi BQ (`bqs[]`): câu hỏi nghiệp vụ do thành viên product của nhóm đặt (Part 1), nguyên văn (`q`, `q_detail`,
  không sửa chữ), khái niệm, tài liệu nhóm viết gì và vì sao sửa, cách làm, kết quả thật (bảng, hình), bẫy, code,
  “Xong khi”. Sổ BQ dựng từ `bqs[]`.
- Trang không đánh số mục; mỗi mục ghi bước mẫu của nó (`tplNote`). Công thức thêm BQ (`add_bq.steps`) chi tiết hơn
  các thẻ của bước “Thêm một BQ” trong mẫu: mỗi thẻ gom vài bước liền nhau, cùng thứ tự.
- Mỗi chỗ phải chốt thì chốt một phương án và liệt kê phương án khác; không để “tuỳ”.
- Số kết quả, code trích và số bước mẫu sinh bằng `tools/sync-build-data.py <results/>` từ một lần chạy `starter/`,
  từ `starter/` và từ mẫu trong `step-planner/data/templates.json`; `--keep-res` thay `<results/>` khi chỉ đổi code hay mẫu.
  Đừng sửa tay `res`, `src`, `template`, `tpl`, `tpl_titles`. Code trên trang chỉ qua `file` + `fn` (Python, YAML, Makefile,
  SQL; cú pháp `fn` ở đầu tool), không chép tay vào `_html`. Mục khai bước mẫu bằng tên tiếng Anh trong ngoặc của tiêu đề bước (`tpl_en`). Sửa `starter/` hay
  mẫu đổi bước thì chạy lại tool. Không ghi tay số bước hay khoảng bước của mẫu vào HTML, JSON.
- Hình kết quả ghi “Số thật”; hình giả lập ghi “minh hoạ, số giả lập”.
- Không tên trọng tài, HLV: biểu đồ ANOM chỉ giữ số trận, E, O/E, giới hạn; trọng tài gọi bằng chữ cái.
- Hình vẽ bằng SVG từ số tổng hợp trong JSON, không nhúng PNG. Sơ đồ mô tả bằng toạ độ trong `DG` của JS
  (`b` là nền vẽ trước nét); chữ tràn hộp thì console báo “Chữ tràn hộp”.
- Phần cầu thủ FPL trong tài liệu nhóm là mở rộng tuỳ chọn, chỉ làm khi nhóm xác nhận (`#hoi-nhom`).
- `starter/`: README (ánh xạ module → asset Dagster / model dbt, kế hoạch đã khoá), `pipelines/`, `tests/`,
  `samples/` (chỉ dữ liệu tự bịa), `docs/`, `Makefile`, `infra/` (compose, Polaris, smoke, Superset; README tiếng Việt),
  `orchestration/` (asset Dagster, đọc ghi Iceberg), `dbt/`. Không kèm `data/`, `results/`, `.venv`, `infra/.env`. Luật DQ: DQ-001…010 chặn,
  DQ-101…108 và DQ-201, DQ-202 gắn cờ, DQ-301 cách ly cột (chạy tiếp, phân tích bỏ cột ở mùa trượt).

## Thuật ngữ, link, nội dung của trang đồ án

- Mọi thuật ngữ, viết tắt, tên công cụ hay tổ chức lạ với người mới phải có mục trong `glossary` (DMV-003).
- JS (`autoTerms`) tự bọc lần đầu mỗi mục glossary trong mỗi đoạn (`p`, `li`, `td`…). Khoá có chữ hoa khớp đúng hoa
  thường; khoá chữ thường thì không phân biệt.
- Không tự bọc: tiêu đề, link, nút, `summary`, `code`, SVG, `.msg`, `blockquote`, `#thuat-ngu`, `#nguon`; bốn
  phương pháp chính, lợi thế sân nhà, α, β BQ, starter. Chỗ ấy cần chú giải thì bọc tay.
- Bọc thuật ngữ bằng `<span class="term">…</span>`, trong HTML hay trong trường `_html`. Khoá tra là `data-t` hoặc chính
  chữ, khớp `id`, `term` hoặc `aliases` của `glossary`; thiếu thì console báo "Thiếu thuật ngữ".
- Chú giải hiện khi rê chuột, khi focus bàn phím và khi chạm; Esc đóng; luôn nằm trong khung nhìn.
- `#thuat-ngu` dựng từ toàn bộ `glossary` (hai phần), cho khi in và khi đọc trên điện thoại.
- Kết luận trên biểu đồ có nhãn chữ ở mỗi thanh, không chỉ bằng màu.
- Link sang trang môn dùng id bài (`b1`, `b2-2`, `b3`…) hoặc id mục (`b1-quy-trinh`, `b3-nifi`). Đổi id bên trang môn
  thì sửa `lessons` trong JSON và link trong HTML.
- Viết cho người mới: câu ngắn, mỗi thuật ngữ có chú giải.
- "Chưa ai làm" thì viết "chúng tôi không tìm thấy", không khẳng định là không có.
- Câu hỏi chờ chủ trang hay nhóm nằm ở `#hoi-nhom` và trong `HANDOFF.md`; có câu trả lời thì sửa cả hai.
- Không ghi tên chủ trang, thành viên nhóm hay giảng viên; tên tác giả bài báo thì được.
- Ngày kiểm link ở trường `checked` của JSON.
