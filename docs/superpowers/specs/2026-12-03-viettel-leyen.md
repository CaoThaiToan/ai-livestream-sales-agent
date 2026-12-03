# Giọng Lê Yến qua Viettel AI

Người dùng đã nghe demo, chọn Lê Yến nữ miền Nam, ưu tiên miễn phí và xác nhận đã có token để thử trong avatar. Phạm vi này là tích hợp TTS cho lựa chọn đó, chưa triển khai giao diện hay điều khiển tuần 8.

## Cách thực hiện

- Thêm plugin `vietteltts`, dùng `--REF_FILE hn-leyen`, tốc độ 1.0.
- Đọc `VIETTEL_TTS_TOKEN` từ môi trường tiến trình; không đọc/in token của người dùng trong quá trình phát triển, không ghi vào mã, URL, log hoặc báo cáo.
- POST HTTPS cố định `https://viettelai.vn/tts/speech_synthesis`, JSON gồm text, token, voice, speed=1.0, tts_return_option=2 (WAV), without_filter=false theo ví dụ tài liệu. Không tự retry hoặc theo redirect để tránh tiêu quota và chuyển tiếp token.
- Tải WAV hoàn chỉnh với timeout và giới hạn kích thước, kiểm tra dữ liệu trước phát, chuyển mono/16 kHz float32 cho Wav2Lip. Đây là tổng hợp cả câu, chưa hứa streaming hoặc độ trễ thời gian thực.
- Giữ metadata `_comment_request_id`, `_cancel_event`, callbacks và end đúng lượt, giữ âm cuối ngắn. Kiểm tra hủy trước khi gọi dịch vụ, sau khi nhận dữ liệu và mỗi frame; lỗi không được giả phát end thành công.
- Không tự khởi động lại server hiện tại. Lệnh thử chọn provider rõ ràng; cấu hình Edge mặc định và `.env` dùng chung giữ nguyên.

## Lựa chọn đã cân nhắc

1. Đổi REF_FILE của Edge: không phù hợp vì Lê Yến là mã của Viettel.
2. Plugin Viettel riêng: được chọn theo giọng người dùng đã nghe; tái sử dụng BaseTTS và vòng đời tuần 7.
3. Thêm proxy hoặc server TTS khác: chưa cần cho lần thử một giọng.

## Kiểm chứng

Test offline cho payload HTTPS, token, giới hạn/timeout/redirect, WAV hỏng/rỗng/cắt/ngắn/stereo/resample, lỗi và hủy theo request. Script thử một câu dùng chính client/decoder, nhập token kín nếu môi trường chưa có, không tự retry; báo cáo không chứa token và không coi nhận WAV là đã nghe trên avatar. Runtime thật chỉ do người dùng chạy sau khi nhập token trên máy.

Nguồn đã đọc ngày 03/12/2026: https://viettelai.vn/tts/voices (Lê Yến: hn-leyen, Nữ miền Nam); https://viettelai.vn/tai-lieu và endpoint công khai cấp nội dung tài liệu https://viettelai.vn/_backend/api/document/list-all-parent-and-api?query= . Gói thử tài khoản mới: 50.000 ký tự trong một tháng theo tài liệu; quota thực tế và quyền dùng giọng phải kiểm tra trên tài khoản.
