# Tuần 9 — tiến độ triển khai và các cổng kiểm tra

Cập nhật bắt đầu 06/12/2026; nhánh `feature/week9-live-graph`, worktree
`ai-livestream-sales-agent-week9`, tách từ `e089af9` và đã push trước sửa mã.
Không sửa bản tuần 7–8; không coi test offline là nghiệm thu LIVE/audio.

| Mốc | Mã/kiểm thử | Điều kiện thực tế | Trạng thái |
|---|---|---|---|
| D0 | Baseline220unit/20mock/data15 đã kiểm | Có log dưới reports/week9/d0-baseline-20261206 | Đạt |
| D1/G1 | Probe đã commit `4328c53`; collector24/24, media suite244 lượt (2skip native), review chấp thuận | Probe600giây thật:9 bình luận (6cũ/3mới); chưa đối chiếu5 câu với người xem | Chưa qua G1 |
| D2 | Chuẩn hóa `1d9b913` và generic graph importer `c01eb31` đã qua review; các suite tương ứng263 và284 lượt, mỗi suite2skip | Gói dữ liệu/điều kiện policy cuối từ Quỳnh chưa có | Mã đạt; chờ dữ liệu thật được rà |
| D3 | Retriever `995770a` + fix `3a38b26`, trace/agent `e8b245f` đã qua review;332 lượt/2skip. Dùng fixture kỹ thuật rõ nhãn | Chưa có graph được Quỳnh rà hoặc dịch vụ cấu hình | Mã đạt; chưa nghiệm thu đầu cuối |
| D4/G4 | Dispatcher `ec48db0` + fix `ee0e404` qua review;368 lượt/2skip trước fix,37 kiểm thử dispatcher sau fix;24 native SDK tại môi trường riêng | Chờ nguồn thật qua queue, Gemini/Viettel và avatar đang chạy, người nghe đối chiếu | Mã đạt; chưa qua G4 |
| D5 | Evaluator/receipt `0da117d` + fix `20093d3` đã qua review từng task; giữ full planned cohort và artifact allowlist | Quỳnh chưa chấm/giao K9/L9 cuối | Mã đạt; chờ nghiệm thu |
| Final fix | `da78e3d`:396unit/394pass/2skip main+clone;25native;20mock;data15;graph/pins/dry-run10/UI | I1/I2/M1/M2/M3 đã sửa và qua scoped review tại `e7d7066`; Task8 review approved | Mã đã qua review; nghiệm thu thực tế còn chờ |
| D6–D7 | Task8 checkpoint mã `20093d3`:390unit/2skip,24native,20mock,data15,graph/dry-run10/UI; clone riêng tái lập code+graph | Hai soak/nghe12mẫu/rollback có tiếng/2demo/Quỳnh runbook chưa thực hiện | Bàn giao kỹ thuật đã qua review; nghiệm thu thực tế còn chờ |

## Phần được để lại theo yêu cầu Toản

- Gói nguồn/CSV graph/alias/policy dictionary tuần9 đã rà của Quỳnh.
- Bộ K9/L9/đáp án evidence cuối, chấm nội dung/âm thanh/luồng và chữ ký Quỳnh.
- Trước khi nhận các đầu vào đó, Toản chỉ xây genericbackend và test fixtures
  gắn nhãn, không tạo sản phẩm thay Quỳnh rồi ghi là đã được Quỳnh xác nhận.

## Điều kiện môi trường đã kiểm khi bắt đầu

Tool environment chưa có GEMINI_API_KEY/LLM_API_KEY, VIETTEL_TTS_TOKEN hay
COMMENT_API_TOKEN; localhost8010 chưa có server nghe. Chỉ kiểm sự hiện diện,
không đọc khóa hoặc sao chép .env từ nơi khác. Bài thật/âm thanh cần vận
hành trên cấu hình riêng sau khi mã được kiểm, không thể suy từ unit test.

Chi tiết thực hiện trong kế hoạch Toản và các report từng mốc. Mỗi cổng
phải ghi riêng implementation_tests và live_human_acceptance; blocked
không được đánh dấu thành pass để chuyển tên ngày.

## Phạm vi chọn phiên LIVE

G1 chỉ kiểm khả năng nhận bình luận thật: không bắt buộc phiên bán hàng.
Nên có người phối hợp gửi và đối chiếu ít nhất5 bình luận trong khoảng10phút.
Kiểm thử trả lời sản phẩm đầu-cuối về sau dùng câu hỏi khớp catalog/policy
của đồ án; không suy dữ liệu kho hàng của một chủ live khác.

## Quan sát nguồn thật đã lưu

- Lượt600giây:9 bình luận/9 ID;6 có thời điểm trước kết nối,3 sau kết nối.
- Lượt reconnect120giây:6 ID trùng trước đó, nội dung/payload chuẩn hóa giữ nguyên; registry nhận duplicate. Không POST vào queue/không audio.
- Người vận hành chưa thể phối hợp5 câu lúc này; theo yêu cầu tiếp tục mã trước. G1 vẫn chờ đối chiếu, không chốt từ số lượng capture.
- Tóm tắt công khai và hash dưới reports/week9/d1-source-20261206-*; bản gốc riêng tư không đưa lên Git.

## Bàn giao kỹ thuật 06/12/2026

[Bàn giao tuần10](week10_handoff.md), [manifest checkpoint](../reports/week9/freeze_manifest.md)
và [evidence index](../reports/week9/evidence_index.md) ghi mã/dirty/hash/lệnh thật.
390 là checkpoint Task8 lịch sử (388pass +2skip). [Mốc sau review](../reports/week9/post-review-20261206/README.md) tại `da78e3d` có396lượt (394pass +2skip),25native. Không đổi log/hash/checkpoint cũ.
Clone riêng chỉ chứng minh tái lập code, chưa nghe hay khôi phục nguồn thật.
Task8 review và scoped re-review cuối đã chấp thuận. Cả 2 Important/3 Minor đã sửa trong `da78e3d`, được rà tại `e7d7066`; không còn lỗi chặn push nhánh kỹ thuật. Xem [kết luận review](../reports/week9/review_resolution_20261206.md). Warning hygiene để lại rõ theo triage; chưa chốt LIVE freeze. G1/G4/Quỳnh/K9L9/audio/soak/timing/demo vẫn chờ như trên. Gói Product ID tương lai có dấu `:` cần xử lý và kiểm thử trước khi tích hợp.
