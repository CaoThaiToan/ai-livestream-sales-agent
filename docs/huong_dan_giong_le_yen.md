# Thử giọng Lê Yến trên avatar

Giọng Lê Yến của Viettel AI có mã `hn-leyen`, nữ miền Nam, tốc độ 1.0. Plugin là `vietteltts`. Mỗi lời đáp được tổng hợp thành WAV hoàn chỉnh trước khi đưa vào avatar; thời gian chờ còn tùy mạng, độ dài câu và dịch vụ.

Theo [tài liệu Viettel AI](https://viettelai.vn/tai-lieu) được đối chiếu ngày 03/12/2026, gói thử tài khoản mới có **50.000 ký tự trong một tháng**. Kiểm tra quota và quyền dùng giọng trên tài khoản của bạn trước khi thử; đây không phải miễn phí vô hạn. Một batch sẽ tổng hợp nhiều lời đáp của agent, dài hơn các câu hỏi đầu vào. Danh sách giọng nằm tại [Viettel AI Voices](https://viettelai.vn/tts/voices).

## 1. Kiểm tra lệnh, chưa dùng token

```bash
cd ~/projects/ai-livestream-sales-agent-week7
.venv/bin/python scripts/probe_viettel_tts.py --help
.venv/bin/python scripts/probe_viettel_tts.py --dry-run
```

`dry_run` chỉ kiểm tra mẫu câu: không đọc token, không gọi mạng, không tạo WAV hoặc thư mục kết quả.

Chạy từ thư mục dự án như lệnh trên; logger sẵn có của dự án có thể mở `livetalking.log` trong thư mục đang đứng, kể cả khi xem help/dry-run.

## 2. Nhập kín token và thử đúng một câu

Trong terminal sẽ chạy probe và server, nhập token khi được hỏi. Nội dung gõ không hiện trên màn hình và không nằm trong lịch sử lệnh:

```bash
read -rsp 'Viettel TTS token: ' VIETTEL_TTS_TOKEN
printf '\n'
export VIETTEL_TTS_TOKEN
.venv/bin/python scripts/probe_viettel_tts.py --output-dir reports/viettel-tts
```

Giữ token ở môi trường terminal; không dán token vào tham số lệnh, mã nguồn, báo cáo, ảnh hay clip. Script cũng có thể hỏi kín bằng `getpass` khi biến môi trường chưa có, nhưng token nhập riêng cho probe sẽ không truyền sang server. Không cần sửa `.env` đang dùng.

Mẫu mặc định: “Xin chào, đây là giọng Lê Yến. Bạn nghe rõ không?”. Mỗi lần chạy thật chỉ gọi tổng hợp một lần, không tự retry. Có thể đổi mẫu bằng `--text 'Xin chào.'`; chỉ dùng nội dung công khai, tối đa 200 ký tự.

Khi thành công, script in đường dẫn thư mục mới dạng `reports/viettel-tts/<thời-gian-UTC>-<mã-riêng>/`, chứa `audio.wav` và `report.json`. Mỗi lần chạy có thư mục riêng, không ghi đè lần trước. JSON chỉ có giọng, số ký tự, thời gian tổng hợp, thời lượng WAV, số byte, trạng thái và mã lỗi an toàn; không lưu token, câu mẫu hay phản hồi thô của API. Mã như `http_401`/`http_403` giúp kiểm tra token hoặc quyền truy cập, `http_429` giúp kiểm tra hạn mức; vẫn cần đối chiếu tài khoản để biết nguyên nhân cụ thể. Lỗi khác được gom thành `probe_failed`; `output_failed` là lỗi ghi báo cáo.

`status: ok` xác nhận đã nhận, kiểm tra và lưu được WAV. Script không phát loa và chưa xác minh avatar có tiếng. Mở `audio.wav` bằng trình phát âm thanh, tự nghe đúng giọng và đủ cuối câu. Chỉ sang bước 3 khi bạn chấp nhận mẫu. Nếu lệnh trả lỗi hoặc mã thoát khác 0, giữ báo cáo lỗi, kiểm tra token/quota/kết nối/quyền ghi trước khi chủ động chạy lại; không coi đó là đã có giọng nghe được.

## 3. Bạn tự khởi động lại server thử

Trong terminal đang chạy server của bạn, nhấn `Ctrl+C` để dừng, rồi chạy lệnh dưới đây ở terminal đã export `VIETTEL_TTS_TOKEN`. Cổng thử là 8010; hãy dừng server cũ của bạn trước khi dùng lại cổng.

```bash
cd ~/projects/ai-livestream-sales-agent-week7
.venv/bin/python app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Mở `http://127.0.0.1:8010/webrtcapi.html`, bấm **Start**, cho phép phát âm thanh và bật loa/tai nghe. Giữ trang mở. Lấy **SID mới** từ phản hồi POST `/offer` trong Developer Tools → Network, hoặc chạy trong Console của trang:

```javascript
document.getElementById('sessionid').value
```

SID `0` trước khi kết nối chưa phải phiên mới. Mỗi lần kết nối lại phải lấy lại SID. Trong lúc thử bình luận, để avatar dành cho luồng bình luận; đợi các lượt Chat/Echo/upload/custom audio kết thúc trước.

## 4. Gửi một bình luận hỏi giá

Mở terminal thứ hai, đặt SID vừa lấy. Nếu server đang bật `COMMENT_API_TOKEN`, nhập kín và export biến đó trong terminal này theo [hướng dẫn tuần 7](huong_dan_test_tuan_7.md); mã bên dưới tự thêm header khi có biến. Đây là token bảo vệ API bình luận, khác token Viettel.

```bash
cd ~/projects/ai-livestream-sales-agent-week7
export SID='DAN_SID_MOI_DANG_KET_NOI'
.venv/bin/python - <<'PY'
from datetime import datetime, timezone
import json, os, urllib.request

headers = {'Content-Type': 'application/json'}
token = os.environ.get('COMMENT_API_TOKEN', '')
if token:
    headers['Authorization'] = 'Bearer ' + token
payload = {
    'sessionid': os.environ['SID'],
    'source': 'simulated', 'live_id': 'leyen-price-check',
    'comment_id': 'leyen-price-001',
    'text': 'Chuột Logitech M220 giá bao nhiêu?',
    'created_at': datetime.now(timezone.utc).isoformat(),
}
request = urllib.request.Request('http://127.0.0.1:8010/api/comments',
    data=json.dumps(payload, ensure_ascii=False).encode(),
    headers=headers, method='POST')
with urllib.request.urlopen(request, timeout=10) as response:
    result = json.load(response)
    print('HTTP:', response.status)
    print(json.dumps(result, ensure_ascii=False, indent=2))
PY
```

Kỳ vọng HTTP 202 và `data.request_id`. Sao chép request ID để đọc trạng thái; chạy lại lệnh GET này tới khi có kết quả cuối:

```bash
export RID='DAN_REQUEST_ID_VUA_NHAN'
.venv/bin/python - <<'PY'
import json, os, urllib.parse, urllib.request
headers = {}
token = os.environ.get('COMMENT_API_TOKEN', '')
if token:
    headers['Authorization'] = 'Bearer ' + token
query = urllib.parse.urlencode({'sessionid': os.environ['SID']})
request = urllib.request.Request(
    'http://127.0.0.1:8010/api/comments/' + os.environ['RID'] + '?' + query,
    headers=headers)
with urllib.request.urlopen(request, timeout=10) as response:
    print(json.dumps(json.load(response), ensure_ascii=False, indent=2))
PY
```

`completed` là server nhận mốc kết thúc âm thanh đúng lượt. Ghi riêng bạn có nghe đủ lời đáp và đúng giá trong dữ liệu hay không; HTTP 202 hoặc `completed` chưa chứng minh loa đã phát. `failed`/`cancelled` là lỗi/hủy. Nếu im tiếng, cắt cuối câu hoặc lỗi dịch vụ, giữ request ID và báo cáo, xử lý trước khi thử batch.

## 5. Batch 6 bình luận và một bản trùng

Sau khi nghe được câu hỏi giá, kết nối lại avatar, lấy SID mới để có một lượt batch sạch. Đổi SID trong terminal thứ hai rồi chạy:

```bash
export SID='DAN_SID_MOI_CHO_BATCH'
.venv/bin/python scripts/replay_comments.py --base-url http://127.0.0.1:8010 --session-id "$SID" --interval 1 --output "reports/viettel-replay-$(date +%Y%m%d-%H%M%S).json"
```

Fixture `data/mock_comments.json` có 7 sự kiện, 6 comment ID duy nhất. Trên phiên mới, kỳ vọng **6 accepted, 1 duplicate**; bản trùng phải giữ cùng request ID và không phát lời lần hai. Báo cáo replay xác nhận tiếp nhận HTTP. Dùng từng request ID để đọc trạng thái như bước 4, chờ sáu lượt kết thúc và tự nghe đúng thứ tự, đủ câu. Ghi kết quả nghe thực tế, request ID và clip; chỉ đánh dấu đạt khi đã nghe. Chạy lại fixture trong cùng phiên sẽ có thêm `duplicate`.

## Quay về Emma

Bạn tự dừng server thử bằng `Ctrl+C`, rồi chạy lại với lựa chọn Edge rõ ràng:

```bash
.venv/bin/python app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 --tts edgetts --REF_FILE en-US-EmmaMultilingualNeural --listenport 8010
```

Sau đó kết nối lại trang và lấy SID mới. Cấu hình mặc định không cần thay đổi. Các kiểm thử offline không gọi tổng hợp thật và không thay thế lần nghe trên avatar bằng tài khoản của bạn.
