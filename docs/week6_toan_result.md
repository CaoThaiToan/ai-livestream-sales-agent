# Kết quả tuần 6 — Tích hợp và đo thời gian

Ngày cập nhật: 30/11/2026.

## Kết quả đã có

- Agent tra cứu danh mục/chính sách đã được nối với luồng LiveTalking, TTS và avatar.
- Mã đo thời gian dùng một `request_id` cho từng lượt và ghi các mốc request, agent, TTS, audio sẵn sàng, frame đầu và audio phía server.
- Kiểm thử tự động xác nhận việc truyền cùng `request_id`, ghi lỗi agent/TTS và không xem mốc server là bằng chứng trình duyệt đã phát tiếng.
- `reports/week6/latency.csv` giữ các số đo có sẵn, các khoảng ước lượng và những lượt chưa quan sát riêng biệt.

## Giới hạn cần ghi đúng

Kiểm thử tự động dùng thành phần giả lập và không chứng minh Gemini, Edge TTS hay trình duyệt hoạt động trong phiên mới. Một lượt Chat LLM có `server_audio_start` khoảng 7,243 giây; ước lượng nghe 4–6 giây trong ghi chú không khớp mốc này. Không kết luận đã đạt mục tiêu 4–6 giây. Một số lượt cũ chưa có số đo riêng từ lúc bấm gửi tới tiếng đầu tiên.

## Việc Toản cần làm để chốt kiểm thử thủ công

1. Khởi động lại LiveTalking theo `docs/week6_timing_guide.md` để nạp mã đo hiện tại; kết nối avatar qua `http://localhost:8010`.
2. Gửi một lượt Echo và một lượt Chat LLM theo câu hỏi trong hướng dẫn.
3. Với mỗi lượt, ghi `request_id`, thời gian từ bấm gửi tới lúc nghe thấy tiếng đầu tiên, câu trả lời thực tế, nghe đủ hay bị ngắt và lỗi nếu có.
4. Cập nhật `reports/week6/latency.csv`. Nếu chưa đo trực tiếp, để cột thời gian trống và ghi `not_observed`; không dùng `server_audio_start` thay cho thời gian nghe.
5. Giữ cả lượt lỗi trong báo cáo. Sau đó chạy bộ test và `git diff --check` trước khi lưu commit.

Tuần 6 được xem là hoàn thành phần **instrumentation và kiểm thử mã**. Phần đo tiếng đầu trên trình duyệt vẫn chờ ghi nhận trực tiếp của người thử.
