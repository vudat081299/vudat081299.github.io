# `translation-drill/` — Translation Drill

- Một trang: đọc câu tiếng Việt, gõ câu tiếng Anh, chấm % độ sát với câu mẫu. Quyết định: [DECISIONS.md](DECISIONS.md).
- Tên trang, tiêu đề tab tiếng Anh; chữ giao diện và lời giải thích tiếng Việt (REPO-016).
- Không build. Mở qua HTTP: `python3 -m http.server` ở gốc repo, `http://localhost:8000/translation-drill/`.
  Mở bằng `file://` thì bộ mặc định không nạp được, trang báo; file người dùng nạp vẫn chạy.

## File

| File | Việc |
|---|---|
| `index.html` | markup, toàn bộ CSS (token ở `:root` / `html.dark`, cùng giá trị với trang chủ), script theme trước lần vẽ đầu |
| `js/score.js` | thuật toán chấm; chạy cả trình duyệt (`window.TDScore`) lẫn Node (`module.exports`) |
| `js/app.js` | trạng thái, đọc file (Markdown, CSV, TSV, chữ dán, Excel qua SheetJS tải lúc cần), vẽ chủ đề, phím, lưu tiến độ |
| `data/vi-en.md` | bộ câu mặc định: `##` là chủ đề, bảng `\| Tiếng Việt \| English \|` là câu |

## Dữ liệu

- Khuôn bộ câu: cột trái tiếng Việt, cột phải tiếng Anh. Nhiều cách nói tiếng Anh trong một ô: ngăn bằng `|`
  (trong bảng Markdown viết `\|`).
- Tiêu đề chủ đề dạng `NN. <cấp> – <tên> (câu XXXX–YYYY)`; trang tách số, cấp, tên. Cột chủ đề nhóm theo cấp đầu.
- Thêm, bớt câu trong `data/vi-en.md`: chạy `python3 translation-drill/tools/renumber-deck.py` để đánh lại số chủ đề,
  khoảng `(câu XXXX–YYYY)`, mục lục và dòng tóm tắt đầu file.
- Tiến độ lưu theo khoá nội dung câu (băm câu Việt + câu Anh), không theo số thứ tự: thêm, bớt, đổi chỗ câu không
  làm lệch; sửa chữ một câu thì câu ấy về chưa làm.
- Câu đang gõ chưa chấm lưu thành nháp ngay khi gõ; tải lại trang không chấm nháp.
- Khoá `localStorage`: `translation-drill` (chủ đề đang mở, câu đã chấm, nháp, thứ tự xáo trộn — theo bộ),
  `translation-drill:deck` (bộ tự nạp), `hub-theme` (theme chung cả site).

## Chấm điểm

- Thuật toán và lời hứa của nó ở chú thích đầu `js/score.js`; mục "Cách chấm điểm" trong `index.html` nói lại cho
  người học. Đổi thuật toán thì sửa cả hai, và `tools/test-score.cjs`.
- Ngưỡng tô điểm (`HI`, `MID`) ở đầu `js/app.js`.
- "Xuất câu sai" lấy câu đã chấm dưới `HI`, cùng ngưỡng với nút làm lại. Lời nhờ AI ở hằng `PROMPT` trong `js/app.js`.

## Cổng: `sh translation-drill/tools/check.sh`

- `tools/test-score.cjs`: mỗi lời hứa của thuật toán chấm là một phép thử.
- `tools/lint-deck.py`: bộ mặc định đủ cột, đếm câu khớp tiêu đề và mục lục, không trùng cặp câu.
- Cú pháp `js/*.js`.
- Không có smoke trình duyệt trong CI. Sửa giao diện thì đo tay: tràn ngang ở 320 / 390 / 1280, sáng và tối;
  luồng Enter → chấm → xuống hàng; ngăn kéo chủ đề ở màn hẹp.
