# Chẩn đoán Edge TTS — 01/12/2026

## Kết luận hiện tại

Đã tái hiện lỗi đóng WebSocket trước audio với câu tiếng Việt dài tương đương câu trả lời SP003, cả khi gọi trực tiếp thư viện và qua adapter `EdgeTTS` của dự án. Bản 7.3.1 báo `NoAudioReceived`; bản 7.4.2 trong thư mục tạm xác định `ConnectionClosedBeforeAudio`, mã đóng `1006`. Đây là lỗi trước bước giải mã/resample/PCM.

Câu dài thất bại với HoaiMy và NamMinh trong các lượt đã đo; cùng nguyên văn câu đó nhận được 93.888 byte audio với EmmaMultilingual. Ngay sau đó câu ngắn HoaiMy vẫn thành công. Emma là ứng viên thử dự phòng có gắn nhãn, chưa phải lựa chọn mặc định hoặc bằng chứng phát âm/tiếng trên trình duyệt đã đạt. Bản gói mới giúp chẩn đoán/retry nhưng chưa khôi phục được câu dài HoaiMy. Không sửa production TTS hoặc môi trường `livetalking`; gói 7.4.2 chỉ cài riêng tại `/tmp/kol_edge_742`. Không gọi LLM.

## Môi trường và cách thử

- Python `3.12.16`, `edge-tts 7.3.1`, `aiohttp 3.14.5` trong Conda `livetalking`. Đây là phiên bản đã đọc tại máy, không phải tuyên bố về phiên bản mới nhất.
- Không có biến môi trường proxy HTTP/HTTPS/ALL/NO được đặt trong tiến trình chẩn đoán. Không đọc hoặc in `.env`, token, cookie, header xác thực hay URL có query.
- Mã hiện tại ở `tts/edge.py` gọi `edge_tts.Communicate(text, voicename)` với rate/volume/pitch mặc định. Adapter nhận đúng giọng cấu hình `vi-VN-HoaiMyNeural` trong lượt thử.
- Đã đọc source cài tại `site-packages/edge_tts/communicate.py`: hàm `Communicate.__stream` phát sinh `NoAudioReceived` khi luồng WebSocket kết thúc mà không nhận được audio. Thông báo gợi ý kiểm tra tham số là thông báo chung; riêng thông báo đó chưa xác định tham số nào sai.
- Tổng cộng **1 lượt `list_voices`, 9 lời gọi tổng hợp logic**: 3 câu ngắn trực tiếp, 1 câu dài qua adapter cũ, 1 câu dài trực tiếp cũ, 1 câu dài qua adapter với gói mới và 3 ca đối chứng cuối. Riêng gói mới dùng mặc định 2 retry nên lời gọi adapter đó mở 3 lần thử mạng; ma trận cuối tắt retry và dùng đúng 3 lần thử mạng. Không gọi avatar/WebRTC hoặc phát loa.

Dữ liệu chi tiết, thời điểm UTC, trace loại message/path và thông số nằm ở [tts-diagnosis.json](tts-diagnosis.json). Trace không chứa header/query/token hoặc nội dung phản hồi thô.

## Kết quả thực đo

| Probe | Nội dung/giọng | Kết quả | Thời gian |
|---|---|---|---|
| Danh sách giọng | `list_voices()` | Thành công; 318 giọng; có HoaiMy, NamMinh và giọng mặc định Emma | 1,539 giây |
| Trực tiếp 1 | `Xin chào.` / HoaiMy | 11.232 byte audio, 16 chunk audio, 1 metadata | 0,842 giây |
| Trực tiếp 2 | `Xin chào.` / NamMinh | 11.232 byte audio, 16 chunk audio, 1 metadata | 0,819 giây |
| Trực tiếp 3 | `Hello.` / Emma mặc định của gói | 11.232 byte audio, 16 chunk audio, 1 metadata | 0,718 giây |
| Adapter dự án | Câu dài SP003 / HoaiMy | `NoAudioReceived` trong log; callback `tts error`; 0 PCM frame | 3,799 giây |
| Trực tiếp, cùng câu dài | Cùng nguyên văn câu SP003 của probe adapter / HoaiMy | `NoAudioReceived`; 0 audio, 0 metadata | 3,824 giây |
| Adapter, gói 7.4.2 riêng | Cùng câu dài / HoaiMy, retry mặc định | 3 lần `ConnectionClosedBeforeAudio`, mã `1006`; 0 PCM | 11,458 giây gồm backoff |
| Đối chứng cuối, 7.4.2 | Cùng câu dài / NamMinh, `max_retries=0` | `ConnectionClosedBeforeAudio`, mã `1006`; 0 audio | 3,470 giây |
| Đối chứng cuối, 7.4.2 | Cùng câu dài / EmmaMultilingual, `max_retries=0` | 93.888 byte audio, 131 chunk audio, 3 metadata | 10,583 giây |
| Đối chứng cuối, 7.4.2 | `Xin chào.` / HoaiMy, `max_retries=0` | 11.232 byte audio, 16 chunk audio, 1 metadata | 1,017 giây |

Ba lượt đầu chạy lúc 09:09:55–09:09:59 UTC. Adapter cũ chạy từ 09:12:31 UTC; đối chiếu trực tiếp cũ từ 09:15:49 UTC; adapter gói mới từ 09:20:42 UTC. Ma trận cuối chạy 09:22:50–09:23:05 UTC. Câu dài Emma thành công và câu ngắn HoaiMy thành công gần thời điểm câu dài NamMinh thất bại, nên không thể giải thích mọi lỗi chỉ bằng mất mạng toàn cục. Chưa đủ lượt để khẳng định mức ổn định theo từng giọng hoặc nguyên nhân vận hành bên dịch vụ.

Ở các câu ngắn, trace cho thấy HTTP upgrade `101`, `turn.start` → `response` → `audio.metadata` → các frame binary → `turn.end`. Ở câu dài trực tiếp, trace cho thấy `101`, `turn.start` → `response` → `CLOSED`, không có audio hoặc `turn.end`. Mã/reason đóng cuối cùng và nội dung phản hồi dịch vụ chưa được thu; không suy ra lỗi cụ thể từ phần thiếu này.

Log chạy thật ban đầu `/tmp/week7-runtime-server.txt` ghi Gemini `status=ok`, `product_ids=['SP003']`, 1,802 giây, sau đó Edge `NoAudioReceived`. Log không chứa toàn văn câu trả lời Gemini, nên probe dùng câu tương đương và không tuyên bố đã thử đúng nguyên văn câu thất bại ban đầu.

## Phân loại giả thuyết

| Giả thuyết | Bằng chứng và giới hạn |
|---|---|
| Tên HoaiMy không hợp lệ/không có giọng | Không phù hợp với quan sát: dịch vụ liệt kê giọng đó và probe ngắn nhận audio cả đầu và cuối đợt thử |
| Mạng/DNS/TLS/WebSocket bị chặn liên tục | Không phù hợp với quan sát trong đợt thử: danh sách giọng hoạt động và cả lượt dài lỗi cũng đã upgrade `101`. Không loại trừ lỗi mạng hoặc dịch vụ gián đoạn |
| Chỉ cần nâng cấp gói là khắc phục tiếng | Không đúng trong probe: 7.4.2 báo lỗi cụ thể hơn và retry hữu hạn, nhưng câu dài HoaiMy vẫn thất bại cả 3 lần |
| Adapter giải mã/resample/queue làm phát sinh lỗi này | Không phải vị trí phát sinh đã quan sát: câu dài trực tiếp thư viện cũng lỗi trước khi có byte audio; adapter chưa đi tới bước tạo PCM |
| Tương tác giọng/payload/điều kiện dịch vụ | Còn khả năng: cùng câu dài Emma nhận audio, NamMinh thất bại; ngay sau đó HoaiMy câu ngắn thành công. Chưa đủ lượt để xác định nguyên nhân phía dịch vụ |

## Câu đã dùng và cách tái hiện

Câu dài được lưu nguyên văn trong `adapter_probe.text` của JSON: thông báo Delux M618 Mini hết hàng, giá 550.000 đồng và hỏi thêm nhu cầu. Câu này do người chẩn đoán chuẩn bị, không phải kết quả một lượt Gemini mới.

Mẫu tái hiện một lần trực tiếp bằng đúng câu đó, khi cần tiếp tục điều tra (lệnh này gọi dịch vụ thật, không có retry):

```bash
cd ~/projects/ai-livestream-sales-agent-week7
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
python - <<'PY'
import asyncio, json
from pathlib import Path
import edge_tts
text = json.loads(Path('reports/week7/tts-diagnosis.json').read_text())['adapter_probe']['text']
async def run():
    size = 0
    try:
        async for chunk in edge_tts.Communicate(text, 'vi-VN-HoaiMyNeural').stream():
            if chunk['type'] == 'audio':
                size += len(chunk['data'])
        print({'audio_bytes': size})
    except Exception as exc:
        print({'error_class': type(exc).__name__, 'audio_bytes': size})
asyncio.run(run())
PY
```

Đợt thử đã chạy thêm `/tmp/week7_edge_adapter_probe.py` với `EdgeTTS`, `fps=25`, `REF_FILE='vi-VN-HoaiMyNeural'`, cờ hủy chưa bật, callback lỗi và parent chỉ giữ PCM trong RAM. Có hạn tổng 45 giây cho chẩn đoán; adapter thất bại sau 3,799 giây trước giới hạn. Các script `/tmp` không phải thành phần production hay gói bàn giao ổn định.

## Bước tiếp theo được đề xuất

1. Đã dừng thử mạng sau ma trận cuối. Điều phối viên có thể thực hiện một runtime probe được ghi nhãn **giọng thay thế EmmaMultilingual**; không tự thay giọng chính. Giữ mọi lần lỗi cũ. Chưa có kết quả nghe tiếng/pronunciation cho tới khi thử trình duyệt/loa.
2. Nếu cần điều tra tiếp, dùng câu trả lời đã tạo/cached và ghi mã đóng/status, không gọi LLM chỉ để tạo text. Câu Gemini ban đầu không được log nên chưa có so sánh đúng nguyên văn câu thất bại đầu tiên.
3. Không cắt lời, thêm retry mù hoặc công bố nâng cấp gói là đã sửa xong. Mọi thay dependency hoặc giọng chính do điều phối viên xử lý sau kiểm thử; giữ đúng ID/cờ hủy và không tạo lời nói trùng.

Nhận được byte audio trong probe không chứng minh audio đã giải mã đúng hoặc được nghe trên avatar. Các lượt dài giọng Việt đã thất bại; tình trạng Edge với cấu hình giọng chính vẫn là chưa ổn định/chưa nghiệm thu ở thời điểm chẩn đoán này.

## Thử gói riêng 7.4.2 và nguồn upstream

[PR #529 của edge-tts](https://github.com/rany2/edge-tts/pull/529), hợp nhất 29/11/2026, phân biệt đóng trước audio (`ConnectionClosedBeforeAudio`), đóng sau một phần audio (`IncompleteAudio`) và hoàn tất không audio. Retry chỉ diễn ra khi chưa yield dữ liệu của chunk; mặc định `max_retries=2`, `retry_delay=1.0`. [Release 7.4.2](https://github.com/rany2/edge-tts/releases/tag/7.4.2), phát hành 30/11/2026, bổ sung sửa quản lý connector tùy chỉnh. Các nguồn này là căn cứ thử gói riêng, không chứng minh một nguyên nhân hạ tầng cụ thể trong phiên hiện tại.

Cài bằng `pip --isolated install --index-url https://pypi.org/simple --target /tmp/kol_edge_742 --no-deps edge-tts==7.4.2`; process chẩn đoán dùng `PYTHONPATH=/tmp/kol_edge_742:<project-root>`. Kiểm tra metadata cho thấy các dependency đang có đều đáp ứng: aiohttp 3.14.5, certifi 2026.11.20, tabulate 0.10.0 và typing-extensions 4.16.0. Import thường trong Conda `livetalking` sau probe vẫn trả 7.3.1.

Lời gọi adapter gói mới dùng nguyên văn `adapter_probe.text`, cùng giọng/callback/parent RAM. Ba lần mạng không nhận byte nào: 3,063 giây; 2,561 giây; 2,828 giây; mỗi lần `close_code=1006`, `received=['turn.start','response']`. Tổng gồm backoff là 11,458 giây, callback lỗi một lần, không frame PCM. Ma trận cuối đặt `max_retries=0` và có chốt ngân sách trước khi mở socket để bảo đảm tối đa một lần mạng mỗi ca.
