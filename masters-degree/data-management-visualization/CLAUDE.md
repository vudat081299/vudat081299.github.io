# `masters-degree/data-management-visualization/` — môn IT5425

- `data-management-visualization.html` (trang môn): tự chứa, dạy lại môn Data Management and Visualization theo
  đúng thứ tự mười bảy file slide (1, 2.1, 2.2, 3.2, 3.3, 4, 5.1, 5.2, 6, 7, 8, 10, 11, 14, 15, 16, 17). Mở thẳng là chạy.
  Số bài là số file slide (DMV-008); file 9 không có trong bộ đã đọc, bài 9 gồm cả phần của file 10.
- `mock-exam.html` (trang thi thử): tự chứa, đọc `data/exam/*.json`; trang môn dẫn sang. Luật ở mục "Trang thi thử".
- Đồ án có một trang, `sports-monitoring-build.html` (DMV-006, DMV-007): trang học, bốn câu hỏi trên 26 mùa
  Premier League. Chữ lặp ở `data/sports-monitoring-build.json`. Tài liệu nhóm chép ở `project/premier-league-tracker/`.
- `project/data-handoff/`: phần data giao cho BE ở môn làm theo nhóm, theo khuôn `02-data-layer` của tài liệu nhóm;
  số và luật lấy từ `starter/`. Trang đồ án không nhắc tới nó.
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
  `#vao-thi` (thẻ dẫn sang trang thi thử, chỉ ở chế độ Ôn thi) → Phần A (bài 1–5.2) → Phần B (bài 6–17) → `#nguon`.
- Một bài là `<section class="chap part-a|part-b" data-no data-short data-map>`. Mục lục, thẻ câu hỏi, số phút,
  ga trên bản đồ, dòng tiến độ, link bài trước/sau, số hình và số liệu hero đều do JS dựng; đừng viết tay.
- Toạ độ ga trên bản đồ khai trong JS theo id bài (`POS`); thêm bài thì thêm toạ độ.
- Thứ tự trong bài: `.chap-head` (`h2`, `p.chap-q`, `p.chap-links`) → `.skel` (bản đồ bài) → `.chap-tools` (JS điền)
  → `.nodes` (mỗi khái niệm một `article.node`, luôn mở) → `.recap` → `details.quiz`.
- `p.chap-links`: "Dựa vào: … · Dùng lại ở: …", link tới bài hoặc mục khác.
- Chữ hiện của điều hướng bằng tiếng Anh: thanh trên, mục lục, link bài trước/sau, trang thi thử; `data-short` là tên bài tiếng
  Anh theo tiêu đề file slide. `data-map` là nhãn ga trên bản đồ môn, ngắn, tiếng Anh. aria-label vẫn tiếng Việt (lint-pages). Thân bài và hero giữ tiếng Việt.
- Hộp trong `.skel` ứng với một mục thì bọc bằng `<a href="#<id mục>" class="sk">` (cả rect lẫn chữ).
- Dòng đầu mỗi `.demo`: `<p class="try"><b>Thử:</b> …</p>`.
- `figcaption` không tự ghi số; JS thêm "Hình <bài>.<k>" và id `hinh-<bài>-<k>` cho figure chưa có id.
- `id` trong bài bắt đầu bằng id của bài: `b1-…`, `b2-1-…`, `b12-…`. Không đổi id đã có: nơi khác link vào.
- Id bài và số bài khác nhau: id giữ từ bản đầu, số (`data-no`) theo số file slide. Bảng id → số:
  b1=1, b2-1=2.1, b2-2=2.2, b3-2=3.2, b3-3=3.3, b3=4, b4=5.1, b5=5.2, b6=6, b7=7, b13=8, b8=9, b9=11, b10=14,
  b14=15, b11=16, b12=17. Thứ tự trên trang là thứ tự số.
- Ngoại lệ tiền tố: `b3-kho` và `b3-mo-hinh` nằm trong bài 3.2 (id cũ, có trang khác link vào).
- Số mục (`node-k`), số trong bản đồ bài và chữ link "Bài N" / "N.k" theo số bài; đổi số thì đánh lại cả ba.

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
- localStorage: `hub-theme` (theme, chỉ ghi khi bấm nút), `dmv-opened` (mục đã xem), `dmv-read-all` (công tắc Đọc liền),
  `dmv-mode` (`study` | `exam`); trang thi thử ghi `dmv-exam-draft` (bài đang làm hoặc vừa nộp) và `dmv-exam-history`
  (điểm các lần làm), trang môn chỉ đọc. Không đổi tên các khoá: mất lịch sử của người dùng.
- Mục tính "đã xem" khi nằm trên màn hình ít nhất 1,5 giây; khi in thì không tính.
- Đọc liền mở mọi `details` trừ `details.quiz` và giữ chỗ đang đọc; đáp án quiz chỉ mở khi in.
- Link, hash, `#hinh-…` tới id nằm trong khối gập: JS mở mọi khối tổ tiên rồi cuộn tới.
- In: `beforeprint` mở mọi `details`, `afterprint` trả lại.
- Viền một hoặc hai cạnh thì không bo góc (REPO-025).

## Chế độ ôn thi

- Công tắc "Course | Exam prep" (Giáo trình | Ôn thi) ở thanh trên; `html[data-mode]` đặt trước lần vẽ đầu. `#on-thi` mở thẳng chế độ ôn thi.
- Ôn thi chỉ hiện chín bài thi (`EXAM_LESSONS` trong khối JS "Chế độ ôn thi"): b1, b2-1, b2-2, b3-2, b3, b4, b6, b7, b13;
  JS gắn `.nx` cho phần còn lại. Bài chưa có trong DOM thì bỏ qua. Quyết định ở DMV-009.
- Link tới bài bị ẩn chuyển về Giáo trình rồi cuộn tới. Mục lục, thẻ câu hỏi, bản đồ môn, link bài trước/sau theo chế độ.
- Thẻ `#vao-thi` dẫn sang `mock-exam.html`, hiện bài làm dở hoặc lần nộp gần nhất; hero (chỉ Ôn thi) và mục lục có link
  sang trang thi. Hash cũ `#thi-thu` chuyển sang `mock-exam.html` (script đầu trang và `onHash`).

## Trang thi thử `mock-exam.html` (DMV-010)

- Đọc `data/exam/<khoá chương>.json` (mỗi câu có `explain_vi`, `src`); mở bằng `file://` thì báo chạy `http.server`.
  Chữ câu hỏi, giải thích vào DOM bằng `textContent`.
- Chín chương ở `CH` trong JS (khoá, tỉ trọng `w`, id bài `lesson`, số bài `les`); đổi bài thi thì sửa cả `EXAM_LESSONS` ở trang môn.
- Bốn màn: chọn đề → làm bài → kết quả → xem lại; làm bài và xem lại mỗi lần một câu, lưới số câu ở cột phải (≥ 1100px) hoặc mở bằng nút.
- "Check answer" chỉ ở luyện theo chương và làm lại câu sai (`PRACTICE`); đề cố định, đề ngẫu nhiên chấm khi nộp, mới có đếm ngược.
- Giải thích mỗi câu: đúng sai, `explain_vi` ngay dưới đáp án, `explain` gập, `src`, link `data-management-visualization.html#<lesson>`.

## Nội dung

- Văn ngắn, ý lõi trước. Khái niệm tiếng Anh ghi tiếng Anh; không ghi song song "Việt (English)" hay "English (Việt)".
- Giải thích tiếng Việt của thuật ngữ: `<span class="term" data-vi="…">English</span>`, lần đầu trong mỗi `article.node`; lần sau
  ghi trơn. Không bọc trong `h2`, `h3`, `summary`, link, SVG. JS (khối "Thuật ngữ") hiện chú giải khi rê chuột, focus, chạm.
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
- Thứ tự theo các bước của mẫu, số bước tăng dần: `#khoi-dong` (có `#so-phai-ra`) → `#bai-toan` (có `#hoi-nhom`) →
  `#tang-nen` → `#nguon-du-lieu`, `#kien-truc`, `#thu-nap`, `#lam-sach`, `#mo-hinh-du-lieu`, `#luong` → `#tang-cau-hoi`
  → `#so-bq`, `#eda`, `#ke-hoach-phan-tich`, `#kiem-chung`, `#phuong-phap` (`#bq-1`…`#bq-4`), `#truc-quan`, `#them-bq`
  → `#tang-ra` → `#gioi-han`, `#demo`, `#bao-cao`, `#tai-lap` (`#xong`) → tham chiếu, đều gập: `#repo`, `#quyet-dinh`,
  `#kiem-so`, `#phu-luc`.
- Mẫu ở `step-planner/` link vào các id trên; id phải nằm tĩnh trong HTML (lint của step-planner tìm `id="…"`).
  Không đổi, không bỏ id; còn giữ `#lich`, `#vai` cho link cũ. Hash cũ chuyển qua `MOVED` trong JS.
- Mỗi mục (`steps[]`): phần hiện (câu hỏi, vào → ra, ý lõi của khái niệm, “Làm gì”, “Xong khi”, link “Tiếp”); phần gập
  (ví dụ số của khái niệm, các chốt kèm phương án khác và công sức, bẫy, code). `fold: true` (mục Luồng, tuỳ chọn) gập
  mọi thứ sau vào → ra.
- Phương án khác chỉ ghi khi có lúc nên chọn nó; “Khi nào nên chọn: Không” thì bỏ, đừng lặp bẫy. `h2` trùng `steps[].title`.
- “Làm gì” ghi lệnh thật của starter (`make …`, `dbt …`, `dagster …`) và điều phải thấy khi xanh, theo `starter/infra/README.md`.
- `#khoi-dong` có `#cong-suc` (bảng dựng từ `effort_html`), `#duong-toi-thieu` (`min_path_html`), `#khi-nao-lui` (`fallback`),
  ba khối gập theo các mục cùng tên của `starter/infra/README.md`; README đổi thì sửa theo.
- `#so-phai-ra` (bảng `targets`, luôn mở) là chỗ duy nhất ghi số test, số dòng `PASS` và số dbt phải in; chỗ khác trỏ tới.
- Mỗi dữ kiện có một chỗ chính, chỗ khác một mệnh đề và link. Chuyện xG không khớp trận: `#lam-sach` (DQ-301).
- Hạ tầng trên trang dạy đúng quyết định của `starter/infra/`: dbt build vào file DuckDB tạm rồi asset Python chép sang
  Iceberg; thay bảng bằng `BEGIN; DELETE; INSERT; COMMIT`; cột `_row_order`; WAP `gold_staging` → `gold_audit` →
  `promote_gold`; asset `iceberg_maintenance` sau cùng; RBAC ba principal và credential vending; metadata Dagster, Superset
  trong Postgres; luồng dưới profile `streaming` với principal `svc_stream`. Đổi thì đổi ở starter trước, rồi trang và mẫu.
- Bảng panel ở `#truc-quan` (`panels`) theo `CHARTS` của `starter/infra/superset/register.py`; thêm BQ thì theo luật
  "một module + một dòng `BQ(...)` (+ model dbt `gold_staging/<id>_*.sql`)", `tests/infra/test_registry.py` giữ luật ấy.
- Khái niệm (`learn[]`): `core_html` 1–3 câu luôn hiện; `more_html` là ví dụ số nhỏ trong khối gập.
- Mỗi BQ (`bqs[]`): câu hỏi nghiệp vụ do thành viên product của nhóm đặt (Part 1), nguyên văn (`q`, `q_detail`,
  không sửa chữ), khái niệm, cách làm, kết quả (câu kết luận, hình; bảng số gập), “Xong khi”; gập: sửa so với tài liệu
  nhóm, bẫy, code (gồm test riêng của phương pháp). Sổ BQ dựng từ `bqs[]`.
- Ký hiệu: `h`, `k` chỉ cho CUSUM; số chiều BQ-1 là `D`; giá trị tới hạn ANOM là `c`, số trọng tài `K`.
- Trang không đánh số mục; mỗi mục ghi bước mẫu của nó (`tplNote`). Công thức thêm BQ (`add_bq.steps`) chi tiết hơn
  các thẻ của bước “Thêm một BQ” trong mẫu: mỗi thẻ gom vài bước liền nhau, cùng thứ tự; trường `card` ghi tên thẻ,
  tool kiểm khớp mẫu.
- Mỗi chỗ phải chốt thì chốt một phương án và liệt kê phương án khác; không để “tuỳ”.
- Số kết quả, code trích và số bước mẫu sinh bằng `tools/sync-build-data.py <results/>` từ một lần chạy `starter/`,
  từ `starter/` và từ mẫu trong `step-planner/data/templates.json`; `--keep-res` thay `<results/>` khi chỉ đổi code hay mẫu.
  Đừng sửa tay `res`, `src`, `template`, `tpl`, `tpl_titles`. Code trên trang chỉ qua `file` + `fn` (Python, YAML, Makefile,
  SQL; cú pháp `fn` ở đầu tool), không chép tay vào `_html`. Chỉ trích code mà chữ trang giải thích; còn lại ghi `file`
  (và `at`, tên hàm để tìm), không `fn`: trang vẽ link GitHub. Mục khai bước mẫu bằng tên tiếng Anh trong ngoặc của tiêu đề bước (`tpl_en`). Sửa `starter/` hay
  mẫu đổi bước thì chạy lại tool. Không ghi tay số bước hay khoảng bước của mẫu vào HTML, JSON.
- Hình kết quả ghi “Số thật”; hình giả lập ghi “minh hoạ, số giả lập”.
- Không tên trọng tài, HLV: biểu đồ ANOM chỉ giữ số trận, E, O/E, giới hạn; trọng tài gọi bằng chữ cái.
- Hình vẽ bằng SVG từ số tổng hợp trong JSON, không nhúng PNG. Sơ đồ mô tả bằng toạ độ trong `DG` của JS
  (`b` là nền vẽ trước nét); chữ tràn hộp thì console báo “Chữ tràn hộp”.
- Phần cầu thủ FPL trong tài liệu nhóm là mở rộng tuỳ chọn, chỉ làm khi nhóm xác nhận (`#hoi-nhom`).
- `starter/`: README (ánh xạ module → asset Dagster / model dbt, kế hoạch đã khoá), `pipelines/`, `tests/`,
  `samples/` (chỉ dữ liệu tự bịa), `docs/`, `Makefile`, `infra/` (compose, Polaris, smoke, Superset; README tiếng Việt),
  `orchestration/` (asset Dagster, đọc ghi Iceberg), `dbt/`, `report/`, `slides/` (báo cáo, slide mẫu). Không kèm `data/`, `results/`, `.venv`, `infra/.env`. Luật DQ: DQ-001…010 chặn,
  DQ-101…108 và DQ-201, DQ-202 gắn cờ, DQ-301 cách ly cột (chạy tiếp, phân tích bỏ cột ở mùa trượt).

## Khung bước của trang đồ án

- Khung các bước luôn thấy khi cuộn: ≥ 1200px là cột dính `#rail` cạnh nội dung; hẹp hơn là thanh `#frameBar` dính dưới
  thanh trên (“Bước N/tổng · tên mục”, bấm mở danh sách).
- JS (`navModel`) dựng danh sách từ DOM: mỗi `main > section.block` là một mục theo thứ tự trang, `.method[id]` là mục
  con, `main > details[id]` gom thành một dòng tham chiếu; số bước từ JSON. Cùng mô hình dựng danh sách ở hero và link
  “Tiếp: …” cuối mỗi mục. Thêm, bớt mục thì chỉ sửa HTML và JSON.
- Mục đang đọc: mục cắt vạch 35% chiều cao khung nhìn (IntersectionObserver). Neo nhảy không bị che: `scroll-margin-top`
  theo `--stick`.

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
