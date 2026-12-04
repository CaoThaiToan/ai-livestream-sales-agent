# Manual actions — not run

Use an active avatar session and the week 7/8 contracts. Record actual request IDs, final states, evidence paths and errors in results.csv. Server completed does not prove audible playback. Observe audio separately. Arrange error injection with the operator; this tool installs no test hooks.

- [ ] F01: Gửi hai lần cùng một event (giữ nguyên source/live_id/comment_id).
  Expected: accepted -> duplicate. Chỉ một lượt xử lý và phát lời trong cùng phiên; lần 2 báo trùng, không phát lại.
- [ ] F02: Gửi hai event khác comment_id nhưng cùng câu hỏi.
  Expected: accepted x2. Được nhận cả hai nếu hàng đợi còn chỗ; hai lượt riêng, không nói chồng.
- [ ] F03: Gửi 5 câu khác comment_id liên tiếp.
  Expected: accepted x5 -> completed FIFO. Cả 5 mục đều có trạng thái cuối hợp lệ; phát theo thứ tự FIFO server nhận, không nói chồng.
- [ ] F04: Tạm dừng worker, làm đầy pending=L (đề xuất 10), gửi thêm lượt L+1.
  Expected: accepted xL -> rejected/full ở L+1. Từ chối rõ quá tải ở lượt L+1; không xóa âm thầm mục đã nhận trước đó.
- [ ] F05: Hủy một mục đang ở trạng thái waiting.
  Expected: cancelled. Mục cancelled không bị phát sau khi tiếp tục xử lý; các mục khác vẫn chạy bình thường.
- [ ] E01: Toản bật test hook mô phỏng một lần LLM lỗi.
  Expected: error. Trả trạng thái lỗi/lời dự phòng theo thiết kế; không ghi nhận thành tư vấn thành công.
- [ ] E02: Toản bật test hook mô phỏng một lượt TTS không có audio.
  Expected: tts_error / tts_no_audio. Hiện lỗi rõ ràng và giải phóng/timeout theo quy tắc để không kẹt hàng đợi; không completed giả.
- [ ] E03: Ngắt phiên avatar khi đang xử lý.
  Expected: session_disconnected / failed. Không báo phát đủ; có hướng dẫn tạo/kết nối lại phiên và xử lý mục dở dang.
- [ ] E04: Thử dừng/restart rồi gửi lại bình luận mới về M220 để kiểm tra khôi phục.
  Expected: stopped -> recovered. Mục cũ không tự phát lại ngoài ý muốn; nêu rõ phạm vi nhớ trùng qua restart, không hứa exactly-once.
