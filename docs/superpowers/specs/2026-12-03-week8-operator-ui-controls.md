# Tuần 8 — trang vận hành LAN và điều khiển hàng đợi

## Ý định và phạm vi

Toản đã yêu cầu tiếp tục tuần 8 ngày 03/12/2026 sau khi xác nhận nghe đủ bộ mười câu, avatar trên điện thoại nhận đủ câu trả lời qua LAN và đã chọn giọng Lê Yến. Chỉ triển khai N8–N10: thiết bị thứ hai nhập SID hiện hoạt, gửi bình luận mô phỏng, xem trạng thái/hàng đợi/câu trả lời và điều khiển nhận/xử lý, hủy mục chờ, dừng lượt đang nói. Giữ nguyên nguồn dữ liệu, answer_question, avatar/khẩu hình, provider/giọng hiện tại.

N11–N14 vẫn là công việc sau: bộ 30 ca cần khóa nội dung, nghe thủ công, soak 20–30 phút và quay lui trên bản ứng viên. Phần N8–N10 không được tuyên bố nghiệm thu các mục ấy.

## Các cách đã cân nhắc

1. Dùng CLI trên máy tính và yêu cầu điện thoại chỉ mở media: không tạo luồng nhập bình luận độc lập trên thiết bị thứ hai.
2. Trang `comments.html` cùng các route hiện hữu/route mới: được chọn theo yêu cầu N8–N10, hỗ trợ trình duyệt điện thoại mà không tạo collector social.
3. Trang tự tìm SID hoặc lưu token lâu trong trình duyệt: loại bỏ vì dễ ghép nhầm phiên/lộ quyền và có thể dựa nhầm route admin không xác thực.

## Hợp đồng vận hành

- `GET /api/comment-queue?sessionid=...` và `POST /api/comment-controls` dùng cùng `_comment_access_error` với POST/GET bình luận tuần 7. Thiếu token chỉ chấp nhận loopback; LAN cần `COMMENT_API_TOKEN`. Token nằm trong password input và JavaScript của trang hiện tại, không URL/log/localStorage/sessionStorage. Mạng LAN HTTP là môi trường thử tin cậy, không mã hóa token trên dây; không mở Internet.
- Người gửi nhập SID đang hoạt động. Trang chỉ gửi `source=simulated`, giữ trường canonical tuần 7, đánh dấu **MÔ PHỎNG** và tạo `comment_id` riêng mỗi lần gửi. Không gửi qua `/human` Chat/Echo.
- Hàng chờ có tối đa 10 mục ngoài mục đang chạy; một processor tuần tự mỗi SID. Queue snapshot giới hạn 20 bản ghi gần nhất, không xuất object nội bộ/exception thô.
- Điều khiển: `pause_intake`, `resume_intake`, `pause_processing`, `resume_processing`, `cancel_waiting` đúng `request_id`, `stop_speaking` đúng `request_id`. Các thao tác idempotent phù hợp; SID/request sai trả lỗi rõ. Dừng lời bật cờ hủy trước, processor hiện tại phải kết thúc và flush thành công trước khi worker nhận lượt tiếp. Flush lỗi/processor treo giữ hàng đợi bị chặn; không tạo worker phụ.
- Trạng thái server `completed` chỉ là audio-end callback server. UI ghi riêng “chưa quan sát âm thanh”; không tuyên bố người nghe đã nghe.
- Câu trả lời và comment hiển thị dưới dạng text, không diễn giải HTML.

## Điều kiện đầu vào và giới hạn

Tuần 7 đã có API mô phỏng/auth/FIFO/dedupe và người dùng đã xác nhận nghe thử thật; kiểm thử trực tiếp từ điện thoại vào API sẽ được hoàn thành ở N8. Người dùng phải cấu hình token trên server và nhập token qua thiết bị thử. Không thay đổi `config.yaml`, TTS/REF_FILE, transport, avatar assets, API cũ hoặc agent schema. Quỳnh chưa được ghi nhận xác nhận bộ 30 ca, lịch N8–N14 hay nghe/đánh giá UI; những phần đó vẫn cần nghiệm thu người thật.
