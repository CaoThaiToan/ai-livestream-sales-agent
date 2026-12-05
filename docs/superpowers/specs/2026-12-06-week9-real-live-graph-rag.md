# Tuần 9 — Thiết kế đề xuất cho Toản: LIVE thật và KG/RAG

Ngày 06/12/2026. Đây là thiết kế/kế hoạch trước triển khai, chưa phải tính
năng đã có. Nền tuần 7–8 đã push ở `f0bcc8e`, mã cuối `edb7807`; quyết định
chốt và giới hạn bằng chứng ở `reports/week8/final-review-20261206/`.

## 1. Yêu cầu đầu ra và giới hạn

Luồng phải có bằng chứng: bình luận LIVE thật của phiên đang hoạt động
được người vận hành chọn → chuẩn hóa/chống trùng/queue → truy xuất
Knowledge Graph/RAG → Gemini → Viettel Lê Yến → avatar nói đủ câu.
Không sao chép bình luận vào Chat LLM để chứng minh tự động nhận nguồn.
Simulated/replay là kiểm thử/dự phòng; catalog/chính sách vẫn mô phỏng.

Ưu tiên chứng minh TikTok theo sơ đồ Toản. Có thể chọn live của mình hoặc
người khác khi kết nối thực tế cho phép, không bảo đảm truy cập mọi phòng.
Facebook là phương án nền tảng tiếp theo cần điều kiện và kiểm chứng riêng;
không công bố đã hỗ trợ bằng cách chỉ thêm source enum. Chiều phát media
trở lại TikTok/Facebook chưa nằm trong phạm vi đã chốt.

Tuần 9 hoàn thiện kỹ thuật, nghiệm thu và bằng chứng. Tuần 10 viết báo cáo.
Không tự chuyển collector/KG-RAG sang tuần viết báo cáo hoặc lấy mô phỏng
thay cho tiêu chí nguồn thật khi gặp khó.

## 2. Hiện trạng và hướng lựa chọn

Hiện có API sáu chuỗi, FIFO 10 mục chờ + một active, dedupe theo SID và
lịch sử hữu hạn, điều khiển pause/hủy/dừng, agent JSON, Viettel hn-leyen
và WebRTC. `agent/query.py` lọc JSON; chưa phải truy xuất graph. Không đổi
avatar/model/GPU hoặc thay framework vì hai phần mới này.

Hướng đề xuất: collector chạy như tiến trình phụ, đưa payload qua API có
token; graph bất biến trong bộ nhớ, nạp từ gói thực thể/fact/alias/nguồn
Quỳnh đã rà, truy xuất thật rồi tạo context có evidence cho Gemini.

Các phương án đã cân nhắc:

- Collector nằm trong app GPU: quản lý một process dễ hơn nhưng phụ thuộc
  mới có thể làm hỏng môi trường media và khó tách lỗi nguồn; chưa chọn.
- Sidecar HTTP và graph cục bộ: tái dùng queue, tách dependency, đủ cho 15
  sản phẩm; chọn làm phương án khởi đầu.
- Neo4j/vector DB/embedding service ngay: tăng cài đặt và vận hành, chưa
  cần cho bộ nhỏ. Không dùng việc vẽ sơ đồ/đổi tên JSON làm thay thế graph.

Đây là đề xuất của trợ lý, không ghi thành quyết định người dùng đã duyệt
chi tiết. Việc triển khai chỉ bắt đầu sau bước xem kế hoạch, theo yêu cầu
“lên plan trước khi bắt đầu tuần 9”.

## 3. Collector và hợp đồng nguồn

- Probe chỉ nhận, không gọi LLM/TTS; chọn @handle/URL live hợp lệ, lấy
  room/live ID thật và comment ID thật từ phiên bản thư viện được kiểm.
- TikTokLive là ứng viên thử, chưa là bằng chứng nguồn chạy. Tài liệu tác
  giả đọc 06/12 mô tả unique_id/CommentEvent và ghi đây là công cụ không
  chính thức, không production-ready. Pin phiên bản sau probe, không đoán
  tên trường msg_id/time trước khi kiểm event của đúng bản đã cài.
- Capture riêng: raw_text, canonical_text, native IDs, provider time nếu
  có, received_at và timestamp_basis, collector/normalization version.
  Không lưu cookie/token/profile người xem vào fixture/Git.
- Payload API vẫn đúng sáu chuỗi; chỉ thêm source=tiktok khi adapter và
  test tồn tại. Raw/evidence ở sidecar, không thêm field dư vào POST.
- Chuỗi NFC/trim không mất phủ định, dấu, số, model. Text trống/quá500
  từ chối có lý do; không cắt cho qua giới hạn. Thiếu stable native ID
  không được ngụy tạo bằng UUID mỗi lần nhận lại.
- Native ID dài: mapping SHA256 có namespace/version, giữ ID gốc trong
  capture. Dedupe hiện có không đổi thành bảo đảm xuyên restart.
- Buffer tối đa50; evidence append-only tối đa5 tệp ×10MiB cho một run;
  dừng trước khi ghi đè/hết chỗ, giữ nguyên segment cũ. Diagnostic log có
  thể rotate riêng. Mỗi event ghi trạng thái; không âm thầm bỏ hoặc phát
  lại dồn sau full/pause/reconnect.
- POST timeout/HTTP không rõ kết quả: ghi unknown_delivery, không đổi
  comment ID để thử lại. 404 dừng dispatch chờ SID mới, không tự tạo avatar.
- HTTP không theo redirect mang bearer; base URL không userinfo/query/
  fragment; response giới hạn64KiB và validate schema. 2xx hỏng/cụt sau
  POST cũng là unknown_delivery; 401/403 dừng dispatch, không retry dồn.
- Chọn room mới hoặc đổi SID cần thao tác có chủ đích, mở run mới; không
  tự nhập nhằng hai live hoặc tự phát backlog của phiên đã đóng.

## 4. Graph và truy xuất

Gói Quỳnh: entities/facts/aliases/knowledge_sources và data dictionary;
Toản thống nhất schema trước import. Product giữ SP001–SP015; node/edge có
ID, typed values/đơn vị và source selector/hash. Resolver phải đối chiếu
subject+field+value với nguồn, không chỉ kiểm hash/selector có tồn tại.
Mỗi loại policy có schema điều kiện bắt buộc. Source không đủ hoặc mapping
sai phải lỗi build, không nạp graph một phần rồi báo thành công.

Graph gồm quan hệ Product–Category/Feature/UseCase và PolicyClause với
điều kiện; fact giá/tồn/bảo hành kiểu số. Thực hiện lookup thực thể, duyệt
quan hệ, đánh giá số và điều kiện rồi lấy bằng chứng. Không gọi selector
JSON cũ và chỉ gắn thêm graph ID để gọi đó là KG/RAG.

Giữ đúng `<`/`<=`, truy vấn mẫu hết hàng và loại hết hàng khỏi gợi ý mua,
mousepad khác mouse; màu/trọng lượng thiếu là unknown. Câu policy phải
lấy điều kiện: miễn phí giao tiêu chuẩn khác hỏa tốc; đổi trả có loại trừ.
Câu hai ngân sách cần hai subquery có cấu trúc; parser baseline hiện chỉ
đọc ngân sách đầu. Không thêm hội thoại có nhớ vào tuần này; câu “mẫu này”
ở phiên chưa có context vẫn hỏi lại.

`RetrievalResult` chứa product IDs, context/evidence IDs, cạnh/luật thực
dùng, source/graph version, mode và outcome. Gemini chỉ nhận context lấy
ra; đáp án vẫn `answer/product_ids/status`, ID trả phải thuộc tập truy xuất.
Chế độ `json_baseline` và `graph` rõ ràng; graph lỗi thì báo lỗi, không
silent fallback và gắn nhãn thành công graph.

Trace tách khỏi response public, gắn request ID tường minh trong thread
processor. Không dùng global last_trace hoặc kỳ vọng context từ worker
tự đi sang thread mới. Bằng chứng: câu hỏi → entities → fact/edge/policy
→ context/hash → câu trả lời → TTS/audio đúng lượt.

## 5. Nghiệm thu và bàn giao

- Nguồn: đối chiếu ít nhất5 bình luận, quan sát khoảng10 phút theo kế
  hoạch nguồn gốc; không kết luận thu hết mọi comment hoặc ổn định dài hạn.
- Full turn mục tiêu D3, muộn nhất D4: bình luận thật cùng ID đi tới
  request, graph evidence, Gemini answer và avatar nghe đủ; lưu ngay clip.
- Hồi quy 30 ca tuần8, K9/L9 theo guide Quỳnh; giữ lỗi/retest, phân biệt
  ca với lượt. Hai commit đổi nhiều thành phần chỉ so toàn hệ thống,
  chưa chứng minh riêng tác động graph.
- Độ trễ: queue/agent/TTS/server và người nghe riêng; n/median/min–max,
  không tự đặt SLA, không gọi server_audio_start là tiếng đầu ở loa.
- Sau sửa cuối: hai phiên20–30phút, diễn tập2lần (lần2sau restart), tài
  liệu làm theo được, rollback có collector+graph+audio nếu muốn kết luận
  khôi phục toàn bộ bản mới, và manifest/clip/log sẵn cho tuần10.

Quỳnh chuẩn bị nguồn/dữ liệu/đáp án/chấm/minh chứng. Toản triển khai
collector, graph/retriever/trace, cấu hình dịch vụ/GPU, sửa lỗi, runbook và
rollback. Không yêu cầu Quỳnh cài GPU hoặc tự xử lý backend.

## 6. Tài liệu tham chiếu và phần chưa chắc

- Yêu cầu: `docs/output_requirements_clarification.md`.
- Phần Quỳnh: `docs/week9_quynh_guide.md`.
- Bản tác giả: https://github.com/isaackogan/TikTokLive và
  https://ttl.docs.isaackogan.com/ — kiểm tra ngày06/12, chỉ làm căn cứ
  khảo sát API, không phải bằng chứng đã kết nối trên máy Toản.
- Tính khả dụng phòng live, rate limit và điều kiện nền tảng là phụ thuộc
  ngoài, phải thử D1. Lưu lỗi thật, tiếp tục graph/data độc lập nếu blocked;
  không công bố hoàn tất đầu ra chính khi nguồn thật còn thiếu.
