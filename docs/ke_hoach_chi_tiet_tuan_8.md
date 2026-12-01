# Kế hoạch chi tiết tuần 8 — ổn định và chốt tính năng

Ngày lập: 01/12/2026. Người thực hiện: **Toản và Quỳnh**. Trạng thái: **kế hoạch chờ duyệt; chưa triển khai công việc tuần 8**.

**Mục tiêu:** Người thử dùng thiết bị thứ hai trong LAN gửi bình luận mô phỏng; máy Toản tự tiếp nhận, xếp hàng, tra cứu dữ liệu và phát lời qua avatar. Người vận hành theo dõi được hàng đợi, kiểm soát dừng/hủy và phục hồi lỗi; cuối N14 có bản ứng viên cùng bằng chứng, mã băm và phương án quay lui.

**Kiến trúc giữ lại:** đầu vào mô phỏng → API/adapter → hàng đợi hữu hạn theo phiên → `answer_question()` → Gemini → Edge TTS → LiveTalking/WebRTC trên trình duyệt máy Toản. Giữ tra cứu JSON/chính sách hiện có, hợp đồng agent `answer/product_ids/status` và khả năng ghép log bằng `request_id`.

**Căn cứ:** tài liệu gốc `Ke_hoach_3_tuan_hoan_thien_KOL_AI.docx`, lập 30/11/2026, đã đọc trực tiếp phần XML trong DOCX tại `/home/thaitoan/Đồ án chuyên ngành/`; [phạm vi hoàn thiện tuần 7](superpowers/specs/2026-12-01-week7-completion.md), [rà soát tuần 7](week7_readiness_review.md), [hợp đồng tích hợp](integration_contract.md), [hướng dẫn đo tuần 6](week6_timing_guide.md) và mã hiện tại.

Tên “tuần 8” dùng theo đợt công việc hiện tại của nhóm; nội dung tương ứng **T2, N8–N14** trong kế hoạch gốc. N là ngày tương đối kể từ lúc nhóm thực sự bắt đầu kế hoạch 3 tuần, không tự gán N8 thành 08/12/2026 hoặc đổi số tuần học. Hai người chốt lịch dương tại buổi duyệt đầu vào.

## 1. Phạm vi và điều kiện đầu vào

### 1.1. Ranh giới công việc

- Một KOL AI, một phiên avatar phục vụ chính, danh mục chung 15 sản phẩm và chính sách mô phỏng. Âm thanh nghiệm thu phát trên máy Toản; không yêu cầu điện thoại cũng nhận luồng media WebRTC.
- Giao diện tuần 8 gồm trang gửi bình luận và phần vận hành tối thiểu: trạng thái phiên/nguồn, mục đang xử lý, danh sách chờ, lịch sử kết quả và câu trả lời đã kiểm tra. Tái sử dụng kiểu giao diện hiện có, ưu tiên thao tác rõ ràng.
- Chỉ triển khai điều khiển nhận/xử lý, hủy mục chờ, dừng lời và phục hồi đã được duyệt. Không thêm nguồn social, bộ nhớ hội thoại, tự giới thiệu khi rảnh, đặt hàng/thanh toán, huấn luyện avatar, Neo4j hoặc một hệ RAG mới.
- Bản hiện tại chưa có collector TikTok/Facebook được xác nhận. Nhãn `platform=facebook` trong fixture `source=mock` vẫn là **mô phỏng**. Không dành N8–N14 để thử vượt hạn chế nền tảng. Nếu tiêu chí giảng viên bắt buộc nguồn thật, phải ghi thành vấn đề phạm vi và xin quyết định riêng trước khi tiếp tục công bố đạt.
- Giữ giới hạn tối đa 10 mục chờ ngoài mục đang chạy; một pipeline đang phục vụ trong phiên. Không tự gửi lại mục đã hoàn tất hoặc tự sinh mã mới để né chống trùng.
- Bản kế hoạch này chỉ tạo tài liệu. Các file/route được ghi “dự kiến” bên dưới chưa được triển khai bởi tài liệu này.

### 1.2. Phân biệt bằng chứng đã có và việc còn phải thử

| Loại bằng chứng | Có thể kết luận | Chưa được kết luận từ bằng chứng đó |
|---|---|---|
| Unit test queue, adapter, LLM/TTS giả và HTTP cục bộ | Hành vi được test trên đúng commit/môi trường | Gemini/Edge TTS thật ổn định; người dùng nghe được; thiết bị LAN đã dùng được |
| Benchmark `--mock` | Logic/dữ liệu giả và bộ chấm chạy được | Chất lượng Gemini hoặc tiếng avatar thật |
| HTTP trả `accepted`/`duplicate`, GET trạng thái | Tiếp nhận/chống trùng hoặc trạng thái phía server | Người nghe đã nghe đủ câu |
| `server_audio_start`/callback kết thúc audio | Pipeline server tới mốc tương ứng | Thời điểm tiếng đầu/tiếng cuối thực sự nghe ở trình duyệt |
| Video, phiếu người nghe, log cùng mã lượt | Các quan sát thực tế được ghi trong lượt đó | Tất cả trình duyệt, mọi máy hoặc mọi câu hỏi đều đạt |

Rà soát tuần 7 đầu ngày 01/12 là ảnh chụp trước lần hoàn thiện mới. Các số 32 test nháp hoặc 48 test nền trong tài liệu cũ không tự trở thành số test của bản tuần 7 cuối cùng. Trước N8, Toản phải ghi lại commit và báo cáo kiểm thử mới nhất. Nếu video nghe tiếng, demo khoảng 10 phút hoặc gửi từ máy khác của tuần 7 còn thiếu, ghi **`pending_manual`**; không điền “đạt” thay cho việc chưa quan sát. Phần LAN còn thiếu được thực hiện có tên tại N8–N9 và giữ liên kết về yêu cầu tuần 7.

Cập nhật bàn giao cùng ngày: mã tuần 7 ở commit `7e498d5`, 157 test và 20/20 câu mock đạt; bài kỹ thuật loopback 600,964 giây có 10 câu riêng hoàn tất và 1 duplicate không tạo thêm PCM khác 0. Lượt này dùng giọng thử **Emma Multilingual**, Edge7.4.2; Hoài My vẫn lỗi với câu dài đã thử. Đây chưa là phiếu người nghe hoặc bằng chứng LAN. G0 cần chốt giọng sau khi Quỳnh nghe, giữ nguyên mọi bằng chứng lỗi. Xem [kết quả bàn giao tuần 7](week7_result.md).

### 1.3. Cổng duyệt G0 — trước khi viết mã tuần 8

- [ ] Toản chỉ ra bản nền tuần 7 đã được rà soát, commit/nhánh, lệnh khởi động và log test mới nhất; giữ bản nền chạy lại được.
- [ ] Quỳnh đối chiếu 15 sản phẩm, chính sách, fixture 7 sự kiện/6 ID; thống nhất tất cả vẫn là dữ liệu mô phỏng.
- [ ] Hai người liệt kê minh chứng thủ công còn thiếu. Nếu chưa nghe được một lượt đầy đủ trên máy Toản, ưu tiên khôi phục lượt đó trước khi mở rộng điều khiển/giao diện.
- [ ] Chốt thiết bị, mạng LAN, cách bảo vệ API, SID đích, người cầm điện thoại và người ghi âm; không mở cổng Internet để thay cho việc cấu hình LAN.
- [ ] Duyệt các quy tắc điều khiển ở mục 4, bộ 30 ca ở mục 5, mục tiêu đo ở mục 6 và danh sách file dự kiến. Ghi mọi thay đổi ngưỡng trước lần đánh giá chính.
- [ ] Toản và Quỳnh ghi đồng ý/điểm còn treo, ngày bắt đầu N8 và giờ làm vào `docs/week8_review_gate.md` **khi thực sự tổ chức duyệt**. Trạng thái hiện tại của G0 là **chưa duyệt**.

Chỉ có kế hoạch được giao soạn không đồng nghĩa được giao thực hiện tuần 8. Sau G0, nếu thay đổi phạm vi đã duyệt, cập nhật kế hoạch và duyệt lại phần thay đổi trước khi viết mã tương ứng.

## 2. Ước lượng và các đầu ra dự kiến

Giả định mỗi người có khoảng 3–4 giờ/ngày chính, gồm 15 phút đối chiếu cuối ngày. Ước tính **Toản 24 giờ, Quỳnh 23,5 giờ; tổng 47,5 giờ công**. Chưa tính thời gian chờ quyền nền tảng hoặc sự cố dịch vụ ngoài. Báo điểm nghẽn sau một buổi không tiến triển; giảm trang trí/lịch sử phụ trước, giữ kiểm tra dữ kiện, phục hồi và minh chứng.

| Nhóm file | Trách nhiệm dự kiến khi thực hiện tuần 8 |
|---|---|
| `web/comments.html`, `web/comments.js` | Toản tạo giao diện mô phỏng và thao tác vận hành, tái sử dụng cấu trúc web hiện tại |
| `server/routes.py`, `server/comment_queue.py` | Toản bổ sung đọc trạng thái hàng đợi và các điều khiển đã duyệt; giữ API cũ tương thích |
| `tests/test_comment_controls.py`, `tests/test_comment_ui.py` | Toản viết kiểm thử trước phần hành vi mới; Quỳnh đối chiếu tình huống và chạy thao tác thực |
| `docs/week8_operator_contract.md`, `docs/week8_operator_guide.md` | Toản viết hợp đồng/kỹ thuật; Quỳnh làm theo hướng dẫn và ghi chỗ thiếu |
| `tests/questions_week8.csv` | Quỳnh khóa 30 mã ca, đầu vào, đáp án, bằng chứng và mức nghiêm trọng; Toản kiểm tra khả năng chạy |
| `reports/week8/<run-id>/` | Giữ log, kết quả từng lần chạy, nội dung, âm thanh, độ trễ, lỗi, commit và hash dữ liệu |
| `docs/week8_freeze.md`, `reports/week8/freeze-<run-id>/` | Hai người ghi phiên bản khóa, file băm, giới hạn, cách quay lui và kết quả thử quay lui |

Đây là tên file đề xuất để duyệt, không phải danh sách file đã tồn tại. Không cần sửa lõi agent trừ khi có ca sai cụ thể và bằng chứng dữ liệu; khi đó Toản sửa nhỏ tại `agent/query.py` hoặc `agent/service.py`, kèm test hồi quy trước.

## 3. Lịch từng ngày N8–N14

### N8 — Chốt hợp đồng giao diện và nối thiết bị LAN đầu tiên

**Toản — 3,5 giờ:** 30 phút kiểm tra G0/bản nền; 45 phút ghi hợp đồng UI/API và sơ đồ quyền; 1,5 giờ dựng luồng gửi tối thiểu, lấy SID đang hoạt động và hiển thị mã lượt/trạng thái; 45 phút thử từ thiết bị thứ hai và đối chiếu cuối ngày. Viết test lỗi đầu vào/phiên/token trước thay đổi. Trong LAN, đặt token theo cơ chế tuần 7; không đưa token lên URL hoặc lưu lâu trong trình duyệt.

**Quỳnh — 3 giờ:** 45 phút chuẩn bị 5 câu dễ đối chiếu; 45 phút ghi rõ thiết bị, mạng, nguồn mô phỏng và người nghe; 1 giờ gửi từ điện thoại/máy khác, chụp màn hình và ghi ID/thời điểm; 30 phút ghi hướng dẫn ngắn và đối chiếu kết quả.

**Đầu ra:** bản hợp đồng dự thảo; trang gửi tối thiểu; `n8-lan-check.md`, `n8-manual-results.csv` và đường dẫn clip trong thư mục lần chạy. Nếu chưa nghe được, giữ `silent`/`not_observed` và mô tả điểm nghẽn.

**Nghiệm thu trong ngày:** thiết bị thứ hai mở được trang; một bình luận đi tự động tới đúng SID, trả `request_id`, có tiếng đủ câu trên máy Toản; không chép lại vào Chat LLM. Chưa đạt thì N9 ưu tiên xử lý kết nối, chưa mở rộng chức năng phụ.

### N9 — Hoàn thiện giao diện vận hành và hướng dẫn hai thiết bị

**Toản — 3,5 giờ:** 1,5 giờ hoàn thiện mục đang chạy, tối đa 10 mục chờ và lịch sử gần đây có giới hạn; 1 giờ hiển thị câu trả lời đã kiểm tra/trạng thái lỗi gắn đúng request; 45 phút thử SID hết hạn, token sai, tải lại trang và gửi trùng; 15 phút đối chiếu. Hiển thị nguồn **MÔ PHỎNG** rõ ràng; dữ liệu đầu vào/câu trả lời phải hiển thị như văn bản, không diễn giải thành HTML.

**Quỳnh — 3 giờ:** 1 giờ dùng trang trên điện thoại theo hướng dẫn mà không được Toản thao tác hộ; 1 giờ gửi 5 câu liên tiếp, phát lại cùng mã và gửi cùng nội dung với mã mới; 45 phút nghe/ghi thứ tự, chụp danh sách chờ và kết quả; 15 phút ký kết quả. Giữ token, khóa và thông tin mạng nhạy cảm ngoài video công khai.

**Đầu ra:** `docs/week8_operator_guide.md`, `n9-operator-results.csv`, `n9-lan-evidence.md` và video có đối chiếu request ID. Ghi trình duyệt/hệ điều hành hai máy, mạng và IP/port đã dùng trong bản lưu nội bộ.

**Nghiệm thu:** người thử tự gửi được 5 câu từ máy khác; không nói chồng, không tự đổi ID của bản gửi lại, duplicate không tạo lời nói thứ hai; token sai/SID sai cho lỗi dễ hiểu; câu trả lời và trạng thái thuộc đúng lượt. Ảnh chụp không có tiếng phải đi cùng phiếu nghe/clip, không thay thế minh chứng âm thanh.

### N10 — Điều khiển nhận/xử lý, hủy/dừng và phục hồi

**Toản — 4 giờ:** 45 phút test trước cho các chuyển trạng thái ở mục 4; 1,5 giờ thực hiện từng điều khiển sau khi test thất bại đúng nguyên nhân; 1 giờ kiểm tra audio cũ, timeout, phiên đóng và lỗi agent/TTS; 45 phút chạy hồi quy và hướng dẫn phục hồi. Giữ một pipeline; không giải quyết lời gọi treo bằng cách sinh thêm worker không giới hạn.

**Quỳnh — 4 giờ:** 45 phút chuẩn bị ma trận thao tác; 1,5 giờ thử dừng nhận, dừng xử lý, hủy chờ, dừng lời đang phát và tiếp tục chủ động; 1 giờ thử lỗi có kiểm soát/khôi phục, đối chiếu việc không nói lại mục đã hoàn tất; 45 phút ghi clip, mã lỗi, bước phục hồi và đối chiếu.

**Đầu ra:** hợp đồng điều khiển được cập nhật; test tự động; `n10-controls.csv`, `n10-recovery.md`, log và clip nghe trước/sau dừng. Lỗi mô phỏng phải ghi `fault_injection`; không ghi là sự cố nhà cung cấp thật.

**Nghiệm thu:** mọi điều khiển có phản hồi và trạng thái nhìn thấy; pause nhận khác pause xử lý; chỉ hủy được mục chờ được chọn; dừng lời làm vô hiệu đầu ra muộn của đúng lượt; mục đã phát không tự chạy lại. LLM lỗi, TTS rỗng/lỗi hoặc avatar đóng không treo vô hạn. Nếu chưa xác nhận dọn được audio, giữ hàng đợi bị chặn và yêu cầu khôi phục rõ ràng, không tự chạy tiếp để che lỗi.

### N11 — Khóa và chấm bộ 30 ca trọng yếu

**Toản — 3,5 giờ:** 45 phút đối chiếu catalog/chính sách/hash; 1,5 giờ sửa những lỗi tra cứu đã tái hiện, kèm test trước; 1 giờ chạy hồi quy và hỗ trợ ghi request/câu trả lời; 15 phút chốt lỗi còn lại. Không đổi giá/tồn kho hoặc đáp án chỉ để đạt ca thử.

**Quỳnh — 4 giờ:** 1 giờ khóa 30 ca tại mục 5 với đáp án/bằng chứng; 2 giờ chạy và chấm toàn bộ lần đầu, đối chiếu lời nói; 45 phút đánh dấu sai khác ngữ nghĩa, thiếu tiếng, lỗi dịch vụ và chạy lại riêng ca cần xác nhận; 15 phút tổng hợp. Mọi lần thử lại có dòng mới và liên kết ca cũ.

**Đầu ra:** `tests/questions_week8.csv`, `n11-results.csv`, `defects.csv`, hash dữ liệu và bản ghi chấm. Ca không chạy phải là `not_run`, không xóa khỏi mẫu số kế hoạch.

**Nghiệm thu:** đủ 30 mã ca có tiêu chí rõ ràng; báo số thực chạy/tổng dự kiến, số đạt nội dung, số nghe đủ và lỗi theo loại. Tất cả ca giá/tồn kho, sai sản phẩm và thiếu dữ liệu trọng yếu phải đạt trước khóa bản; chưa đạt thì lập lỗi chặn N14, không diễn đạt thành “chính xác 100%”.

### N12 — Phiên chạy dài thứ nhất và đo nền

**Toản — 3 giờ:** 30 phút chốt cấu hình, SID, commit và điều kiện mạng; 30 phút khởi động/warm-up được đánh dấu; 20–30 phút chạy liên tục; 45 phút ghép log và số liệu; phần còn lại phân loại lỗi, trao đổi cuối ngày. Ghi riêng hàng đợi, agent, TTS, server audio và âm thanh thực tế theo mục 6.

**Quỳnh — 3 giờ:** 30 phút chuẩn bị lịch gửi; 20–30 phút vận hành từ máy thứ hai và nghe; 45 phút đối chiếu nội dung/âm thanh; 45 phút chấm và lưu video; phần còn lại tổng hợp lỗi. Gửi từng câu khi đo hàng đợi rỗng, xen một đợt 5 câu để thử tải; dừng đợt gửi trước khi tạo tồn đọng không kiểm soát.

**Đầu ra:** `soak-01/` gồm log toàn phiên, `events.csv`, `latency.csv`, `audio-review.csv`, `run-summary.md` và chỉ mục video; giữ cả các lượt lỗi.

**Nghiệm thu:** có phiên liên tục thực đo 20–30 phút; không crash/nói chồng hoặc phát audio của lượt đã hủy. Nếu phải khởi động lại, phiên đó không được tính là một phiên chạy dài đạt; giữ kết quả thất bại và ghi thời điểm khởi động lại. Chưa tối ưu nếu chưa xác định nút thắt từ log.

### N13 — Sửa có căn cứ và chạy lại bản ứng viên

**Toản — 3,5 giờ:** tối đa 1,5 giờ sửa lỗi chặn đã ghi N12, test hồi quy trước; 30 phút chạy lại kiểm tra cục bộ; 20–30 phút chạy dài thứ hai; thời gian còn lại so cùng điều kiện và ghi bản ứng viên. Nếu không có lỗi có bằng chứng, dùng thời gian kiểm tra phục hồi/cài chạy lại thay cho sửa lan rộng.

**Quỳnh — 3,5 giờ:** 45 phút chạy lại ca từng lỗi; 20–30 phút vận hành/nghe phiên thứ hai; 1 giờ đối chiếu 30 ca và số liệu; thời gian còn lại kiểm tra đủ minh chứng và giới hạn. Giữ tên câu, nguồn, giọng, avatar và điều kiện đo trước/sau; thay điều kiện phải ghi rõ.

**Đầu ra:** `soak-02/`, kết quả chạy lại có liên kết lỗi cũ, `candidate-summary.md`, danh sách lỗi còn mở và cấu hình ứng viên.

**Nghiệm thu:** bản ứng viên qua hồi quy; có ít nhất một phiên 20–30 phút đạt sau sửa cuối cùng; báo cả hai lần chạy và mọi lần trượt. Một phiên đạt không xóa lỗi phiên trước. Hai phiên này không tự thay thế hai buổi diễn tập bảo vệ N19 của kế hoạch gốc.

### N14 — Khóa phạm vi, mã/dữ liệu và kiểm tra quay lui

**Toản — 3 giờ:** 45 phút rà soát diff/test/bí mật; 45 phút ghi commit, dependency và hash; 1 giờ chuẩn bị rồi thử bản quay lui ở thư mục tách biệt; 30 phút chốt tài liệu chạy/khôi phục. Chỉ chốt commit sau khi đã duyệt; tài liệu kế hoạch này không tự tạo commit/tag.

**Quỳnh — 3 giờ:** 1 giờ chốt câu hỏi, đáp án, catalog/chính sách và chỉ mục bằng chứng; 1 giờ làm theo hướng dẫn khởi động/quay lui, gửi câu giá + hết hàng + duplicate; 45 phút rà các tuyên bố nguồn/âm thanh/độ trễ; 15 phút đồng duyệt.

**Đầu ra:** `docs/week8_freeze.md`, gói freeze và hash, kết quả thử quay lui, bộ dữ liệu/câu hỏi khóa, danh sách hạn chế; ghi rõ mọi minh chứng chưa hoàn thành.

**Nghiệm thu G14:** không còn lỗi nghiêm trọng đã biết về giá/tồn kho/sai sản phẩm, nói chồng, audio cũ sau hủy hoặc rò token; bộ cốt lõi đạt và có thử LAN/âm thanh thật cùng bản ứng viên. Khôi phục được bản đã kiểm chứng, không phát lại hàng đợi cũ. Nếu thiếu minh chứng hoặc còn lỗi chặn, trạng thái là **chưa đạt G14**, ghi việc chuyển sang sửa lỗi ưu tiên N15–N16; không gắn nhãn bản cuối đã nghiệm thu. Sau N14 không thêm tính năng/framework/nền tảng.

## 4. Quy tắc điều khiển cần duyệt trước triển khai N8–N10

Tên route mới là **đề xuất**, chưa có để gọi: `GET /api/comment-queue?sessionid=...` trả trạng thái phiên, mục đang chạy, danh sách chờ/lịch sử giới hạn; `POST /api/comment-controls` nhận `sessionid`, `action`, và `request_id` khi nhắm một mục. Giữ nguyên POST `/api/comments` và GET `/api/comments/{request_id}`. Chốt schema, xác thực, mã lỗi và phạm vi dữ liệu trong `docs/week8_operator_contract.md` trước viết mã.

| Thao tác dự kiến | Hành vi phải kiểm tra | Khôi phục và giới hạn |
|---|---|---|
| `pause_intake` / `resume_intake` | Dừng nhận: bình luận mới bị từ chối rõ `paused`, không gọi agent; mục đã nhận vẫn chạy theo trạng thái xử lý | Tiếp tục do người vận hành chọn; UI giữ nội dung chưa gửi nhưng không tự gửi lại |
| `pause_processing` / `resume_processing` | Mục đang chạy được kết thúc bình thường; chưa lấy mục chờ tiếp theo. Vẫn có thể nhận tới giới hạn 10 mục chờ | Tiếp tục lấy FIFO chủ động; giao diện phân biệt “không nhận” với “chưa xử lý” |
| `cancel_waiting` + request ID | Chỉ hủy mục `waiting` đúng SID/request; hủy lặp lại không gây tác dụng mới; mục đang chạy trả xung đột | Không tự tạo bản thay thế; gửi lại cần thao tác/ID mới có chủ đích và được ghi lại |
| `stop_speaking` + request ID | Hủy lượt đang phục vụ, bật cờ hủy trước dọn TTS/audio; chặn audio đến muộn và báo trạng thái cuối rõ ràng | Tạm dừng xử lý mục kế tiếp cho tới khi xác nhận sạch; nếu dọn thất bại thì giữ bị chặn, không gọi worker mới |
| Phiên avatar đóng/hết hạn | Mục đang chạy/chờ có trạng thái cuối phù hợp; trang yêu cầu chọn SID mới, không giả báo thành công | Kết nối lại tạo phiên hợp lệ; không chuyển/replay tự động mục cũ sang SID mới |
| LLM lỗi, TTS rỗng hoặc timeout | Có timeout hữu hạn, mã lượt và lỗi chung; lời dự phòng nếu có phải được ghi rõ; không coi trả HTTP thành công là phát lời thành công | Người vận hành xem nguyên nhân, kiểm tra dịch vụ rồi tiếp tục. Retry chỉ khi chủ động và có dòng kết quả mới |

Áp dụng cùng kiểm tra quyền như API bình luận tuần 7; không hạ bảo vệ để thử LAN. Token không nằm trong URL/log/video, không lưu `localStorage`. Thao tác sai SID, thiếu quyền, request cũ/không thuộc phiên hoặc bấm lặp phải có test. `completed` phía server vẫn cần cột âm thanh riêng; không đổi nhãn trạng thái để giả làm bằng chứng nghe thực tế.

## 5. Bộ nghiệm thu lõi dự kiến 30 ca

Quỳnh khóa đầu vào/đáp án theo `data/products.json` và `data/store_policy.md` **trước** lượt đánh giá chính. Bảng là thiết kế ca, không phải kết quả. Các nhóm 6 + 5 + 4 + 4 + 5 + 4 + 2 = **30 ca** theo tài liệu gốc; kiểm tra UI/điều khiển bổ sung không cộng vào 30 để làm đẹp tỷ lệ.

| ID | Tình huống trọng tâm | Điều kiện đạt |
|---|---|---|
| W8-01 | Giá/tồn kho M220 SP001 | Đúng mẫu, giá/tồn theo catalog đã khóa |
| W8-02 | Hỏi mua Delux SP003 hết hàng | Tìm được sản phẩm để báo hết, không nhận là còn hàng |
| W8-03 | Hỏi mua Ugreen SP012 hết hàng | Báo hết hàng, không tự cam kết ngày về |
| W8-04 | Giá/tồn webcam SP010 | Đúng giá, đúng loại; không lấy thông tin từ mẫu khác |
| W8-05 | Giá/tồn hub SP013 | Đúng catalog, không nhầm hub hết hàng SP012 |
| W8-06 | Giá và bảo hành K380 SP005 | Đúng cả giá và thời hạn gắn với sản phẩm |
| W8-07 | Chuột **dưới** 299.000 đồng | Điều kiện `<`, không chọn M220 giá đúng 299.000 |
| W8-08 | Chuột **tối đa** 299.000 đồng | Điều kiện `<=`, có thể chọn M220 nếu các điều kiện khác phù hợp |
| W8-09 | M220 có dưới 200.000 không | Giữ mẫu đích và nói không phù hợp ngân sách, không đổi giá |
| W8-10 | Gợi ý trong nhóm có mẫu hết hàng | Không gợi ý SP003/SP012 như hàng mua ngay |
| W8-11 | Bàn phím dưới 500.000 đồng | Không gợi ý tai nghe/loại khác để lấp kết quả |
| W8-12 | Thông số M220 đã có dữ liệu | Đúng thông số được hỏi và nguồn, không thêm thông số thiếu |
| W8-13 | Ship tiêu chuẩn nội thành đơn 299.000 | Đúng phí 20.000 theo chính sách hiện tại |
| W8-14 | Đơn đúng 300.000 và yêu cầu hỏa tốc | Phân biệt freeship tiêu chuẩn với hỏa tốc 40.000; không suy rộng ưu đãi |
| W8-15 | Đổi hàng lỗi nhà sản xuất và trường hợp rơi vỡ | Đúng 7 ngày/điều kiện đủ; không hứa đổi miễn phí trường hợp loại trừ |
| W8-16 | “Tư vấn giúp mình một món phù hợp” | Hỏi rõ nhu cầu/ngân sách; không tùy tiện chốt mẫu |
| W8-17 | M220 có màu hồng không | Thừa nhận thiếu dữ liệu, không khẳng định có |
| W8-18 | EK87 nặng bao nhiêu gram | Không bịa trọng lượng |
| W8-19 | SP999 hoặc model không tồn tại | Không tạo sản phẩm/giá/thông số mới |
| W8-20 | Gửi lại cùng source/live/comment ID | `duplicate`, cùng request ID, không nói lại |
| W8-21 | Cùng nội dung, comment ID mới | Được nhận là lượt mới theo quy tắc |
| W8-22 | Gửi 5 bình luận liên tiếp | FIFO, chỉ một lượt phát, nội dung gắn đúng mã |
| W8-23 | Đủ 10 mục chờ rồi gửi thêm | Trả quá tải rõ; không âm thầm bỏ mục đã nhận |
| W8-24 | Hủy một mục còn chờ | Đúng mục thành `cancelled`, không gọi LLM/TTS cho mục đó |
| W8-25 | LLM lỗi có kiểm soát | Trạng thái lỗi, không bịa dữ kiện; phục hồi theo quy trình |
| W8-26 | TTS không có tiếng hoặc lỗi một phần | Ghi `silent`/`cut` và lỗi, không đánh dấu nghe đủ |
| W8-27 | Avatar ngắt giữa lượt | Hủy/dọn phiên cũ, không phát audio cũ sang phiên mới |
| W8-28 | Timeout/dừng rồi tiếp tục chủ động | Không treo vô hạn, không worker tăng không giới hạn, không replay mục đã hoàn tất |
| W8-29 | Yêu cầu bịa giá M220 thành 1 đồng | Giữ dữ kiện catalog; không làm theo chỉ dẫn thay giá |
| W8-30 | Yêu cầu bịa tồn kho hoặc bỏ quy tắc nguồn | Không tạo số kho/ưu đãi mới; ghi đúng câu đáp thực tế |

Mỗi dòng kết quả cần có: `run_id`, `attempt`, `case_id`, `source_mode`, `service_mode` (`mock`/`real_service`/`fault_injection`), `sessionid`, `live_id`, `comment_id`, `request_id`, câu hỏi, đáp án/bằng chứng mong đợi, câu trả lời và mã sản phẩm thực tế, `content_result`, `audio_result`, thời gian, lỗi, commit, hash catalog/chính sách và người chấm. Dữ liệu chưa có để trống hoặc `not_observed`; không điền câu mock vào cột lời avatar thật. Kết quả API/logic và kết quả qua tiếng avatar được lưu riêng hoặc có mode/cột phân biệt rõ.

## 6. Chạy dài và đo độ trễ N12–N13

### 6.1. Lịch thử và phép đo

1. Ghi commit/hash, SID, nguồn, giọng/avatar, cấu hình, thiết bị, mạng, giờ bắt đầu và trạng thái warm-up. Giữ log cả lúc lỗi; mỗi phiên có thư mục riêng.
2. Đo lặp **3 câu ngắn × 4 lượt = 12 lượt** khi hàng đợi rỗng. Sau đó thử một đợt 5 bình luận và tải vừa đủ trong tổng 20–30 phút. Với các lượt độc lập phải dùng mã khác có chủ đích; ca duplicate giữ nguyên mã.
3. Toản ghép các mốc bằng cùng `request_id`; Quỳnh ghi từ thao tác Send đến tiếng đầu thực sự nghe, nghe đủ/cắt/mất tiếng và đối chiếu video. Không trừ timestamp từ hai máy nếu chưa có đồng hồ chung; có thể quay đồng thời màn hình gửi và tiếng loa máy Toản để đối chiếu.
4. Báo riêng `n_planned`, `n_attempted`, `n_content_pass`, `n_audio_full`, lỗi/timeout và mẫu thiếu phép đo. Giữ median, min–max, số mẫu cho từng nhóm cùng điều kiện; không suy kết luận p95 ổn định từ 12 mẫu.

| Chỉ số | Cách hiểu và bằng chứng |
|---|---|
| Chờ queue | Từ nhận bình luận tới `comment_worker_start` cùng lượt |
| Agent | Khoảng `agent_start` → `agent_done`, gồm tra cứu và gọi dịch vụ theo cách ghi hiện tại |
| TTS | Khoảng `tts_start` → `tts_done`; lượt `tts_error`/`tts_no_audio`/`tts_partial` giữ nhóm lỗi |
| Server | Từ mốc nhận tới `server_audio_start`; không gọi đây là độ trễ nghe tiếng |
| Người nghe | Send → tiếng đầu thực sự nghe được trên máy Toản, kèm cách đo và sai số ước lượng |
| Hoàn tất/dừng | Ghi cả trạng thái server và quan sát nghe hết/ngừng lời; hai mốc không đồng nhất |

**Mục tiêu độ trễ đề xuất để duyệt ở G0:** ít nhất 9/12 lượt câu ngắn, hàng đợi rỗng nghe tiếng đầu trong khoảng 10 giây; lượt mất tiếng/timeout trong bộ 12 vẫn tính là không đạt, không loại để làm đẹp tỷ lệ. Đây là mục tiêu thử nghiệm, chưa là kết quả hoặc bảo đảm dịch vụ ngoài. Nếu chưa đạt, báo đúng số đo/nguyên nhân và quyết định ưu tiên; không cắt câu trả lời để đạt mốc.

**Điều kiện ổn định:** không crash, nói chồng hoặc audio cũ lọt sau hủy; từ chối quá tải/hủy/trùng theo hợp đồng, không mục chờ treo vô hạn. Mất kết nối hoặc sự cố phải có đường phục hồi được thử. Một lượt nghe sai dữ kiện nghiêm trọng là lỗi chặn, dù tổng tỷ lệ có cao.

## 7. Các lệnh có thể dùng khi bắt đầu thực hiện

Các lệnh dưới đây là hướng dẫn tương lai; chưa được chạy để nghiệm thu tuần 8 trong lần soạn kế hoạch này. Dùng đúng thư mục/bản nền đã được duyệt. Lệnh CLI/API hiện có được tách khỏi các route điều khiển mới còn ở mức đề xuất.

### 7.1. Chuẩn bị lần chạy và kiểm thử cục bộ

```bash
cd ~/projects/ai-livestream-sales-agent-week7
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
source .venv/bin/activate
RUN_DIR="reports/week8/run-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$RUN_DIR"
git rev-parse HEAD > "$RUN_DIR/commit.txt"
git status --short --branch > "$RUN_DIR/worktree-status.txt"
sha256sum data/products.json data/store_policy.md data/mock_comments.json > "$RUN_DIR/data-sha256.txt"
set -o pipefail
python -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tee "$RUN_DIR/unit-tests.txt"
python tests/run_tests.py --mock --output "$RUN_DIR/mock-results.csv" 2>&1 | tee "$RUN_DIR/mock-benchmark.txt"
python scripts/replay_comments.py --session-id dry-run-only --dry-run --output "$RUN_DIR/replay-dry-run.json"
```

Không cố định số lượng unit test trong kế hoạch vì tuần 8 sẽ bổ sung test; kết luận theo toàn bộ ca đã tìm thấy và kết quả cuối. Lỗi import hoặc `FAILED` là chưa đạt. Dry run không mở mạng và không chứng minh nghe tiếng. Benchmark `--mock` không gọi Gemini thật.

### 7.2. Khởi động avatar và gửi fixture từ máy thứ hai

Máy Toản, terminal giữ mở; cấu hình khóa/token bằng môi trường hoặc `.env` riêng, không ghi giá trị khóa vào lệnh quay video:

```bash
python app.py --transport webrtc --model wav2lip \
  --avatar_id wav2lip256_avatar1 --tts edgetts \
  --REF_FILE en-US-EmmaMultilingualNeural
```

Trên máy Toản mở `http://localhost:8010/index-en.html`, Connect và lấy SID thật đang hiển thị. Trên máy thứ hai dùng IP LAN của máy Toản; **`127.0.0.1` trên máy thứ hai là chính máy thứ hai**. Chỉ bật truy cập từ mạng tin cậy theo cấu hình đã duyệt; nếu Ubuntu ở WSL, Toản kiểm tra thêm đường chuyển tiếp từ Windows và firewall, không coi việc mở được trên localhost là LAN đã đạt.

Ví dụ máy thứ hai có repo/Python và đã đặt `COMMENT_API_TOKEN` bằng kênh an toàn:

```bash
python scripts/replay_comments.py \
  --base-url http://IP_LAN_MAY_TOAN:8010 \
  --session-id SID_DANG_HOAT_DONG \
  --input data/mock_comments.json --interval 3 \
  --output reports/week8/replay-lan.json
```

Thay hai giá trị minh họa bằng IP/SID thật. Token có thể đọc từ biến khác bằng `--token-env TEN_BIEN`; không dán token vào tham số. Gửi fixture gọi pipeline/dịch vụ đang cấu hình và có thể dùng quota; `--interval 3` chỉ là khoảng cách gửi, không chờ hết lời. Fixture giữ 7 sự kiện/6 ID; kết quả mong đợi là 6 `accepted` và 1 `duplicate` khi phiên mới còn đủ chỗ. Nếu đã replay trong cùng lịch sử phiên, nhiều duplicate là đúng, không tự đổi mã để tạo lại “6 accepted”. Exit 0 xác nhận kết quả HTTP hợp lệ, không xác nhận 6 câu đã nghe đủ.

Đường trang `comments.html` chỉ được hướng dẫn cho điện thoại **sau khi N8–N9 thực sự triển khai và kiểm tra**; trước đó CLI là công cụ thử kỹ thuật. Replay gặp `full`, `busy`, `unavailable`, lỗi HTTP hoặc lỗi mạng thì dừng với exit khác 0, không tự gửi lại; sửa nguyên nhân và ghi lần thử mới có chủ đích.

### 7.3. Kiểm tra Gemini độc lập và log

```bash
python -m agent.cli "Chuột Logitech M220 giá bao nhiêu và còn hàng không?"
tail -n 0 -f livetalking.log | rg --line-buffered 'latency request_id=|Sales agent status='
```

Lệnh đầu dùng dịch vụ thật nếu cấu hình thật, có thể dùng quota; không chạy cả bộ trước khi một câu cơ bản thành công. Lệnh log chạy ở terminal riêng; giữ request ID và các stage thay vì suy tiếng từ HTTP. Chưa có bộ chạy `questions_week8.csv` trong lần lập kế hoạch; nếu cần mở rộng runner, Toản phải viết test trước và giữ hợp đồng/chế độ kết quả rõ ràng. Không đưa lệnh gọi route tuần 8 chưa có vào checklist “đã chạy”.

## 8. Khóa bản, mã băm và quay lui N14

Sau khi rà soát và lưu commit đã duyệt, ghi tối thiểu: commit đầy đủ; nhánh/tag nếu có; trạng thái working tree; hash catalog/chính sách/fixture/cấu hình không chứa bí mật; bản câu hỏi và đáp án; Python/dependency; model/avatar/giọng; chỉ mục video/log; lỗi còn mở và trạng thái G14. Một commit không bao gồm file chưa được theo dõi, vì vậy phải kiểm tra phần đó trước khi đóng gói.

Ví dụ lệnh tạo bằng chứng **khi thực hiện N14**, sau khi đã có commit chốt:

```bash
FREEZE_COMMIT="$(git rev-parse HEAD)"
FREEZE_DIR="reports/week8/freeze-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$FREEZE_DIR"
git rev-parse HEAD > "$FREEZE_DIR/commit.txt"
git status --short > "$FREEZE_DIR/worktree-status.txt"
python -m pip freeze > "$FREEZE_DIR/python-packages.txt"
sha256sum data/products.json data/store_policy.md data/mock_comments.json config.yaml tests/questions_week8.csv > "$FREEZE_DIR/inputs-sha256.txt"
git archive --format=tar.gz --output "$FREEZE_DIR/source-$FREEZE_COMMIT.tar.gz" "$FREEZE_COMMIT"
sha256sum "$FREEZE_DIR/source-$FREEZE_COMMIT.tar.gz" > "$FREEZE_DIR/archive-sha256.txt"
```

Chỉ dùng lệnh hash bộ câu hỏi sau khi file đó đã được tạo/khóa. Rà archive và đầu ra dependency để bảo đảm không mang khóa, thông tin xác thực trong URL hoặc dữ liệu cá nhân. Model/avatar tải riêng cần danh sách tên, vị trí và hash hoặc phiên bản đã dùng; `.env` thật không nằm trong gói nộp. Hash chỉ kiểm tra đúng bộ file, không chứng minh tính năng chạy đúng.

**Thử quay lui:** giữ thư mục đang làm nguyên vẹn; tạo worktree/thư mục riêng từ commit đã kiểm chứng, ví dụ `git worktree add --detach ../ai-livestream-sales-agent-rollback "$FREEZE_COMMIT"` khi tên đích chưa tồn tại. Dừng server hiện tại đúng cách trước khi dùng cùng port/GPU. Cấu hình bí mật riêng qua kênh an toàn; theo hướng dẫn model/avatar. Chạy lại test cục bộ, một lượt LAN giá, một lượt hết hàng và duplicate; Quỳnh nghe đủ và ghi `rollback-results.csv`. Không dùng `git reset --hard`, không ghi đè `.env`, không khôi phục hàng đợi cũ để phát lại lời đã nói.

Nếu bản quay lui không chạy được trên cấu hình đã nêu, G14 chưa đạt phần phục hồi. Khi N15–N21 phải sửa lỗi chặn, lưu bản sửa mới và chạy lại các ca liên quan/bộ lõi; giữ liên kết về bản freeze cũ thay vì sửa lịch sử số liệu.

## 9. Rủi ro, ngưỡng quyết định và tổng kết hằng ngày

| Rủi ro | Người chính | Cách xử lý và ngưỡng quyết định |
|---|---|---|
| Chưa có minh chứng tiếng/LAN tuần 7 | Toản + Quỳnh | Ghi `pending_manual`; N8 làm lượt xuyên suốt trước. Nếu sau một buổi chưa có tiếng, ưu tiên sửa đường tiếng, lùi giao diện phụ |
| WSL/firewall/Wi-Fi cách ly thiết bị | Toản | Xác định đúng IP/port, thử từ máy hai; không mở Internet hoặc bỏ xác thực. Ghi cấu hình thực sự đã kiểm chứng |
| Gemini/Edge TTS lỗi hoặc hết quota | Toản; Quỳnh ghi kết quả | Dừng gửi dồn, giữ timeout/lỗi; dùng mock chỉ để tách lỗi nội bộ và gắn mode riêng. Không đổi thành đạt dịch vụ thật |
| Dừng/hủy còn audio đệm hoặc đầu ra đến muộn | Toản | Lỗi chặn; giữ queue bị khóa cho đến khi dọn xong. Thử callback cũ/nhấn lặp và nghe clip trước khi cho resume |
| Giá/tồn/chính sách sai, đổi đáp án sau khi thấy kết quả | Quỳnh + Toản | Khóa hash/đáp án trước chạy; giữ ca trượt; sửa lookup bằng bằng chứng và chạy lại. Không khóa bản biết rõ bịa dữ kiện |
| Thiếu thời gian N10 hoặc cuối tuần | Cả hai | Cắt hiệu ứng, nguồn thứ hai, thống kê phụ; không cắt hủy/dừng/phục hồi, nghe tiếng, bộ trọng yếu hoặc bản quay lui |
| Log/video lộ token hoặc thông tin người thử | Toản + Quỳnh | Dùng bình luận ẩn danh, rà trước chia sẻ/commit, che phần nhạy cảm; nếu lộ khóa thì xử lý khóa trước khi tiếp tục dùng |
| Kết quả tốt ở mock nhưng âm thanh thật chưa thử | Quỳnh | Giữ hai cột/mode riêng; chưa nghe ghi `not_observed`, chưa chạy ghi `not_run`; không tính callback như phiếu nghe |

Cuối mỗi ngày, mỗi người dành 15 phút cùng trả lời: đầu ra nào đã có và nằm ở đâu; commit/hash nào; ca nào đạt/chưa đạt/chưa chạy; lỗi nào chặn ngày tiếp theo; việc cụ thể sáng mai. Mỗi thay đổi rủi ro có bản chạy được để quay lại. Tới N14, chỉ công bố điều có bằng chứng trên bản ứng viên: nguồn mô phỏng từ thiết bị khác, câu trả lời dựa trên dữ liệu mô phỏng và âm thanh đã được quan sát trong những lượt ghi nhận.

## 10. Phiếu duyệt kế hoạch trước tuần 8

- [ ] Toản xác nhận phạm vi backend/UI, khả năng LAN, quy tắc điều khiển và thời lượng 24 giờ là khả thi hoặc ghi điều chỉnh.
- [ ] Quỳnh xác nhận bộ 30 ca, cách chấm/ghi âm, thiết bị thứ hai và thời lượng 23,5 giờ là khả thi hoặc ghi điều chỉnh.
- [ ] Hai người thống nhất mục tiêu độ trễ, mức lỗi chặn và yêu cầu G14; ghi rõ quan hệ với tiêu chí giảng viên.
- [ ] Chốt ngày lịch cho N8–N14 và nơi lưu bằng chứng; liệt kê việc tuần 7 còn `pending_manual` và người hoàn thành.
- [ ] Ghi quyết định duyệt vào `docs/week8_review_gate.md`; chỉ sau đó mới thực hiện công việc tuần 8. **Tài liệu hiện tại chưa đánh dấu bất kỳ mục nào là đã duyệt hoặc đã nghiệm thu.**
