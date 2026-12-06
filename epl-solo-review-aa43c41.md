# Chưa đủ — review độc lập đồ án EPL Performance Monitoring

**SHA đã kiểm** `aa43c41c1ef51ae395ed1de93d83f925e7603e5a` · **chưa xác minh là bản mới nhất**. Tôi chạy `git fetch origin main` trong bản sao tạm với remote gốc. SSH lỗi `Could not resolve hostname github.com`, mã 128, nên fetch không tạo `FETCH_HEAD` để xác minh. Thử HTTPS cũng lỗi DNS. Bản sao được checkout sạch tại SHA của `HEAD` local.

**Người học tắc ở đâu?** Về trình tự, ngay **Khởi động → Bronze**, vì đường dẫn chính yêu cầu chạy cả bốn BQ trước khi khoá kế hoạch và kiểm trên fixture. Khi stack đã chạy, **lỗi WAP chưa lên Data Health và dashboard sản phẩm chưa trả lời đủ BQ-2 đến BQ-4**. Bước đóng băng cũng chưa tạo được **một bản Gold để đối chiếu xuyên suốt demo, báo cáo và slide**. BQ bàn thắng phút cuối còn cần một nguồn sự kiện và một điểm nối pipeline mà hai trang chưa chỉ đủ. Phần khó đối với hồ sơ người học này nằm ở thao tác ghép các công cụ và xác minh đầu ra, dù starter đã cung cấp phần lớn mã xử lý.

Trong báo cáo, `build.json` là `masters-degree/data-management-visualization/data/sports-monitoring-build.json`, các neo thuộc `sports-monitoring-build.html`, `templates.json` nằm trong `step-planner/data/`, và đường dẫn bắt đầu bằng `starter/` nằm trong thư mục môn học.

## Chặn hoàn thành

### 1. Khởi động và bước Bronze yêu cầu chạy phần cuối quá sớm

- **Vị trí và tái hiện.** `#khoi-dong`, `build.json:39–47, 525–533, 935–939, 1079–1087`, `templates.json:1283–1286, 1748–1752`, `starter/Makefile:35–47`. Từ bản sao sạch, Khởi động yêu cầu `run_local` và số BQ-4. Bước 4 yêu cầu `make run` xanh. Cả hai lệnh chạy cả lô, và `make run` còn dựng Superset. Đến bước 9–10, hai trang lại yêu cầu khoá kế hoạch và kiểm chứng trước kết quả thật.
- **Người học tắc.** Lỗi ở ANOM, SPRT, audit hay Superset cũng khiến họ chưa đánh dấu được Bronze xong, dù Bronze có thể đã ghi đủ. Thử `make run ZENODO=samples/zenodo_mini.csv` hay `run_local --from-file …` còn vướng SHA thật ngay lần đầu. Tôi đã đưa fixture vào chính hàm tải Zenodo trên thư mục rỗng và nhận lỗi `SHA-256 … != pinned …`. Đây là cơ chế bảo vệ đúng. Fixture 24 trận chỉ có hai mùa sau mốc huấn luyện SPRT và không đạt ngưỡng mặc định của ANOM, nên thay SHA cũng chưa tạo được đường demo bốn BQ.
- **Sửa nhỏ nhất.** Đặt bước đầu là kiểm fixture từ `starter/` bằng `make test` sau khi Compose sẵn sàng, kèm kết quả kỳ vọng. Ở bước 4 và 5, ghi lệnh materialize chọn đúng nhóm asset và các tiền đề của lệnh, cùng truy vấn đếm Bronze/Silver. Đặt `make run` cả lô sau khi khoá kế hoạch và kiểm phương pháp. Nếu giữ lần chạy tham chiếu ở Khởi động, ghi rõ đó là lượt xem hệ mẫu. Gắn nhãn lite/PNG là phương án nộp giảm phạm vi vì thiếu Iceberg/Polaris hoặc Superset theo tiêu chí review này.
- **Nghiệm thu.** Người mới hoàn tất kiểm fixture → Bronze → Silver → EDA → khoá kế hoạch → full run theo cùng một trật tự trên hai trang. Họ xác nhận riêng được Bronze với log và số dòng kể cả khi một BQ ở cuối đang đỏ.

### 2. WAP chặn được tình huống thiếu staging, nhưng Data Health không hiện lỗi lượt đó

- **Vị trí và tái hiện.** `#mo-hinh-du-lieu`, `build.json:816–822, 1218–1234`, `templates.json:1529–1541, 2175–2179`, `starter/orchestration/definitions.py:44–50, 110–117, 157–176, 206–228`, `starter/infra/superset/register.py:75–84`. Sau một lượt xanh, làm theo hướng dẫn để xoá `gold_staging.bq4_oc_asn`, materialize `gold_audit,promote_gold`, đối chiếu snapshot `gold.bq4_home_table`. Tôi chạy thân hai hàm với kho giả lập: audit báo thiếu bảng, Gold cũ giữ nguyên, số bản ghi audit lỗi bằng 0. Phục hồi bảng thì audit và promote qua.
- **Người học tắc.** Data Health đọc `gold.dq_results` của lượt đã publish. `ops.pipeline_runs` có hàng khi asset gọi `record`, thiếu cột trạng thái và lý do lỗi. `ops.dq_results` được ghi trong `dq_gate` nhưng biểu đồ không đọc nó, và lỗi dbt trước cổng hoặc lỗi audit đi theo nhánh khác. Đến demo, refresh dashboard không cho thấy lỗi vừa cài. Thiết kế nhóm có đường log lỗi riêng ở `project/premier-league-tracker/docs/03-architecture/architecture.md:116–134`.
- **Sửa nhỏ nhất.** Ghi `run_id`, asset, mã/trạng thái lỗi, thời điểm và tóm tắt vào một bảng `ops` trước khi ném lỗi audit. Ghi tương tự cho dbt và DQ chặn nếu demo các ca đó. Thêm panel Data Health đọc lượt lỗi gần nhất và giữ DQ theo bản Gold đã publish cho người đọc kết quả.
- **Nghiệm thu.** Chạy full thành công rồi cài lại lỗi thiếu staging. Sau refresh, Data Health hiện đúng `run_id` và tên bảng thiếu. Product vẫn trả số trước đó và snapshot kiểm tra giữ nguyên. Lượt phục hồi có trạng thái riêng và lỗi cũ còn truy được.

### 3. Đóng băng Gold được ghi trước khi có đủ Gold, và chưa có cách lấy cùng bản phục vụ

- **Vị trí và tái hiện.** `#ke-hoach-phan-tich`, `#bao-cao`, `#tai-lap`, `templates.json:1711–1742, 2270–2299`, `starter/orchestration/definitions.py:83–94, 225–241`, `starter/orchestration/lakehouse.py:161–202`, `starter/infra/superset/superset_config.py` hàm `attach_polaris`. Làm đúng bước 9 sẽ gặp yêu cầu ghi snapshot của `gold.*` dùng để nộp trước khi đi qua bốn bước BQ. Ở bước 17, `make run` đường lake không xuất `results/*.csv`, hình hoặc `run_meta.json` như CLI local. Superset mặc định đọc Gold hiện hành. Asset Wikipedia bỏ giá trị trả về của `fetch_pages`, nên đường full không tự ghi `manifest_wiki.csv`.
- **Người học tắc.** Chạy local để lấy CSV rồi quay dashboard lake tạo hai lượt có provenance riêng. Chạy lại `make run` sau khi chụp slide có thể đổi snapshot. `promote` commit từng bảng. Nếu lỗi giữa publish, bộ bảng có thể chứa nhiều phiên bản. Snapshot đơn lẻ chứng minh một bảng, còn demo cần nhận diện bản đang đọc ở mọi panel.
- **Sửa nhỏ nhất.** Bước 9 khoá đầu vào, tham số và revision. Sau lần full xanh, thêm một đoạn lệnh xuất CSV hoặc số bảng từ Gold, ghi manifest một dòng mỗi bảng với `run_id`, snapshot ID, Git SHA, SHA Zenodo và revision Wikipedia. Chốt bản này ở bước 17. Ghi cách giữ Superset trên bộ bảng đó trong buổi demo, ví dụ dùng một stack demo riêng, tạm dừng schedule đã bật và kiểm lại snapshot trước khi quay. Demo lỗi trước publish, rồi kiểm lại manifest.
- **Nghiệm thu.** Người học trích một bảng mỗi BQ cho report/slide, mở Product và đối chiếu bốn kết quả với cùng manifest. Mỗi bảng xác định được version. Khôi phục được đúng thay đổi HLV từ các revision đã chốt. Nếu một lượt publish bị lỗi giữa chừng, quy trình chấp nhận bản demo phải phát hiện bộ snapshot lệch.

### 4. Dashboard có tám panel nhưng còn thiếu phần trực tiếp trả lời ba BQ

- **Vị trí và tái hiện.** `#truc-quan` và `#bq-1`–`#bq-4`, cùng `templates.json:2154–2158`, `starter/infra/superset/register.py:61–84, 147–176, 205–224`, `EPL Part 1 Problem Statement.md:97–129`. Đọc từng cấu hình `CHARTS` hay YAML trong ZIP. BQ-1 liệt kê trận bị cờ và pattern. BQ-2 chỉ lấy thẻ vàng trước VAR. BQ-3 chỉ lấy tỉ lệ trùng tổng hợp, không có đội và ngày điểm gãy. BQ-4 chỉ lấy tỉ lệ theo mùa, không có cửa sổ đóng cửa và quyết định SPRT. Smoke Superset chỉ kiểm panel có dữ liệu, kể cả khi thiếu những câu trả lời này.
- **Người học tắc.** Họ thấy `11 PASS` và đánh dấu bước 15 xong, rồi tới buổi demo không thể bấm để chỉ trọng tài theo thẻ đỏ, ngày gãy của một đội hay điểm dừng SPRT trong cửa sổ đóng cửa. Trang học có các kết quả này, còn dashboard do sổ yêu cầu chưa hiển thị chúng.
- **Sửa nhỏ nhất.** Giữ bảng BQ-1 và ghi hoặc lọc được `multi_axis`. BQ-2 thêm nhóm thời kỳ × loại thẻ và điểm O/E theo trọng tài với mã thay tên nếu public. BQ-3 thêm bảng đội/mùa/ngày đổi và báo động, kèm đối chiếu HLV. BQ-4 thêm bảng `bq4_sprt_runs` lọc mùa 2020/21 và cửa sổ đóng cửa, có số trận, quyết định và điểm dừng. Ghi các phép bấm này làm tiêu chí bước 15.
- **Nghiệm thu.** Mỗi BQ có một câu trả lời trích được trực tiếp từ Product. Ví dụ BQ-3 truy đến một đội-ngày từ `bq3_alarms`. BQ-4 đọc thấy cả mùa và cửa sổ thực tế cùng diễn giải đúng ý nghĩa H0.

### 5. Thêm BQ cần chỉ rõ điểm nối Superset và đường đăng ký nguồn Silver mới

- **Vị trí và tái hiện.** `#them-bq`, `build.json:1870–1957`, `templates.json:2197–2229`, `starter/orchestration/definitions.py:36–41, 121–150, 180–201, 248–252`, `starter/tests/infra/test_registry.py:17–25`, `starter/infra/superset/register.py:59–85, 180–193`. Thêm module và một dòng `BQS` thì Dagster sinh asset và audit nhận các bảng output. Superset chạy danh sách `CHARTS` riêng. Thêm panel qua UI cũng có thể bị bố cục dựng lại khi chạy `make run`. Nếu thêm `fact_goal` vào `BQS.inputs`, test registry hiện chỉ cho phép ba bảng Silver cũ. Danh sách asset và các model Silver được publish cũng khai tường minh. Test dbt trong `silver_matches` chạy trước khi asset BQ tạo bảng kết quả Python, nên test khoá của bảng Python cần đặt ở asset hoặc cổng kiểm output tương ứng.
- **Người học tắc.** Với Silver sẵn có, tới bước Hình không thấy panel mới sau full run. Với nguồn mới, chỉ tạo file Bronze/SQL theo hai trang thì Dagster chưa chạy nguồn, bảng Silver chưa được xuất, hoặc test chặn ở registry.
- **Sửa nhỏ nhất.** Ghi thẳng vị trí thêm cấu hình `CHARTS` (hoặc cơ chế cấu hình chart theo BQ). Cho nguồn mới, chỉ rõ chỗ đăng ký asset trong `Definitions` và nối asset Silver mới vào `dq_gate` hoặc `bq_asset`. Nếu dùng dbt, thêm model vào `DBT_SELECT` và `DBT_SILVER`. Cập nhật test registry để chấp nhận `fact_goal`. Nêu cách kiểm cả đường lake lẫn local/lite nếu demo dùng cả hai. Giữ WAP nhận output qua `BQS`.
- **Nghiệm thu.** Thêm một BQ đọc `fact_match` mà không cần sửa Bronze, Silver hay cổng. BQ cần nguồn mới chạy được từ clone sạch, có asset và bảng Silver đúng, test xanh, Gold được promote, panel mới vẫn hiện sau hai lần `make run`.

#### Đi thử BQ-5 “Đội nào phụ thuộc vào bàn thắng phút cuối?”

| Chặng | Thay đổi cụ thể so với hướng dẫn hai trang |
|---|---|
| Sổ BQ và nguồn | Thêm BQ-5 vào `docs/bq-register.md` ở trạng thái Đề xuất. Zenodo có tỉ số hiệp 1 và cả trận, thiếu phút ghi bàn. Có thể đề xuất thử trên **2017/18**, 380 trận, bằng `events_England.json` và `matches_England.json` của Wyscout trên Figshare. Ghim bản tải, giấy phép, SHA và phạm vi. Giữ câu hỏi toàn giai đoạn ở trạng thái chưa đủ dữ liệu nếu chỉ dùng nguồn một mùa. [Figshare Events, CC BY 4.0](https://figshare.com/articles/dataset/Events/7770599) · [Tài liệu mẫu 2017/18](https://soccermatics.readthedocs.io/en/latest/gallery/plot_UsingWyscout.html) |
| Bronze và khoá ghép | Thêm `pipelines/ingestion/wyscout_events.py` và contract cho trận/sự kiện. _Landing_ giữ file nguyên byte, Bronze giữ `id`, `matchId`, `teamId`, `matchPeriod`, `eventSec`, `tags` và provenance. Nối `events.matchId → matches.wyId`. Chuẩn hoá team ID theo hai vai chủ/khách rồi nối `(season_id, home_team, away_team)` sang `fact_match`. Dùng ngày giờ đã chuẩn hoá và tỉ số để xác nhận. Giữ bảng ánh xạ `source_match_id → match_id`. Tách ca không khớp hoặc khớp nhiều dòng, tránh nối theo tên hiển thị hay vòng đấu riêng lẻ. |
| Silver và DQ | Tạo `silver.fact_goal`, một dòng mỗi bàn, khoá `(source_id, source_event_id)`, có `match_id`, đội được tính bàn, hiệp và giây. Kiểm hợp đồng tag bàn thường, penalty và phản lưới. Chỉ lấy bàn được công nhận. Với từng trận, đếm lại bàn của mỗi đội và so với tỉ số Silver trước khi audit. Đếm cả trận 0–0 khi đo độ phủ. Bàn muộn quy ước `2H` và `eventSec >= 2400`, gồm bù giờ. |
| Gold và kiểm thử | Thêm `pipelines/analytics/late_goals.py`, một dòng `BQS` đọc `fact_goal` và `fact_match`, xuất `bq5_late_goal_dependence` ở grain đội × mùa. Tính điểm thực tế trừ điểm tính lại khi bỏ các bàn muộn đội đó ghi, giữ nguyên bàn đối thủ. Cộng theo đội rồi chia cho điểm thực trên số trận có độ phủ. Mẫu số 0 để NULL. Đây là phép tính trên tỉ số đã quan sát. Kiểm tay với bàn muộn đưa 1–1 thành 2–1 (+2 điểm), 0–1 thành 1–1 (+1), 3–0 thành 4–0 (+0), cùng biên 84:59, 85:00 và bù giờ. Tôi chạy được các ca số học này trên dữ liệu tự tạo. |
| Superset và bàn giao | Thêm cấu hình panel xếp hạng theo tỉ trọng điểm, kèm tổng điểm, số trận được phủ, mùa và nguồn. Nghiệm thu 380/380 trận ghép một-một trong mùa thử, tổng bàn khớp tỉ số, WAP chặn fixture lệch khoá hoặc lệch bàn, panel đọc Gold sau publish. Nếu nguồn mới chưa được chấp nhận, dừng ở quyết định đã ghi hoặc dùng proxy điểm tăng/giảm sau hiệp 1 khi người đặt đồng ý, theo nhánh sẵn có của hai trang. |

## Sai kiến thức

### 6. BQ-1 nêu mức FDR 5% ở phần hiện, trong khi p-value đang dùng chỉ phù hợp để xếp ứng viên

- **Vị trí và tái hiện.** `#bq-1`, `build.json:1530–1537, 2038–2044`, `starter/pipelines/analytics/outliers.py:75–115, 118–163`. Từ khoảng cách Mahalanobis dùng tâm và hiệp phương sai MCD, code lấy đuôi χ² rồi áp dụng BH. Phần giới hạn đã ghi 2,2% vượt phân vị 99%, còn ô kiến thức nêu bảo đảm FDR ≤ 5% và ví dụ 494 dưới giả định toàn bộ trận là null có p-value hiệu chuẩn.
- **Người học tắc.** Khi điền kết luận BQ-1 trong sổ hay slide, họ có thể diễn giải bảy cờ là bảy phát hiện với mức FDR được kiểm soát. Cách tính khoảng cách, ví dụ tương quan và thuật toán BH giúp phát hiện ứng viên. Bước nhảy sang mức sai số là phần cần sửa.
- **Sửa nhỏ nhất và nghiệm thu.** Nêu giả định của ví dụ 494 ngay trong ô kiến thức. Gọi p-value và cờ là xấp xỉ trên dữ liệu đếm ở cả trang, caption và bước BQ-1. Nếu muốn công bố FDR 5%, phải có kiểm hiệu chuẩn null phù hợp, gồm cả việc fit MCD và phụ thuộc giữa các phép thử. Bài nộp phân biệt rõ hai tuyên bố. [Tài liệu về ngưỡng hiệu chỉnh cho khoảng cách MCD](https://search.r-project.org/CRAN/refmans/CerioliOutlierDetection/html/hr05CutoffMvnormal.html)

### 7. BQ-4 hiệu chuẩn OC/ASN theo từng trận, nhưng chạy thực kiểm theo cụm giờ

- **Vị trí và tái hiện.** `#bq-4`, `build.json:1794–1832`, `templates.json:2064–2092`, `starter/pipelines/analytics/sprt.py:82–113, 116–182`. `block_path` kiểm biên sau cả cụm giờ, trong khi mô phỏng kiểm sau từng trận quyết định và dùng một trần chung. Một chuỗi có thể chạm biên ở giữa một cụm rồi quay lại trước lúc cụm kết thúc. Hai bộ quy tắc có thể ra điểm dừng khác nhau. Các mùa trước VAR cũng góp dữ liệu để ước lượng `p1` rồi được kiểm lại, nên phần đó là đối chiếu hồi cứu.
- **Người học tắc.** Đến bảng kết quả bước 14, con số α/β và OC/ASN có thể bị gắn cho quy tắc dừng thực hay diễn giải H0 là xác nhận 50–50. Trang đã có cảnh báo đúng về H0 trong phần diễn giải. Cần đưa nó tới panel và tiêu chí của sổ.
- **Sửa nhỏ nhất và nghiệm thu.** Gắn nhãn Wald và mô phỏng từng trận là tham chiếu. Nếu cần hiệu chuẩn quy tắc thực, chạy mô phỏng với kích thước cụm giờ và độ dài đúng cửa sổ. Thêm một test thấy khác biệt giữa dừng từng trận và dừng cuối cụm. Trên dashboard dùng câu “dữ liệu tới điểm dừng hợp với 0,5 hơn mức lịch sử”, kèm tỉ lệ toàn cửa sổ và bất định.

### 8. Nguyên nhân xG lệch trận đang được trình bày với hai mức chắc chắn

- **Vị trí và tái hiện.** `sports-monitoring-build.html:470–472` và `build.json:660–662, 704–714`. Mở Hỏi nhóm rồi so với sổ lỗi mà bước Silver yêu cầu. Cổng dùng tương quan, độ phủ và dấu hiệu lặp/đảo để đánh dấu xG không đáng tin. Nhận định “gắn vào trận khác” được gọi là giả thuyết ở bước Silver, trong khi Hỏi nhóm nói như đã định danh được lỗi.
- **Người học tắc.** Bước 5 và 11/13 điền sổ DQ và báo cáo với hai chuẩn bằng chứng khác nhau. Mất xG ảnh hưởng BQ-1 bộ B và BQ-3 tín hiệu xG. Quyết định cách ly đã có căn cứ từ rule.
- **Sửa nhỏ nhất và nghiệm thu.** Ghi kết quả quan sát và mức chắc chắn giống nhau ở cả hai trang. Dữ liệu không qua DQ-301 và có dấu hiệu lệch bản ghi. Chỉ kết luận nguyên nhân khi có đối chiếu từng trận với nguồn độc lập. Bài nộp giữ xG NULL hoặc loại khỏi các BQ ở mùa trượt, và ghi 2018/19 trượt vì độ phủ thấp.

## Thiếu

### 9. Nguồn Wikipedia chưa được ghim để người khác tái lập BQ-3

- **Vị trí và tái hiện.** `#nguon-du-lieu`, `#tai-lap`, `build.json:188–194, 1435–1456`, `templates.json:1109–1123, 1711–1724`, `starter/pipelines/ingestion/wiki_managers.py:43–65, 144–161, 173–184`, `starter/pipelines/run_local.py:35–55`. Clone sạch tải URL bài hiện hành và có thể nhận revision khác. Tên file cache được quy định, nhưng thiếu manifest 26 revision chuẩn và cách dựng cache từ chúng. Với clone sạch, `run_local --offline` vẫn đi vào Zenodo download nếu raw CSV chưa có. Cờ chỉ được chuyển cho Wikipedia.
- **Người học tắc.** Có thể nhận đủ 26 trang nhưng thiếu bảng hoặc trường ngay một mùa và chỉ thấy BQ-3 lệch 278 dòng, 195 mốc hoặc 11/150 ở cuối. Nhánh lùi có CSV Zenodo tải tay và cách xử lý CA, nhưng chưa tái lập được dữ liệu Wikipedia đúng bản trên máy sạch.
- **Sửa nhỏ nhất và nghiệm thu.** Ghi 26 `season_id → revision_id` và cách nạp `oldid` vào `data/cache/wikipedia/<season>.html`. Ghi revision vào manifest khi chạy Dagster. Đưa bảng độ phủ và dòng không phân tích được ra chỗ dễ kiểm. Kiểm rằng offline thiếu input báo thiếu file ngay, và chạy được khi đã dựng đủ cache + CSV, không thực hiện request.

### 10. Điểm vào EDA, tài liệu tự tạo và số test cần rõ hơn

- **Vị trí và tái hiện.** `#so-bq`, `#eda`, `build.json:39–47, 912–939, 1079–1087`, `templates.json:1622–1636, 1673–1707`, `starter/tests/test_real_data.py:14–16`, `starter/tests/infra/test_dbt_parity.py:29–40`. Các file `docs/bq-register.md`, `docs/eda-findings.md`, notebook/truy vấn EDA và hồ sơ nộp là việc người học tự tạo. HTML sổ BQ là bản tham chiếu. Hình EDA lấy từ output thu cùng BQ-4, dù bước này yêu cầu chưa chạy phương pháp trên dữ liệu thật. Câu `84 passed, 6 skipped` đang được dùng cho ba trạng thái. Full Iceberg không có Parquet thật. Local có Parquet nhưng có thể thiếu dbt/Dagster. Clone trống có thể bỏ cả hai nhóm.
- **Người học tắc.** Họ dễ tìm notebook hoặc bấm thêm dòng trên trang tĩnh, chạy BQ-4 chỉ để lấy biểu đồ mô tả, hoặc xem số skipped là lỗi. Tiêu chí bước 1 còn đợi giảng viên/nhóm, dù mẫu cho tiếp bước 2–3 trong lúc chờ.
- **Sửa nhỏ nhất và nghiệm thu.** Ghi cây “Có sẵn / Tự tạo”, chỗ đặt repo riêng và lệnh `cd` trước mỗi nhóm lệnh. Cho một truy vấn EDA từ Silver, tính H/D/A và phương sai/trung bình theo mùa để khoá kế hoạch độc lập với SPRT. Ghi bảng test theo đường chạy, đầu vào và lý do skip. Cho phép đánh dấu hai câu hỏi hành chính Pending trong khi Phase 1 theo phạm vi đã định. Người học đi được từ Silver đến sổ BQ, EDA và tag bằng những file tự tạo định danh rõ.

## Nên có

### 11. Link Step Planner nên ưu tiên bản trang học được serve cùng checkout

- **Vị trí và tái hiện.** `templates.json:1025, 1625, 2205–2210`, `step-planner/js/ui/dom.js:26–30`. Chạy bộ tách link thực của Step Planner cho mẫu thu được 72 link có neo và tất cả neo tồn tại trong HTML kiểm. Tất cả URL sang trang học dùng host `https://vudat081299.github.io`, kể cả khi Step Planner mở từ localhost.
- **Người học tắc.** Một lần bấm rời bản clone đang làm và có thể mở nội dung khác SHA, hoặc lỗi khi offline. Số bước và neo khớp tĩnh ở SHA này.
- **Sửa nhỏ nhất và nghiệm thu.** Dùng đường dẫn tương đối cho đích cùng repo, giữ link ngoài theo định dạng hiện tại. Smoke bấm lần lượt `#so-bq`, `#them-bq`, `#bq-1` đến `#bq-4` từ mẫu local và xác nhận URL vẫn ở cùng origin, nội dung BQ đã nạp.

## Đã kiểm

### Đường đi của người học

| Bước trên mẫu | Đầu vào → thao tác → dấu hiệu hoàn thành |
|---|---|
| Khởi động, 1–2 | Gốc clone → serve hai trang, chọn mẫu → ghi phạm vi bốn BQ, ghi các câu hỏi chờ, ghim Zenodo và Wikipedia. Part 1 dùng bốn BQ cấp trận. Tài liệu nhóm về cầu thủ FPL là mở rộng có điều kiện. |
| 3, hạ tầng | Trong `starter/`, Docker/Compose đã sẵn sàng → `make up`, `make smoke` → 5 dịch vụ healthy, `16/16 PASS`. Compose config qua nhưng engine không sẵn sàng trong môi trường review. Iceberg là định dạng bảng và snapshot, MinIO lưu đối tượng, Polaris quản catalog và quyền, DuckDB truy vấn, Dagster điều phối. |
| 4–7, dữ liệu và WAP | CSV đúng SHA, HTML theo mùa và stack → Bronze, dbt và model Python, DQ, audit, promote → có lineage, bảng Gold, thử giữ snapshot cũ. Bước 7 streaming là tuỳ chọn. Đã kiểm riêng hợp đồng dòng 24/0 rồi 23/1 khi sửa `Result=X`. |
| 8–10, sổ và kế hoạch | Silver và sổ BQ → EDA, `docs/analysis-plan.md`, tag `plan-locked`, `make test` → có giả thuyết, seed, ngưỡng và kiểm fixture trước BQ. Các điểm đảo thứ tự ở mục 1 và 3. |
| 11–14, bốn BQ | Gold theo từng phương pháp → đối chiếu bảng, kiểm chứng và kết luận. BQ-2 dùng O/E chuẩn hoá theo mùa, giới hạn bất đối xứng hiệu chuẩn dưới mô hình mô phỏng cho từng biểu đồ, nên còn phụ thuộc việc phân công trọng tài. BQ-3 dùng GD, nền mùa trước hoặc 10 trận đầu, ARL₀ xấp xỉ trong mô phỏng chuỗi chuẩn độc lập. Hoán vị vị trí thay HLV kiểm so với nền giả định trong đội–mùa. `11/150`, `p=0,115` là số trang đã ghi, cho thấy chưa đủ bằng chứng vượt nền hoán vị. |
| 15–17, phục vụ và nộp | Full Gold → hai dashboard, thêm BQ, chốt manifest và làm report/slide/demo → đối chiếu panel và kết quả phiên bản nộp. ZIP có cấu hình 2 dashboard, 8 chart và dataset tương ứng. Các bước còn thiếu nằm ở mục 2–5. |

### Kết quả đã chạy

| Lệnh hoặc phép kiểm | Kết quả |
|---|---|
| `git fetch origin main` trong bản sao tạm | Exit 128 do DNS GitHub. Thử HTTPS cùng lỗi. |
| `python3 step-planner/tools/lint.py`, `--self-test` và Node `step-planner/tools/test-core.mjs` | Lint qua, 95 ca tự kiểm qua, `test-core: OK`. Ca `it5425-sports` qua với workspace cũ, nhập JSON và Markdown. Alias ở `step-planner/js/core/model.js:205–207`, test ở `step-planner/tools/test-core.mjs:1927–1934`. |
| Đọc HTML/JSON, chạy `linkParts` thật của Step Planner trên mẫu | 17 bước khớp ánh xạ. 72 link đích có neo tồn tại. Có 9 link `#so-bq`, 5 link `#them-bq`, và lần lượt 2, 2, 1, 2 link cho `#bq-1` đến `#bq-4`. Đây là kiểm code tách URL và đích trong HTML. |
| Chạy riêng hàm starter qua harness ngoài checkout | Contract Zenodo với fixture, SHA reject, audit thành công và audit chặn với kho giả lập như trên. Kiểm thêm công thức điểm BQ-5 với ba ca số học. Harness gọi thân hàm WAP và giả lập kho, không có Dagster, Polaris hay Superset. |
| Tính lại BQ-4 bằng code starter và tổng H/D/A lưu sẵn trong JSON | 26 mùa, 9.880 trận. `p1=3357/5398=0,621897`. Mùa 2020/21 là đáy với 144 chủ thắng, 83 hoà và 153 khách thắng, tương đương `144/297=48,4848%` trong trận phân thắng bại. Ngưỡng Wald −2,2513 và 2,8904 khớp trang. Đây là kiểm nhất quán trên số tổng hợp. Dữ liệu nguồn v1.1.0 có 9.880 trận và 85 cột theo hồ sơ công bố. [Zenodo 22055597](https://zenodo.org/records/22055597) |

**Rà công khai bằng kiểm tĩnh.** Đã rà trang học, mẫu, starter, tài liệu đề bài/kiến trúc, fixture và YAML trong ZIP. Không thấy tên chủ trang/thành viên nhóm/giảng viên hoặc tên thật trọng tài/HLV trong các hình và ví dụ đã rà. Hai fixture khai rõ dữ liệu tự tạo, ZIP gồm cấu hình, và SHA không track `starter/data/` hay `starter/results/`. Link GitHub của trang học dẫn tới bản tài liệu trong repo đang review. Tên tác giả Zenodo là ghi nguồn. File kết quả BQ-2 do người học tự chạy có tên trọng tài theo `build.json:1642`, cần giữ ngoài gói công khai theo tiêu chí đã nêu.

## Chưa kiểm được

- **Browser.** `python3 -m http.server 8765 --bind 127.0.0.1` từ gốc bản sao dừng ở `PermissionError: [Errno 1] Operation not permitted`. Lệnh `check.sh` cũng dừng khi bind cổng, sau khi các kiểm logic đã qua. Chrome headless không khởi động được trong môi trường. Vì vậy chưa chọn mẫu và bấm neo bằng trình duyệt thật.
- **Stack và bộ test starter.** Từ `starter/`, `make up` và `make test` ban đầu vướng plugin Compose. Khi gọi binary Compose trực tiếp, `config` qua nhưng `make up`, `make smoke`, `make run` và `make test` dừng vì không có Docker daemon tại `/var/run/docker.sock`. Full `make run` chưa tới bước chạy asset. Đường venv thử trên Python runtime 3.12 dừng với lỗi pip `No matching distribution found for beautifulsoup4==4.15.0`. Sau đó `python -m pytest` báo `No module named pytest`. Chưa có kết quả pytest/dbt trên bộ starter từ lần review này.
- **Dữ liệu thật và demo.** Chưa tính lại các kết quả từ CSV Zenodo và 26 HTML Wikipedia, chưa xác thực snapshot Iceberg hay refresh hai dashboard sau lỗi WAP, chưa tải/ghép trọn mùa sự kiện Figshare. Số từ trang, tài liệu và kiểm trên fixture được ghi theo đúng nguồn của chúng. Source trong checkout ban đầu giữ nguyên. Các thao tác và đầu ra review nằm trong thư mục tạm.

