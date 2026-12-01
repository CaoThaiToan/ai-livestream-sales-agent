# Hướng dẫn nghiệm thu tuần 7

Ngày soạn: 01/12/2026. Dùng nhánh `feature/week7-comments` tại `~/projects/ai-livestream-sales-agent-week7`. Bản tuần 5–6 đã đẩy GitHub vẫn nằm ở thư mục dự án cũ; không chạy nhầm server của hai bản trên cùng cổng.

Luồng thử: bình luận mô phỏng → HTTP → hàng đợi theo phiên → agent/Gemini → Edge TTS → Wav2Lip → WebRTC. Không nhập lại câu hỏi vào ô Chat LLM để thay cho việc thử API. `platform=facebook` trong fixture là nhãn dữ liệu mô phỏng, chưa phải nguồn Facebook thật.

## 1. Kiểm thử cục bộ trước

```bash
cd ~/projects/ai-livestream-sales-agent-week7
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
source .venv/bin/activate
python -m unittest discover -s tests -p 'test_*.py' -v
python tests/run_tests.py --mock --output reports/week7/mock-results-local.csv
python scripts/replay_comments.py --session-id dry-run-only --dry-run
python scripts/replay_comments.py --session-id dry-run-only --input tests/fixtures/comments_week7_10.json --dry-run
```

`.venv` riêng đã được tạo tại thư mục tuần 7 trên máy hiện tại, dùng lại các thư viện GPU của `livetalking` nhưng ghim `edge-tts==7.4.2`. Môi trường tuần 5–6 vẫn giữ nguyên. Trên máy/checkout mới, trước dòng `source .venv/bin/activate`, tạo một lần bằng `python -m venv --system-site-packages .venv` rồi `.venv/bin/python -m pip install -r requirements-week7.txt`.

Mock không sử dụng Gemini/TTS thật và không chứng minh người nghe nghe được. Nếu có test lỗi, giữ log, chưa chạy nghiệm thu hàng loạt. Các số test chính thức của bản bàn giao nằm trong `reports/week7/verification-summary.json`. Bản thư viện mới cải thiện phát hiện lỗi và retry hữu hạn; không bảo đảm dịch vụ ngoài luôn trả audio, và lần thử có lỗi phải được giữ lại.

## 2. Khởi động và mở phiên avatar

Giữ `.env` hiện có; không in hoặc gửi khóa API. Terminal 1, sau khi kích hoạt môi trường:

```bash
python app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 --tts edgetts --REF_FILE en-US-EmmaMultilingualNeural --listenport 8010
```

Lệnh này lặp lại **giọng thử thay thế Emma Multilingual** đã vượt qua bài chạy kỹ thuật 10 phút/10 câu. Giọng Hoài My dự kiến trước đó vẫn lỗi ở các câu dài đã thử; nếu muốn thử lại, đổi riêng tham số thành `--REF_FILE vi-VN-HoaiMyNeural`, tạo lần chạy mới và giữ kết quả lỗi cũ. Không có cơ chế tự đổi giọng; Quỳnh cần nghe tiếng Việt và chấp nhận giọng trước khi chốt. `config.yaml` hiện có được giữ nguyên.

Mở `http://127.0.0.1:8010/webrtcapi.html`, bấm **Start**, cho phép phát tiếng, bật loa/tai nghe. Giữ trang mở trong suốt lần thử. Trong Developer Tools → Network → phản hồi POST `/offer`, sao chép `sessionid`. Riêng trang `webrtcapi.html` cũng có thể đọc bằng Console:

```javascript
document.getElementById('sessionid').value
```

Giá trị `0` trước khi kết nối không phải SID hợp lệ cho phiên WebRTC mới. Mỗi lần kết nối lại phải lấy SID hiện tại. API bình luận chỉ nhận các transport dùng WebRTC (`webrtc`/`rtcpush`); chưa nghiệm thu đường VirtualCam/RTMP cho việc hủy audio.

Trong giai đoạn thử bình luận, không khởi chạy Chat/Echo/upload/custom audio thủ công đồng thời. Server từ chối khi luồng còn lại đang giữ avatar. Nếu chế độ custom audio không có mốc kết thúc theo lượt, hãy kết nối lại avatar trước khi chuyển sang bình luận.

## 3. Một bình luận và kiểm tra kết quả cuối

Terminal 2 cũng kích hoạt `livetalking`, chuyển vào thư mục tuần 7 rồi chạy `source .venv/bin/activate`, đặt đúng SID:

```bash
cd ~/projects/ai-livestream-sales-agent-week7
SID='DAN_SESSIONID_DANG_KET_NOI'
export SID
python - <<'PY'
import json, os, urllib.request
event = json.load(open('data/mock_comments.json', encoding='utf-8'))[0]
payload = {'sessionid': os.environ['SID'], 'event': event}
request = urllib.request.Request('http://127.0.0.1:8010/api/comments',
    data=json.dumps(payload, ensure_ascii=False).encode(),
    headers={'Content-Type': 'application/json'}, method='POST')
with urllib.request.urlopen(request, timeout=10) as response:
    print(response.status, response.read().decode())
PY
```

Kỳ vọng: HTTP 202 và `data.request_id`. Sao chép mã đó vào lệnh sau, lặp lại đến trạng thái cuối:

```bash
RID='DAN_REQUEST_ID_VUA_NHAN'
curl --get --data-urlencode "sessionid=$SID" "http://127.0.0.1:8010/api/comments/$RID"
```

`waiting` → `processing` → `enqueued` → `completed` là tiến trình phía server, có thể không quan sát được mọi trạng thái ngắn. `completed` nghĩa server nhận audio-end đúng mã lượt; phải ghi riêng việc người nghe nghe đủ câu. `failed`/`cancelled` là kết quả lỗi/hủy, không phải thành công. Ví dụ lỗi thật đã quan sát: Gemini thành công nhưng Edge trả `NoAudioReceived`; HTTP tiếp nhận 202 không đủ để kết luận có tiếng.

## 4. Fixture Quỳnh, chống trùng và FIFO

```bash
python scripts/replay_comments.py --base-url http://127.0.0.1:8010 --session-id "$SID" --interval 1 --output reports/week7/replay-quynh-local.json
```

Fixture gốc có **7 sự kiện, 6 comment ID duy nhất**. Nếu bước 3 đã dùng cùng SID, dòng ID đầu tiên cũng là duplicate; các lần gửi lại không tạo lời nói mới. Để đo một lượt sạch, kết nối lại avatar trước khi chạy. Trên phiên sạch, kỳ vọng 6 `accepted`, 1 `duplicate`, cùng ID trùng phải có cùng request ID.

Đối chiếu thứ tự lời đáp với 6 ID duy nhất; mỗi câu được nói một lần. Báo cáo replay chỉ xác nhận tiếp nhận HTTP, chưa đợi phát xong; dùng GET trạng thái và ghi nghe thực tế. Muốn gửi lại toàn bộ mà vẫn giữ bài kiểm tra chống trùng, tạo phiên mới; không đổi ID lén trong fixture.

## 5. Mười ca và demo khoảng 10 phút

Fixture `tests/fixtures/comments_week7_10.json` có 10 ca riêng: 6 ca Quỳnh, hai biên ngân sách 299 nghìn, hub Ugreen hết hàng và chính sách phí ship. Phiếu `reports/week7/manual-acceptance.csv` ghi tiêu chí và đang để `pending_manual`; sao chép thành file lần chạy mới trước khi điền.

Kết nối phiên sạch rồi chạy:

```bash
python scripts/replay_comments.py --base-url http://127.0.0.1:8010 --session-id "$SID" --input tests/fixtures/comments_week7_10.json --interval 60 --output reports/week7/replay-ten-cases-local.json
```

10 lần gửi cách 60 giây chiếm khoảng 9 phút từ câu đầu đến câu cuối; tiếp tục quay và theo dõi tới ít nhất phút thứ 10, đợi câu cuối kết thúc. Nếu lỗi dịch vụ hoặc im tiếng, ghi lỗi và dừng đánh giá, không điền đạt. Ghi câu trả lời nghe được, giá/tồn kho/chính sách, request ID, tiếng đủ/cắt/im lặng và clip. Gửi lại một ID trong cùng phiên để chứng minh duplicate không phát lời lần hai. Lượt chạy headless nếu có chỉ là bổ sung kỹ thuật; người nghe vẫn cần ký phiếu.

## 6. Gửi từ thiết bị thứ hai trong LAN

Mặc định API mới chỉ cho gọi từ loopback khi không cấu hình token. Để thử LAN, dừng server thử của chính bạn, đặt cùng token riêng trong hai terminal của hai máy bằng cách nhập kín:

```bash
read -rsp 'Comment API token: ' COMMENT_API_TOKEN
printf '\n'
export COMMENT_API_TOKEN
```

Khởi động lại server máy Toản bằng lệnh bước 2 trong terminal đã export token. Lấy SID mới. Máy thứ hai cần mã nguồn/script và cùng mạng tin cậy, rồi chạy:

```bash
python scripts/replay_comments.py --base-url http://IP_MAY_TOAN:8010 --session-id "$SID" --interval 1 --output replay-lan.json
```

CLI tự đọc `COMMENT_API_TOKEN`; token không nằm trong URL hoặc tham số lệnh. Khi cấu hình token, cả POST và GET trạng thái đều cần `Authorization: Bearer ...`; ví dụ một bình luận ở bước 3 áp dụng cho chế độ local chưa bật token. Để đọc trạng thái trong chế độ token, đặt `RID` và `SID` đúng rồi dùng:

```bash
export RID SID
python - <<'PY'
import json, os, urllib.parse, urllib.request
base = 'http://127.0.0.1:8010'  # máy thứ hai thay bằng IP máy Toản
query = urllib.parse.urlencode({'sessionid': os.environ['SID']})
request = urllib.request.Request(base + '/api/comments/' + os.environ['RID'] + '?' + query,
    headers={'Authorization': 'Bearer ' + os.environ['COMMENT_API_TOKEN']})
with urllib.request.urlopen(request, timeout=10) as response:
    print(response.status, response.read().decode())
PY
```

Dùng môi trường LAN tin cậy, không mở Internet; HTTP LAN chưa mã hóa token trên đường truyền. Ghi thiết bị, người gửi, người nghe, mã lượt và video. Không đưa token vào clip, ảnh hoặc Git.

## 7. Lỗi và cách phục hồi hiện tại

| Kết quả | Việc cần làm |
|---|---|
| 400 | Sửa trường/độ dài/timestamp, chỉ dùng source mô phỏng hợp lệ. |
| 401/403 | Kiểm tra token trên hai máy; không bỏ bảo vệ để thử LAN. |
| 404 | Kiểm tra SID và request ID thuộc phiên hiện tại. |
| 409 busy | Đợi luồng thủ công/hàng đợi kết thúc. Custom audio không có end theo lượt thì kết nối lại. |
| 409 unsupported | Chạy transport WebRTC đã nêu, không đánh dấu VirtualCam/RTMP là đã thử. |
| 429 full | Dừng gửi thêm, xem trạng thái; không tự đổi mã hoặc tự retry. |
| 503 unavailable | Kiểm tra server/phiên, kết nối lại sau khi dịch vụ sẵn sàng. |
| failed / speech processing failed | Xem log cùng request ID; kiểm tra riêng Gemini/TTS. Chỉ gửi lại có chủ đích sau chẩn đoán, bằng lượt mới được ghi nhận. |
| audio end timeout / processor treo | Không khởi tạo thêm worker liên tục. Server chặn nhận thêm khi lời gọi cũ chưa dừng; kết nối lại hoặc khởi động lại sau khi đã giữ log. |

Tạm dừng nhận/xử lý, hủy mục chờ và nút dừng lời cho người vận hành là phần **kế hoạch tuần 8**, chưa có UI điều khiển trong bản tuần 7 này. Trạng thái lỗi đã trả về không xóa lịch sử của lần thử. Giữ kết quả lỗi trước khi thử lại.
