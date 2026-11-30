# Đo thời gian từng lượt hỏi trong tuần 6

Đã thêm log trên nhánh `feature/week6-integration`. Đây là bước đo,
chưa phải thay đổi tối ưu hoặc bằng chứng giảm độ trễ.

## 1. Khởi động lại server để nạp mã mới

Trong terminal đang chạy `python app.py`, nhấn `Ctrl+C`, sau đó:

```bash
cd ~/projects/ai-livestream-sales-agent
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
python app.py \
  --transport webrtc \
  --model wav2lip \
  --avatar_id wav2lip256_avatar1 \
  --tts edgetts \
  --REF_FILE vi-VN-HoaiMyNeural
```

## 2. Theo dõi log ở terminal thứ hai

```bash
tail -n 0 -f /home/thaitoan/projects/ai-livestream-sales-agent/livetalking.log | rg --line-buffered 'latency request_id='
```

Lệnh này chỉ xem log. Nhập câu hỏi trong giao diện web, không nhập vào
terminal này. Nhấn `Ctrl+C` trong terminal thứ hai chỉ dừng xem log.

## 3. Thử một Echo và một Chat LLM

Mở `http://localhost:8010`, kết nối lại avatar. Chọn **Echo**, gửi:

```text
Chuột Logitech M220 giá hai trăm chín mươi chín nghìn đồng, hiện còn hàng.
```

Chờ avatar nói xong. Chọn **Chat LLM**, gửi:

```text
Chuột Logitech M220 có giá bao nhiêu?
```

Ghi khoảng thời gian thực sự nghe tiếng đầu tiên nếu có thể, cùng việc
nghe đủ câu hay không. Lưu log hai lượt để đối chiếu, không thay số liệu
nền trước khi có kết quả mới. Khi thử nhiều lượt liên tiếp, có thể lấy
`data.request_id` từ phản hồi `/human` trong DevTools để ghép đúng lượt.

## Đọc số đo

Mỗi lượt có một `request_id` riêng. Các dòng cùng ID thuộc cùng lượt hỏi.
`elapsed` là số giây từ lúc server bắt đầu xử lý HTTP request `/human`;
không bao gồm thời gian từ nút Send tới server. `duration`, khi xuất hiện,
là thời gian riêng của công đoạn.

| stage | Ý nghĩa |
|---|---|
| request_received | Đã đọc request và tìm được phiên avatar. Mốc gốc của elapsed được lấy khi handler bắt đầu, trước đọc JSON. |
| agent_start | Worker bắt đầu gọi agent; Echo không có mốc này. |
| agent_done | Agent trả kết quả; duration gồm toàn bộ `answer_question()`, không riêng Gemini. Đọc thêm dòng `Sales agent status` để biết kết quả thành công hay lỗi. |
| tts_queued | Văn bản được đưa vào hàng đợi TTS. |
| tts_start | Worker TTS bắt đầu tổng hợp; chênh lệch so với tts_queued cho biết thời gian chờ hàng đợi. |
| tts_done | Đã nhận dữ liệu âm thanh; duration là thời gian tổng hợp/tải. |
| tts_partial | Tổng hợp lỗi sau khi đã nhận một phần dữ liệu; vẫn giữ cách xử lý âm thanh cũ, nhưng không tính đây là lượt TTS hoàn tất bình thường. |
| audio_ready | Đã giải mã và đổi tần số lấy mẫu; duration là thời gian bước này. |
| first_audio_enqueued | Đã chuyển frame PCM đầu tiên sang pipeline avatar/ASR. |
| server_audio_start | WebRTC đã lấy frame có nhãn start để gửi; chênh lệch từ first_audio_enqueued phản ánh phần chờ/xử lý tiếp trong pipeline server. |
| agent_error / tts_error / tts_no_audio | Lượt gặp lỗi tương ứng. Giữ dòng lỗi khi tổng hợp kết quả, không gộp thành lượt thành công. |

`tts_done` chỉ cho biết luồng tải đã hoàn tất và có dữ liệu, chưa xác nhận
nghe được đủ câu. Nếu có `tts_error` và `tts_partial`, phải ghi riêng lượt
lỗi dù avatar có thể phát được một phần âm thanh.

**server_audio_start không phải thời điểm nghe được tiếng trên trình duyệt.**
Phần mạng, bộ đệm WebRTC, giải mã/phát ở client và thiết bị âm thanh còn
nằm sau mốc này. Mốc start cũng đánh dấu đầu đoạn audio, không bảo đảm
sample đầu tiên đã là tiếng nói có thể nghe được.

Lượt bị ngắt hoặc không tạo được frame có thể không có mốc cuối. Những
luồng gọi trực tiếp agent hoặc TTS không đi qua `/human` sẽ tiếp tục hoạt
động như trước nhưng không có log timing nếu không truyền ngữ cảnh đo.

## Kiểm tra tự động

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
git diff --check
```

Các kiểm tra dùng LLM/TTS giả lập và WAV cục bộ, không xác nhận độ trễ của
dịch vụ thật hoặc tiếng nghe trên trình duyệt. Chỉ kết luận cải thiện sau
khi chạy lại trên LiveTalking với cùng câu hỏi và điều kiện đo.
