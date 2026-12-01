# Kiểm tra lại ngày 01/12/2026

Bản được kiểm tra: `feature/week6-integration`, commit `7754274`.

- Fetch origin: nhánh Quỳnh `feature/product-agent` ở `84b3218`; cả `3eda6c9` và `84b3218` là tổ tiên của bản tích hợp. Chưa có nhánh tuần 5–6 tích hợp trên remote khi kiểm tra.
- `unit-tests.txt`: 48/48 test đạt, exit 0. API LLM/TTS được thay bằng thành phần giả lập trong các ca liên quan.
- `mock-results.csv`, `mock-benchmark.txt`: 20/20 câu mock đạt, exit 0; không gọi Gemini thật.
- `data-audit.json`: catalog 15 sản phẩm, 13 còn hàng, SP003/SP012 hết hàng, 20 câu hỏi, 7 bình luận/6 khóa, khớp hash bàn giao.
- `environment-check.txt`: GPU/CUDA hoạt động, model và avatar mẫu có sẵn; chưa chứng minh WebRTC/avatar đang chạy.
- `week7-draft-unit-tests.txt`: 32/32 test trên bản xuất tạm của WIP `92a9b87` (nền cũ), khóa API giả; không phải test bản đã tích hợp tuần 7.
- `manual-acceptance-template.csv`: 39 ca chưa chạy; mọi quan sát âm thanh và thời gian còn trống. Sao chép vào thư mục lần thử trước khi điền.

Chưa gọi Gemini/Edge TTS thật, chưa restart server hoặc kiểm thử âm thanh trình duyệt trong lượt rà soát này. Mã tuần 7 chưa sửa/ghép. Xem hướng dẫn và kết luận ở `docs/huong_dan_test_lai_tuan_1_den_7.md`, `docs/week7_readiness_review.md`.
