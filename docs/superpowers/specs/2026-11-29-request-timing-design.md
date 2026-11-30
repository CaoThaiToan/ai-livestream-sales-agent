# Theo dõi thời gian từng lượt hỏi tuần 6

Mục tiêu đã thống nhất trong cuộc trao đổi: xác định khoảng chờ từ nhận
câu hỏi qua agent, TTS đến âm thanh phía server; thời gian nghe thực tế
do Toản ghi riêng. Sáu lượt nền đã có trong `reports/week6/latency.csv`.

## Cách thực hiện

Đo toàn bộ bằng đồng hồ monotonic trong cùng tiến trình. `/human` tạo
UUID riêng cho mỗi request hợp lệ và mang ngữ cảnh đo trong metadata nội
bộ qua agent, hàng đợi TTS và frame âm thanh. Log dùng `latency`,
`request_id`, `stage`, `elapsed` (tính từ nhận request), và `duration`
khi có số đo riêng cho một công đoạn. Không ghi câu hỏi, API key hay token
trong các dòng log mới. Không nhận ngữ cảnh đo từ payload của người dùng.

Các mốc: `request_received`, `agent_start`, `agent_done`, `tts_queued`,
`tts_start`, `tts_done`, `audio_ready`, `first_audio_enqueued`,
`server_audio_start`. Ghi `agent_error`, `tts_error` hoặc `tts_no_audio`
khi công đoạn tương ứng thất bại. Echo bỏ qua mốc agent.
Nếu service trả `status=error`, ghi `agent_error` dù không ném exception.
Nếu TTS nhận dữ liệu một phần rồi gặp lỗi, ghi `tts_partial` thay vì
`tts_done` nhưng giữ cách phát phần audio có sẵn như mã hiện tại; việc
enqueue frame chỉ chứng minh đã chuyển frame, không xác nhận đủ câu.

Không đổi hợp đồng `answer_question()` hoặc nội dung câu trả lời.
Metadata cũ, cấu hình giọng, các luồng không có trace vẫn hoạt động.
`/human` thêm `data.request_id` vào phản hồi thành công cho Echo/Chat để
đối chiếu, vẫn giữ `code`/`msg`. Trước khi phát thông báo ra client, bỏ
ngữ cảnh monotonic nội bộ và chỉ giữ `request_id` công khai.

`server_audio_start` đo lúc WebRTC lấy frame âm thanh có nhãn bắt đầu,
không phải tiếng nghe được trên trình duyệt. Chưa thay đổi UI hoặc tối ưu
TTS trong bước này. Việc ngắt vẫn dùng hành vi cũ; request bị ngắt có thể
không có mốc cuối.

## Lựa chọn

Đo bằng đồng hồ thủ công đã cho khoảng 10–20 giây nhưng chưa tách phần
chờ. Chọn bổ sung log ở các ranh giới sẵn có, không thêm dịch vụ theo dõi
hay cơ chế đo tiếng trình duyệt vì chưa cần cho bước xác định khoảng chờ
phía server. Tiếp tục tại `feature/week6-integration` để bạn chạy thử từ
thư mục hiện tại; giữ các kết quả đo chưa commit.

## Kiểm tra

Chạy bằng unittest với LLM/TTS bên ngoài giả lập, audio WAV cục bộ và
WebRTC audio track không mở kết nối mạng. Xác nhận UUID riêng từng lượt,
đúng chuỗi mốc, giữ metadata, không thay nội dung audio/văn bản, lỗi TTS
không tạo mốc phát thành công, trace không rò ra thông báo client, và
luồng gọi trực tiếp cũ vẫn chạy. Không tự gọi API, không tự restart server,
commit hoặc push trong bước này.
