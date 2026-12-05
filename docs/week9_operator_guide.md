# Tuần 9 — vận hành nguồn TikTok và dispatcher

Phạm vi: sidecar `scripts/run_tiktok_collector.py` gửi bình luận TikTok thật
đến **SID avatar đã có** qua `/api/comments`. Không tạo avatar, không broadcast
media về TikTok/Facebook. Nguồn không chính thức, không bảo đảm mọi phòng truy
cập được. G1 vẫn cần đối chiếu người vận hành; G4 chưa được chứng minh bằng test.

## Chuẩn bị và chạy một lượt có giới hạn

Dùng môi trường collector riêng đã pin `requirements-collector.txt` (Python
3.12; TikTokLive 7.0.1, TikTokLiveProto 0.2.2, httpx 0.28.1). Không cài dependency
collector vào môi trường GPU/media. Trên backend đang chạy: cấu hình token API,
chọn chế độ graph hợp lệ, mở WebRTC, tạo avatar/SID và kiểm tra loa. Phải có khóa
Gemini/Viettel hợp lệ để nghiệm thu xuyên suốt; test local không thay bước này.

Từ thư mục repo, nhập bearer qua biến môi trường bằng prompt kín; không đặt giá
trị vào command line, URL, Git, báo cáo công khai hay ảnh chụp màn hình:

```bash
read -rs -p 'Comment API token: ' WEEK9_COMMENT_TOKEN
export WEEK9_COMMENT_TOKEN
.venv-collector/bin/python scripts/run_tiktok_collector.py \
  --target '@operator_chosen_handle' \
  --base-url 'http://127.0.0.1:8010' \
  --session-id 'existing-avatar-sid' \
  --output-dir '.week9-private/dispatch-unique-new-run' \
  --token-env WEEK9_COMMENT_TOKEN \
  --duration 600 --max-age 30 --future-tolerance 5
unset WEEK9_COMMENT_TOKEN
```

Thay handle, port và SID bằng thông tin lượt đang hoạt động. Thư mục cha phải
có sẵn, `--output-dir` phải **mới**, không được tái sử dụng. Directory/file mới
là 0700/0600. Chỉ giữ raw text/native IDs cho đối chiếu riêng tư trong thời gian
nghiệm thu đã thống nhất; xóa thủ công sau đó theo chính sách của nhóm. Không
đưa capture riêng tư vào reports/Git.

Base URL chỉ nhận origin HTTP/HTTPS, numeric loopback, RFC1918 IPv4, IPv6 ULA;
`localhost` được pin thành 127.0.0.1. Chọn LAN tin cậy có chủ đích; không dùng
Internet/public/link-local/metadata IP. Không nhận DNS LAN tùy ý, userinfo,
query/fragment (kể cả rỗng), prefix path, scope ID, backslash, whitespace.
HTTPS vẫn kiểm certificate. Client tắt proxy environment và mọi redirect.

`duration` >0 và ≤3600 giây, mặc định 600. Chạy foreground; Ctrl-C dừng intake,
không drain backlog. Cleanup provider có deadline riêng 2 giây. JSON cuối là
status với counters, tối đa 20 kết quả gần nhất, buffered/in-flight, stop reason,
cleanup/evidence flags. Mã thoát 0 chỉ là kết thúc hữu hạn sạch, 1 là dừng cần
kiểm tra, 2 là cấu hình/evidence lỗi, 130 là Ctrl-C. `acceptance=not_verified`
luôn được giữ; mã thoát 0 không chứng minh đã nhận comment hay đã phát âm thanh.

## Freshness, trùng và định danh

Mỗi run gắn target/room/SID bất biến, arm lúc native connected. Provider time
phải hợp lệ/có múi giờ và ≥ epoch arm; bình luận lịch sử trước kết nối chỉ được
capture/quarantine. Thiếu/invalid platform time không được gửi, dù canonicalize
có fallback trung thực sang received_at. Provider time không được vượt received_at
quá `future-tolerance` (mặc định 5 giây); tuổi lúc **submit** không vượt `max-age`
(mặc định 30 giây), gồm cả thời gian nằm trong buffer. Đây là **operator policy**,
không phải SLA đo được. Giá trị policy/arm time/normalization version ghi trong
`run_started`. Không sửa timestamp để qua gate.

Quan sát thật trước đó trả 6 comment lịch sử trong 9 capture; reconnect trả lại
đúng 6 ID cũ. Vì vậy SDK flag không đủ làm freshness gate. Disconnect/reconnect,
room khác, SID mất đều dừng run và ghi backlog `not_sent`. Chọn room/SID mới:
dừng, mở run/directory mới; không có auto reconnect, auto avatar, replay hay
retry. `IdentityRegistry` tối đa 2000 identity/run, không evict; duplicate không
POST lại, conflict không POST và quarantine cả bản gốc còn pending. Bản đã
in-flight không thể thu hồi; dùng evidence/status để đối chiếu.

UI gửi tay vẫn source=`simulated`; record source=`tiktok` hiển thị TikTok. Không
sao chép câu thật vào ô simulated rồi dùng kết quả đó làm bằng chứng tự nhận.

## Certainty và hàng đợi

Buffer local tối đa 50, **bao gồm in-flight**; `admitted` chỉ là buffered. Mỗi
attempt đúng một POST sáu chuỗi, tối đa 8192 UTF-8 bytes, không truncate text/IDs.
Deadline toàn attempt 10 giây bao gồm connect/header/body/close. Response tối đa
64KiB, JSON/schema/framing chặt. Chỉ 202 accepted và 200 duplicate đúng envelope
mới là queue acknowledgement; duplicate có thể là record failed/cancelled cũ.
Cả hai không chứng minh Gemini/graph/TTS/audio đã thành công.

429 full / 409 paused,busy,unsupported: rejection và dừng, backlog `not_sent`.
401/403/404 dừng kể cả body hỏng; body hỏng vẫn `unknown_delivery`. HTTP chưa
nhận diện, redirect, timeout, body quá lớn/sai schema/cụt hoặc server nhận rồi
mất response đều `unknown_delivery`, không tự retry. Các rejection hợp lệ khác
cũng dừng. Unknown có thể đã commit trên server: không đổi comment ID để thử lại.

Muốn đối chiếu: lấy validated request_id từ terminal; dùng API status hiện có
với SID và token. Request-not-found có thể do pruning, không chứng minh chưa
nhận. Nếu người vận hành quyết định retry, giữ nguyên **toàn bộ canonical sáu
field và native identity** trong capture/intent, tạo attempt evidence riêng và
đối chiếu trước khi POST có chủ đích. CLI không có nút retry hay tự phục hồi;
không gửi lại cả directory/backlog. `PostTransport.submit_once` là primitive
một lần cho tooling operator, không có retry ngầm.

## Evidence và lỗi đĩa

`evidence-001.jsonl`…`005`: append-only, tối đa 5 ×10MiB/run. Mỗi dòng chiếm slot
16KiB, JSON được padding whitespace; dung lượng hữu ích nhỏ hơn 50MiB. Slot cố
định bảo đảm reservation không thất thoát do phân mảnh segment. Mỗi admission
reserve capture + intent + terminal; reserve riêng run-stop. Intent fsync hoàn
tất **trước POST**. Row có schema/run/sequence/capture/canonical/attempt/time/
phase/outcome/reason/status/request ID. Native/raw chỉ nằm evidence riêng tư.

Dừng trước khi vượt cap, không rotate/overwrite segment cũ. Raw record quá lớn
không truncate: terminal metadata `not_sent`, dừng. ENOSPC/short write/fsync lỗi:
dừng mọi gửi mới, giữ byte cũ và partial tail; status `evidence_failed=true`
báo mất evidence, không tuyên bố terminal đã persist. Không sửa tail tại chỗ.
Một durable intent không có terminal phải xem là unresolved/unknown; reservation
không bảo đảm đĩa thật còn chỗ. Khi cap lành mạnh, run-stop đã reserve vẫn ghi
được; summary phụ có thể không còn slot. Không đọc partial tail như JSON hoàn chỉnh.

## Checklist nghiệm thu G4 còn chờ

Người vận hành mở live đã chọn, gửi câu hỏi qua **ứng dụng TikTok**, đối chiếu
native IDs/text/provider time và epoch kết nối. Thu riêng chuỗi capture ID →
canonical source/room/comment → attempt/request ID → private graph receipt/trace
→ answer/product IDs → TTS/audio đúng lượt; nghe đủ câu, kể cả lượt lỗi/dừng.
Không sửa expected/actual hoặc hash để làm xanh. Các test socket/queue local
chỉ chứng minh transport/dispatch; thiếu khóa/server/avatar/human thì ghi
**BLOCKED / G4 chưa đạt**, không dùng replay/simulated thay bằng chứng live.
