# Hợp đồng bình luận tuần 7

Ngày cập nhật: 06/12/2026 (bổ sung chuẩn hóa TikTok tuần 9). Phạm vi: nguồn mô phỏng có kiểm soát và adapter TikTok đã kiểm thử cục bộ, avatar WebRTC/RTCPush, agent và dữ liệu tuần 5–6 hiện có. Chưa xác minh nguồn TikTok đang LIVE/G1 hoặc nghiệm thu của Quỳnh. Không thay hợp đồng `answer/product_ids/status` của `answer_question()`.

## POST /api/comments

Hai dạng JSON được nhận:

```json
{
  "sessionid": "SID-dang-ket-noi",
  "source": "simulated",
  "live_id": "phien-mo-phong-01",
  "comment_id": "c001",
  "text": "Chuột Logitech M220 giá bao nhiêu?",
  "created_at": "2026-12-01T10:00:00+07:00"
}
```

Hoặc wrapper **chỉ** có `sessionid` và `event`, trong đó `event` là một bản ghi nguyên gốc từ `data/mock_comments.json`. Adapter chỉ nhận `source=mock`, giữ `comment_id`, chuyển `message` thành `text`, đặt `source=simulated`, ghép `live_id` thành JSON compact `[platform,live_video_id]`. Ví dụ `['facebook','mock-live-01']` được mã hóa bằng JSON với dấu nháy kép, không phải chuỗi nối bằng dấu phân cách có thể va chạm.

- Canonical có đúng sáu trường chuỗi, không nhận trường dư; các trường không được rỗng sau trim. Runtime nhận `source=simulated`, `replay`, hoặc `tiktok`; chưa nhận nguồn `facebook`/`youtube`. Nhãn `tiktok` riêng lẻ không chứng minh dữ liệu LIVE.
- `sessionid`, `live_id`, `comment_id` tối đa 128 ký tự sau chuẩn hóa; text 1–500 ký tự; timestamp tối đa 64 ký tự và phải có múi giờ ISO-8601.
- Body tối đa 8192 byte, kể cả khi gửi theo chunk mà chưa biết Content-Length. JSON hỏng/quá sâu bị từ chối.
- SID phải thuộc avatar đang hoạt động. Không tạo avatar/phiên mới bằng cách gửi bình luận.
- Không bật token: chỉ chấp nhận kết nối loopback. Có `COMMENT_API_TOKEN`: cả POST và GET phải có `Authorization: Bearer ...`. Không tin `X-Forwarded-For` làm căn cứ bỏ xác thực. Chỉ dùng HTTP qua LAN tin cậy hoặc triển khai TLS phù hợp; token riêng không mã hóa đường truyền.

| HTTP | data.status / nghĩa |
|---|---|
| 202 | `accepted`, trả request ID mới; chưa chứng minh phát tiếng |
| 200 | `duplicate`, trả cùng request ID đã lưu; không xếp hàng lần nữa |
| 400 | Sai schema/nguồn/trường/timestamp/JSON; không chạy agent |
| 401 / 403 | Thiếu/sai token hoặc truy cập mạng khi chưa cấu hình token |
| 404 | Không có phiên đang hoạt động |
| 409 | `busy` nếu luồng thủ công giữ avatar; `unsupported` nếu transport ngoài WebRTC/RTCPush |
| 413 | Body quá 8192 byte |
| 429 | `full`, đã đủ mục chờ hoặc bộ xử lý cũ vẫn đang dừng |
| 503 | Không có manager hoặc manager/phiên đã đóng; `unavailable` ở lỗi đăng ký |

Phản hồi thành công có `code=0`, `data.status`, `data.request_id`, `data.comment_id`, `data.record_status`. Không suy `completed` từ HTTP202. Lỗi nhà cung cấp được chuyển thành lý do chung, không trả raw exception hoặc khóa cho người gửi.

## Chuẩn hóa capture TikTok (tuần 9)

`collectors.normalize.canonicalize(capture: CaptureEvent, sessionid: str) -> dict[str, str]` là hàm thuần, không POST và không sửa capture. Kết quả chỉ có `sessionid`, `source`, `live_id`, `comment_id`, `text`, `created_at`. `source` cố định `tiktok`; SID do operator cung cấp vẫn phải thuộc avatar đang hoạt động ở server. Capture riêng giữ `capture_id`, native IDs, `raw_text`, `received_at`, `platform_created_at`, `collector_version`, `timestamp_basis`, `platform_timestamp_raw`; không đưa các trường này qua API công khai.

- Text chỉ NFC và trim đầu/cuối: giữ dấu, phủ định, hoa/thường, model, `299k` và khoảng trắng bên trong; áp dụng giới hạn 1–500 sau bước này. SID cũng NFC/trim, tối đa128 ký tự; không hash SID.
- Native room/comment ID là chuỗi opaque: từ chối rỗng hoặc khoảng trắng đầu/cuối, không NFC/trim làm nhập hai identity. Chuỗi không quá128 ký tự được giữ nguyên, trừ namespace dành riêng `tiktok:v1:sha256:`. ID quá dài hoặc bắt đầu namespace đó được ánh xạ thành `tiktok:v1:sha256:<kind>:<hex>`, trong đó kind là `live` hoặc `comment`; hex là SHA256 của JSON compact UTF-8 `["tiktok","v1",kind,native_id]` (`ensure_ascii=False`). Không cắt cụt ID. Phân tách kind và xử lý namespace dành riêng tránh nhập ID thật với ID được hash.
- `live_id` bắt nguồn từ native room, không phải handle/capture ID/thời điểm kết nối. Reconnect hoặc đổi collector version không đổi khóa. Cùng text với comment ID mới là lượt mới; cùng comment ID ở phòng khác là identity khác.
- Dùng `platform_created_at` khi có, yêu cầu ISO-8601 có múi giờ; khi thiếu (`None`) dùng nguyên biểu diễn `received_at` có múi giờ sau trim. `timestamp_basis` trong capture phải khớp trường được chọn; không tự bịa provider time hoặc âm thầm thay timestamp provider không hợp lệ. Timestamp raw vẫn riêng trong capture.
- `IdentityRegistry(max_entries=2000).observe(capture)` trả `new`, `duplicate`, hoặc `conflict` theo source/native-room/native-comment và fingerprint text NFC/trim. Không dùng capture ID/SID/version/thời gian nhận làm khóa, không xem thay đổi thời gian fallback khi reconnect là xung đột. Cùng identity khác text trả `conflict`, giữ fingerprint đầu tiên. Registry có lock và bộ nhớ hữu hạn; identity mới khi đầy ném `IdentityRegistryFull`, không tự xóa khóa cũ. Registry dùng riêng mỗi run và không chứng minh đã giao hàng.
- Caller chuẩn hóa, observe và ghi kết quả vào evidence riêng **trước submit**; không submit conflict, dừng nhận identity mới khi registry đầy. Hàm thuần/registry không tự ghi file hoặc gọi mạng; dispatcher sẽ nối các bước này sau. Runtime vẫn giữ hợp đồng duplicate hiện có theo khóa, không so sánh lại text; pre-submit registry là nơi phát hiện conflict cho collector. Registry này tách biệt lịch sử queue theo SID, vốn vẫn hữu hạn và được tỉa như mô tả dưới đây.

Wrapper fixture Quỳnh vẫn chỉ nhận `source=mock` và phát `simulated`. `scripts/replay_comments.py` và adapter replay canonical vẫn chỉ nhận `simulated`/`replay`; không đổi nhãn fixture thành `tiktok` để hợp thức hóa nguồn thật. Kiểm thử adapter/runtime cục bộ không thay thế đối chiếu native ID/text từ phòng thật hoặc nghiệm thu G1/Quỳnh.

## FIFO, chống trùng và vòng đời

- Mỗi avatar có tối đa 10 **mục chờ**, ngoài mục đang chạy. Một worker phục vụ tuần tự; trạng thái hoàn tất gắn đúng request ID và generation avatar.
- Khóa chống trùng: `(sessionid, source, live_id, comment_id)`. Cùng text với ID mới là lượt mới. ID trùng trả lại bản ghi cũ, kể cả bản ghi đã lỗi; không tự retry. Có tối đa 2000 bản ghi cuối đã kết thúc; khi bị tỉa khỏi lịch sử thì khóa đó có thể được nhận lại. Chống trùng không lưu qua restart và không phải bảo đảm exactly-once vĩnh viễn.
- `waiting`: còn chờ. `processing`: worker đang gọi agent. `enqueued`: lời gọi processor đã trả về, đầu ra đã chuyển cho giai đoạn tiếp; không có nghĩa đã có tiếng. `completed`: server nhận audio-end đúng ID của lượt đang xử lý/enqueued. `failed`: lỗi pipeline/timeout; `cancelled`: mục chưa chạy bị hủy khi phiên/server đóng hoặc dọn audio thất bại.
- Chỉ request đang hoạt động và có đủ source/live/comment/request ID khớp mới được hoàn tất. Callback cũ không được hoàn tất mục chờ hoặc request mới có khóa được dùng lại.
- Thời hạn mặc định 120 giây tính từ lúc worker bắt đầu, bao gồm agent và chờ audio-end. Lỗi/timeout bật cờ hủy trước khi flush; audio đã hủy bị lọc ở đầu ra WebRTC. Nếu processor đồng bộ chưa trả về, worker chờ và chặn nhận thêm; không sinh processor vô hạn. Người vận hành cần giữ log rồi kết nối lại/khởi động lại nếu dịch vụ treo, không tạo retry liên tiếp.
- Nếu flush thất bại, không bắt đầu mục tiếp theo; các mục chờ bị hủy. Đóng phiên hủy cả công việc đang chạy/chờ. Kết nối lại cùng SID bằng avatar mới được phép; instance avatar cũ không được hồi sinh.
- `/human` chat/echo/upload giữ token thủ công từ lúc nhận, trước cả khi audio bắt đầu. Bình luận và luồng thủ công từ chối tranh quyền. End/error/interrupt chỉ giải phóng đúng token. Custom audio không có callback end theo lượt nên cần kết nối lại trước khi chuyển sang bình luận.

## GET /api/comments/{request_id}?sessionid=SID

Trả `request_id`, `comment_id`, `status` và `error` chung nếu có. Từ bản tích hợp tuần 8, kết quả có thêm `answer`, `product_ids`, `agent_status` khi đã nhận phản hồi agent để người vận hành đối chiếu. Không trả lại text bình luận hoặc callback nội bộ qua endpoint này. Không tìm thấy bản ghi/SID trả404. Áp dụng cùng quyền truy cập như POST. Kết quả theo phiên, có thể mất khi đóng phiên hoặc bị tỉa lịch sử; lời đáp được lưu không chứng minh đã nghe đủ audio.

`completed` là mốc server, không thay việc người nghe xác nhận nghe đủ. Thời điểm `server_audio_start` cũng không phải thời điểm tiếng đầu tới loa trình duyệt.

## Thư viện và giới hạn nghiệm thu

Ghim `edge-tts==7.4.2` trong môi trường riêng của tuần 7 để nhận biết kết nối đóng sớm và audio chưa hoàn chỉnh, kèm retry hữu hạn trước khi có audio. Thay đổi này bám theo sửa gốc #529 của dự án edge-tts, không phải cam kết chữa được dịch vụ bên ngoài. Nguồn: `https://github.com/rany2/edge-tts/pull/529` và release `https://github.com/rany2/edge-tts/releases/tag/7.4.2`, đã đối chiếu ngày01/12/2026.

Giữ cấu hình giọng đã chọn; những lượt thử giọng thay thế phải ghi rõ giọng, phiên bản và kết quả riêng. Không tự đổi giọng hoặc phát lại toàn bộ comment khi TTS lỗi. Bản gốc tuần 7 chưa có collector social, trang comment/operator hay nút pause/cancel/stop; phần giao diện/điều khiển tuần 8 có hợp đồng riêng tại `docs/week8_operator_contract.md`. Bổ sung tuần 9 ở trên chỉ chứng minh chuẩn hóa/queue qua kiểm thử cục bộ; chưa chứng minh collector thu phòng thật, nghe tiếng trên hai thiết bị hoặc nghiệm thu Quỳnh.
