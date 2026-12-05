# Hướng dẫn vận hành bản tích hợp tuần 7–8

Áp dụng cho nhánh `feature/week8-operator`, sau khi đã gộp hai nhánh Quỳnh
`feature/quynh-week7-tests` (`ffcc0d4`) và
`feature/quynh-week8-evaluation` (`9bb79fe`).

Đây là bước hoàn thiện và nghiệm thu nền tuần 7–8 trước khi làm tiếp
collector TikTok thật và Knowledge Graph/RAG. Trang dưới đây gửi **MÔ PHỎNG**;
mục tiêu cuối vẫn theo [yêu cầu đã làm rõ](output_requirements_clarification.md).

## 1. Toản mở server và avatar

### Kiểm tra model/avatar trước khi khởi động

Git không mang theo model/avatar đã tải. Worktree tuần 8 mới có thể chỉ có
file giữ chỗ dù thư mục `models/` và `data/avatars/` tồn tại. Trên máy Toản,
model/avatar thật đang ở `~/projects/ai-livestream-sales-agent`; tuần 7 và
tuần 8 có thể cùng đọc bộ tài nguyên này qua liên kết, không cần tải lại.

Kiểm tra:

```bash
cd ~/projects/ai-livestream-sales-agent-week8
test -r models/wav2lip.pth && echo 'Model OK'
test -r data/avatars/wav2lip256_avatar1/coords.pkl && echo 'Avatar OK'
```

Nếu chưa có liên kết và bản gốc vẫn còn đầy đủ, tạo một lần (không ghi đè
đích có sẵn):

```bash
ln -s ~/projects/ai-livestream-sales-agent/models/wav2lip.pth models/wav2lip.pth
ln -s ~/projects/ai-livestream-sales-agent/data/avatars/wav2lip256_avatar1 data/avatars/wav2lip256_avatar1
```

Liên kết này chỉ dùng trên máy có bộ model/avatar gốc. Máy khác cần tải hoặc
chép tài nguyên theo hướng dẫn LiveTalking; không đưa model vào Git.

### Nhập token và mở server

Trong terminal trên máy Toản:

```bash
cd ~/projects/ai-livestream-sales-agent-week8
read -rsp 'Viettel TTS token: ' VIETTEL_TTS_TOKEN
printf '\n'
export VIETTEL_TTS_TOKEN
read -rsp 'Token API bình luận (chuỗi bí mật tự chọn): ' COMMENT_API_TOKEN
printf '\n'
export COMMENT_API_TOKEN
```

Token API bình luận là chuỗi bí mật tự chọn, khác token dịch vụ Viettel.
Quỳnh phải nhập đúng chuỗi này trên trang điện thoại. Không dán khóa vào
URL, Git, ảnh/video hoặc cuộc trò chuyện. LAN HTTP chưa mã hóa đường truyền;
chỉ dùng mạng tin cậy, không mở cổng ra Internet.

Cấu hình Gemini trong môi trường terminal này bằng cấu hình đang chạy được
của bạn (`LLM_PROVIDER=gemini`, `GEMINI_API_KEY` hoặc `LLM_API_KEY`, model/base
URL nếu đã tùy chỉnh). Nếu dùng `.env` riêng, giữ ngoài Git. Bản tuần 8 dùng
môi trường Python đã cài của tuần 7; không tự sao chép khóa từ thư mục khác.

```bash
../ai-livestream-sales-agent-week7/.venv/bin/python app.py \
  --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Mở `http://127.0.0.1:8010/webrtcapi.html`, bấm **Start**, bật loa và giữ
trang mở. Lấy SID mới trong phản hồi `/offer` hoặc Console của chính trang:

```javascript
document.getElementById('sessionid').value
```

SID `0` trước khi Start không phải phiên đã kết nối. Mỗi lần kết nối lại,
lấy SID mới. Không gửi thêm Chat/Echo/upload trong khi queue đang phục vụ.
Giữ avatar và giọng Lê Yến đã chọn; `config.yaml` mặc định vẫn là Edge,
nên cần giữ hai tham số `--tts vietteltts --REF_FILE hn-leyen` khi chạy.

## 2. Quỳnh kết nối từ điện thoại/máy thứ hai

1. Hai máy cùng LAN. Toản lấy IP bằng `hostname -I` và cung cấp IP thật.
2. Quỳnh mở `http://IP_LAN_TOAN:8010/comments.html` (thay IP thật).
   `localhost` trên điện thoại là điện thoại, không phải máy Toản.
3. Nhập **SID đang hoạt động** và **Token truy cập**, bấm **Kết nối SID**.
4. Gửi “M220 giá bao nhiêu?” bằng **Gửi mới · mô phỏng**.
5. Ghi mã lượt, câu trả lời/mã sản phẩm và nghe đủ trên máy Toản.
   `completed` chỉ là callback audio-end phía server, không thay phiếu nghe.

Nếu localhost được nhưng LAN không được, kiểm tra IP, Wi-Fi isolation,
firewall và chuyển tiếp Windows/WSL nếu có. Không tắt toàn bộ firewall.
401/403: kiểm tra token server/trang. 404: Start lại avatar và nhập SID mới.
Token chỉ giữ trong trang hiện tại, bị xóa khi rời trang/ngắt kết nối.

## 3. Hàng đợi, trùng và sáu điều khiển

- **Gửi mới** tạo comment ID mới. **Gửi lại cùng bình luận** giữ nguyên payload
  lần trước, kể cả khi đã sửa ô nhập; dùng để thử duplicate hoặc xác minh lần
  gửi mất mạng. Trang không tự gửi lại. Sau đổi SID/tải lại trang không còn
  payload cũ trong bộ nhớ.
- Gửi năm câu liên tiếp, ghi thứ tự theo server nhận, nghe không chồng.
  Trang cập nhật mỗi 2 giây khi đang hiển thị; có tối đa 10 mục chờ và
  một lượt đang chạy, lịch sử hiển thị tối đa 20.
- **Tạm ngừng nhận / Tiếp tục nhận**: ID mới bị từ chối khi pause, ID trùng
  vẫn trả duplicate. **Tạm ngừng xử lý / Tiếp tục xử lý**: lượt hiện tại kết
  thúc, các mục chờ chưa bắt đầu. Có thể gửi tiếp cho tới giới hạn hàng chờ.
- **Hủy mục chờ này** nhắm đúng request ID. Sau resume, mục đó không được nói.
- **Dừng lượt đang nói này** yêu cầu hủy lượt active, chờ processor kết thúc
  và dọn audio trước lượt kế tiếp. Nếu cleanup lỗi, queue bị chặn; không bấm
  tiếp để ép phát. Ghi lỗi và tạo lại phiên avatar theo mục 5.

## 4. Bộ câu hỏi của Quỳnh và ghi kết quả

Lượt hướng dẫn tiếp ngày 05/12 sau các xác nhận của Toản:
[11 câu nội dung còn thiếu, đầy queue, lỗi/khôi phục và chạy dài](../reports/week8/manual-20261205-01/manual-guide.md).
Hồ sơ này ghi riêng xác nhận hội thoại với kết quả có mã lượt/log.

Chạy các kiểm tra không gọi dịch vụ trước:

```bash
../ai-livestream-sales-agent-week7/.venv/bin/python tests/week7/check_data.py
../ai-livestream-sales-agent-week7/.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
../ai-livestream-sales-agent-week7/.venv/bin/python scripts/replay_comments.py \
  --session-id validation-only --input tests/week7/comments_week7.json --dry-run
```

Tuần 7: đối chiếu đủ 10 câu trong `tests/week7/expected_answers.csv`; điền
`reports/week7/voice_results.csv` khi thực sự nghe. Ghi 6 ca HTTP vào
`input_results.csv`. Cùng câu chữ nhưng khác bộ câu hỏi/mã lượt không tự kế
thừa kết quả nghe của bộ khác. Bằng chứng nghe đã xác nhận trước đó vẫn giữ.

Tuần 8: tạo thư mục mới mỗi lượt, không ghi đè hồ sơ Quỳnh:

```bash
../ai-livestream-sales-agent-week7/.venv/bin/python scripts/prepare_week78_acceptance.py \
  --output-dir reports/week8/manual-01
```

Lần sau đổi `manual-01` thành tên mới. Công cụ chỉ chuẩn bị, không gọi mạng
và không tự chấm đạt. `comments.json` gồm 21 câu tư vấn/chống bịa; 9 ca F/E
là thao tác, phải làm theo `manual_actions.md`. Đọc đáp án tại
`tests/week8/acceptance_cases.csv` và ghi câu trả lời thực, request ID,
âm thanh, thời gian, lỗi, commit vào `results.csv` mới.

Lệnh tạo hồ sơ cần Git checkout để ghi đúng commit; chạy trong bản clone/
worktree, không chạy từ thư mục ZIP đã bỏ `.git`. Bản archive chỉ là bản sao
mã; muốn kiểm tra quay lui toàn bộ công cụ, dùng clone/checkout riêng.

Quỳnh có thể nhập từng câu trên trang, chờ nói hết rồi gửi câu kế. Nếu cần
dùng CLI cho 21 câu, token phải được export trong terminal CLI; chạy
`--dry-run` trước rồi mới chủ động bỏ cờ đó. Lệnh thật dùng quota LLM/TTS.
CLI chỉ gửi, không chờ nói xong; khoảng cách gửi cần đủ dài và phải quan sát
queue. Dừng nếu đầy/lỗi, không chạy lại hàng loạt để tạo kết quả đẹp.

```bash
../ai-livestream-sales-agent-week7/.venv/bin/python scripts/replay_comments.py \
  --session-id SID_THAT --input reports/week8/manual-01/comments.json --dry-run
```

Không đưa CSV 30 ca vào `tests/run_tests.py`: schema khác và F/E là hành vi,
không phải câu hỏi. Bộ mock 20 ca chỉ là kiểm tra hồi quy, không chấm Gemini.
Hash catalog Windows khác Linux do CRLF/LF; manifest mới ghi cả hai dạng.

## 5. Lỗi, phiên chạy dài và điều kiện chốt

Các test tự động mô phỏng lỗi agent/TTS bằng dependency giả; không có
endpoint công khai để bật lỗi trong server thật. E01/E02 tự động là bằng
chứng offline, chưa thay quan sát khôi phục có âm thanh. Nếu chưa tổ chức
được lượt lỗi trên cấu hình thử riêng, ghi ca thủ công `not_run`.

Nếu mất phiên/TTS mất tiếng/queue bị chặn: dừng gửi, ghi SID/request ID,
log và trạng thái; dừng lượt nếu còn điều khiển được. Đóng/kết nối lại avatar,
lấy SID mới, kết nối lại trang, gửi một câu mới để kiểm tra. Nếu phải restart
server, dừng bằng Ctrl+C và dùng lệnh mục 1 trong terminal còn biến môi
trường. Không tự replay các mục cũ. Chống trùng nằm trong bộ nhớ theo phiên,
không bảo đảm đúng một lần qua restart hoặc sau khi lịch sử đã bị loại bỏ.

Hai phiên N12/N13: 20–30 phút mỗi phiên, không gộp thành một lần; xen câu đơn
và đợt 5 câu, ghi queue/agent/TTS/server audio và thời điểm thực nghe riêng.
Giữ mọi lượt thất bại; sau sửa cuối cần phiên đạt trên bản ứng viên. Ghi
trong thư mục `soak-01`, `soak-02` mới. Restart giữa chừng là phiên lỗi.

N14 chỉ chốt sau 30 ca, LAN/âm thanh, điều khiển/phục hồi, chạy dài và thử
quay lui trên bản đã kiểm chứng. Xem [trạng thái chung](week78_integration_status.md).
