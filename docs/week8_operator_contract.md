# Hợp đồng vận hành tuần 8 (dự thảo được phê duyệt để triển khai)

Ngày 03/12/2026. Phạm vi N8–N10. Nguồn gửi từ trang vận hành là `simulated`; không phải collector Facebook/TikTok.

## API

- `POST /api/comments` giữ nguyên hợp đồng sáu chuỗi tuần 7.
- `GET /api/comments/{request_id}?sessionid=SID` giữ nguyên trạng thái giới hạn.
- `GET /api/comment-queue?sessionid=SID` trả `code=0`, `data.sessionid`, `data.intake_paused`, `data.processing_paused`, `data.blocked`, `data.cleanup_error`, `data.active`, `data.waiting` theo FIFO, `data.recent` tối đa 20 và `data.queue_limit`.
- `POST /api/comment-controls` xác thực trước đọc JSON, body tối đa 8192 byte, chỉ nhận đúng một trong hai schema `{sessionid, action}` hoặc `{sessionid, action, request_id}`. Các action không nhắm request không được kèm `request_id`; `cancel_waiting`/`stop_speaking` bắt buộc mã lượt.
- Mọi endpoint dùng `_comment_access_error`: loopback-only nếu chưa cấu hình `COMMENT_API_TOKEN`; Bearer token chính xác nếu có cấu hình. CORS không thay xác thực.

## Action

`pause_intake`, `resume_intake`, `pause_processing`, `resume_processing`, `cancel_waiting`, `stop_speaking`.

- Intake pause từ chối ID mới với HTTP 409 và `data.status=paused`; duplicate đã có giữ nguyên phản hồi `duplicate` cùng request ID.
- Processing pause chờ lượt active kết thúc tự nhiên và ngăn dequeue mục tiếp theo. Lượt chờ vẫn tính trong giới hạn 10.
- Cancel chỉ chuyển đúng mục `waiting` sang `cancelled`, loại mục khỏi cấu trúc chờ để giải phóng slot ngay. Lặp lại trên cùng mục đã hủy là không có tác dụng phụ. Mục đang chạy trả xung đột.
- Stop chỉ đặt cờ hủy cho active request đúng SID/request ID. Queue worker sở hữu flush và phục hồi; không cho chạy mục tiếp theo trước khi processor trả về và audio được dọn. Flush/processor cleanup lỗi giữ hàng đợi blocked.

## Trường UI

Queue records hiển thị request/comment ID, trạng thái, câu hỏi, câu trả lời đã chuyển TTS, product IDs, lỗi chung và thời điểm public phù hợp. Không trả token/callback/Event/avatar/raw traceback. Nội dung do người dùng/model tạo được render như text.

`completed` biểu thị callback audio-end phía server; phiếu nghe và audio status vẫn độc lập. Không tuyên bố tiếng đã tới loa nếu chưa được nghe.
