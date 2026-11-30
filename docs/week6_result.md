# Kết quả tuần 6 — bản tích hợp trước nghiệm thu cuối

Cập nhật 30/11/2026. Nhánh làm việc: `feature/week6-integration`.

## Nguồn mã đã kiểm tra trên GitHub

- Repo [CaoThaiToan/ai-livestream-sales-agent](https://github.com/CaoThaiToan/ai-livestream-sales-agent).
- Quỳnh, tài khoản `belldng`, nhánh `feature/product-agent`: [3eda6c9 — bộ chấm tuần 5](https://github.com/CaoThaiToan/ai-livestream-sales-agent/commit/3eda6c93cf60bfe1d89ec7643a77414837c24431), [84b3218 — chuẩn bị tích hợp tuần 6](https://github.com/CaoThaiToan/ai-livestream-sales-agent/commit/84b3218cf57c12f0df0e8617ecc0009a563e87c2).
- Toản: `24cafcd`, bộ lọc sản phẩm tuần 5, cùng phần đo thời gian tuần 6 đang làm dở trên máy.
- Mã tuần 7 được bảo toàn ở nhánh `wip/week7-before-week56-20261130`, commit `92a9b87`. Nhánh tuần 5–6 không chạy hàng đợi bình luận.

## Kết quả tích hợp và kiểm định

| Hạng mục | Kết quả | Minh chứng |
|---|---|---|
| Catalog, chính sách và bảng bàn giao | 15 mã SP duy nhất, 13 còn hàng, 2 hết hàng; 18 dòng bàn giao; DEMO giữ riêng | [handoff-audit.json](../reports/week6/handoff-audit.json) |
| Fixture bình luận | 7 sự kiện hợp schema, 6 khóa duy nhất, 1 sự kiện trùng có chủ đích | [mock_comments.json](../data/mock_comments.json) |
| Hợp đồng agent | Giữ 3 trường; chặn schema/status/ID sai và tách khóa theo provider | [integration_contract.md](integration_contract.md) |
| Kiểm thử mã cục bộ | 48/48 test đạt, exit code 0 | [integration-tests.txt](../reports/week6/integration-tests.txt) |
| Benchmark mock mới | 20/20 câu đạt theo tiêu chí đã tăng cường, exit code 0 | [CSV mới](../reports/week5/mock-results-integrated.csv), [log](../reports/week5/mock-benchmark-integrated.txt) |
| Biên dịch Python | Các file Python thay đổi biên dịch được bằng môi trường livetalking | Lệnh py_compile trong lượt kiểm tra 30/11 |
| Timing | request_id xuyên HTTP → agent → TTS → frame WebRTC; ghi riêng lỗi/partial audio | [hướng dẫn timing](week6_timing_guide.md), [số đo cũ](../reports/week6/latency.csv) |

Test tự động dùng API LLM/TTS giả lập, WAV cục bộ và callback. Các dòng lỗi schema trong log là kết quả dự kiến của ca kiểm tra lỗi, không phải lượt gọi Gemini thật. Lượt kiểm tra tích hợp này chưa gọi Gemini/Edge TTS thật hoặc xác nhận tiếng trên trình duyệt.

Các sửa đổi nội dung/bộ chấm được mô tả trong [báo cáo tuần 5 chung](week5_result.md). Việc tăng tiêu chí đã làm mock cũ trượt 7 câu; sau sửa mock dựa trên dữ liệu, bộ mới đạt 20/20. Không dùng tỷ lệ mock để kết luận độ chính xác Gemini hoặc tính ổn định khi phát âm thanh.

## Phân biệt bằng chứng cũ và kiểm thử âm thanh

Bốn dòng [smoke Quỳnh bàn giao](../reports/week6/agent-avatar-smoke.csv) có mode `mock`. Bản gốc có ghi đã nghe/đạt âm thanh nhưng chưa kèm thời điểm, request/session ID hoặc minh chứng phát tiếng để đối chiếu. Bản [CSV gốc](../reports/week6/quynh-agent-avatar-smoke-original.csv) được giữ nguyên; trong bản làm việc, cột âm thanh ghi `not_observed`. Đây là trạng thái kiểm chứng của đợt tích hợp, không phải kết luận rằng chế độ mock không thể chạy TTS thật.

Toản đã có các lượt thử lịch sử, được giữ trong [báo cáo Toản](week6_toan_result.md) và latency.csv. Một lượt Chat có server_audio_start khoảng 7,243 giây; ước lượng nghe 4–6 giây trong ghi chú không khớp mốc này. Không kết luận đạt mục tiêu 4–6 giây. Không sửa số đo cũ hoặc gán thời gian nghe cho các lượt chưa quan sát riêng.

[Báo cáo Quỳnh nguyên bản](week6_quynh_result.md) giữ để truy nguồn bàn giao, đọc trạng thái hiện hành trong tài liệu này.

## Trạng thái để chốt tuần 5–6

Phần ghép mã, dữ liệu, hợp đồng, bộ chấm, mock và đo thời gian đã sẵn sàng cho lượt nghiệm thu cuối. Còn cần chạy Gemini thật và đường tiếng avatar trên phiên tích hợp mới, ghi từng ca và xử lý ca trượt trước khi tuyên bố toàn bộ tuần 5–6 hoàn tất.

Dùng [hướng dẫn kiểm thử cuối](week56_final_check.md) và [phiếu 29 ca chưa điền](../reports/week6/final-acceptance.csv). Phiếu giữ `not_run`/`not_observed` và thời gian trống tới khi có quan sát trực tiếp.

Facebook còn bị chặn điều kiện tài khoản/đăng ký Meta theo lịch sử kiểm tra. Chưa xác nhận đọc bình luận thật, collector, chống trùng hay phát trả lời lên social. Theo kế hoạch 3 tuần cuối, tiếp tục nguồn giả lập từ máy khác và hàng đợi trong tuần 7 sau khi chốt nền tảng tuần 5–6. Agent hiện dùng tra cứu dữ liệu JSON/chính sách; chưa có Knowledge Graph/GraphRAG.
