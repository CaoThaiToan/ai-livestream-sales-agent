# Tuần 9 — vận hành KOL Studio và nguồn TikTok

## Mở phòng trên máy của Toản

1. Nhấp đúp **KOL Studio** trên Desktop hoặc tìm ứng dụng trong trình đơn Ubuntu. Studio mở máy chủ trên máy này rồi mở một cửa sổ Chrome riêng. Không cần Terminal, mã phiên hay mật khẩu API bình luận.
2. Nếu thiếu khóa, điền vào hộp thoại trên máy. Studio đọc `GEMINI_API_KEY` và `VIETTEL_TTS_TOKEN` từ môi trường hoặc tệp `.env` ở gốc dự án. Hộp thoại chỉ hỏi phần còn thiếu và không lưu các giá trị đã nhập.
3. Để thử **không cần TikTok**, để trống tên kênh, bấm **Bắt đầu phiên** rồi gửi bình luận mô phỏng, chẳng hạn “Xin chào shop” hoặc “M220 giá bao nhiêu?”. Lượt thử trong ứng dụng vẫn dùng dịch vụ AI và giọng nói đã cấu hình.
4. Để nhận bình luận, nhập `@tài_khoản` hoặc đường dẫn dạng `https://www.tiktok.com/@tài_khoản/live` rồi bấm **Kết nối**. Studio không tự ngắt theo thời lượng. Đồng hồ cạnh tên kênh tính từ lúc kết nối TikTok thành công, dừng khi ngắt và tính lại từ 00:00:00 khi kết nối lại. Nếu chưa mở phiên, Studio sẽ mở và quản lý mã phiên tự động. Đợi **Đã kết nối**. Chỉ báo **Đang nhận LIVE** cho biết Studio đang nhận bình luận từ một phòng TikTok đã phát. Studio chưa phát hình và tiếng lên TikTok.
5. Theo dõi câu hỏi, câu trả lời, cử chỉ và hàng chờ trong cùng cửa sổ. Nút bong bóng trên video bật hoặc ẩn câu hỏi. Hai nút bên cạnh điều khiển âm thanh và toàn màn hình. Cửa sổ hẹp có các thẻ **Bình luận**, **Hàng chờ** và **Thống kê**. Trong hàng chờ có thể tạm ngừng nhận, tạm ngừng xử lý sau lượt đang nói, hủy lượt chờ hoặc dừng nói.
6. **Ngắt kết nối** dừng thu TikTok và giữ phiên avatar cùng các lượt đã nhận. **Kết thúc phiên** đóng cả kết nối TikTok và avatar. Đóng cửa sổ mở từ biểu tượng để dừng máy chủ. Có thể bắt đầu lại với mã phiên mới.

Nếu cổng 8010 đang bận, đóng máy chủ cũ trước khi mở ứng dụng. Cách mở dự phòng trên máy này là chạy `~/chay-kol-tuan9 studio` trong một Terminal, giữ cửa sổ đó suốt phiên rồi nhấn Ctrl+C để dừng. Để tạo biểu tượng ứng dụng theo đường dẫn hiện tại, chạy `python -m scripts.install_studio_shortcut` từ môi trường máy chủ.

Nếu Studio đang mở khi cập nhật V11, hãy kết thúc phiên và mở lại ứng dụng để nạp video mới.

[Thử tư thế cầm bìa, 13 cử chỉ tay và 12 chuyển động đầu](week9_gestures_vi.md) · [Xem từng cử chỉ có nhãn](../.week9-build/kol-gestures-v11-actions.mp4) · [Nghe sáu câu thử](../.week9-build/kol-studio-v11.mp4).

## Chọn MC và giọng nói trước phiên

1. Bấm **MC & giọng nói** phía trên TikTok LIVE. Minh Anh là MC mặc định, có 13 cử chỉ tay và 12 chuyển động đầu V11. Thu Hà và Hoàng Nam dùng video chân dung AI ngắn phát lặp, có đồng bộ khẩu hình.
2. Chọn ảnh MC trước, sau đó chọn một trong sáu giọng và tốc độ từ 0,8× đến 1,2×. Mỗi lần đổi MC, Studio gợi ý lại giọng cho MC đó. Bạn có thể ghép bất kỳ giọng nào với từng MC.
3. Nhập tối đa 180 ký tự rồi bấm **Nghe thử**. Thao tác này gửi câu vừa nhập tới Viettel và dùng hạn mức của tài khoản. Bấm **Dừng** để ngừng phát.
4. Muốn dùng lại nhiều tổ hợp, đặt tên riêng cho từng cấu hình trước khi bấm **Áp dụng**. Lựa chọn gần nhất và các cấu hình được lưu trên trình duyệt của máy này. **Mặc định** rồi **Áp dụng** đưa MC về Minh Anh, giọng Lê Yến, tốc độ 1×.
5. Bấm **Bắt đầu phiên**. Muốn đổi MC hoặc giọng, chọn **Kết thúc phiên** trước. Tất cả MC dùng chung dữ liệu sản phẩm và chính sách cửa hàng.

### Khi Viettel gặp lỗi

Tùy chọn dự phòng trong **MC & giọng nói** được bật mặc định cho cả nghe thử và trả lời bình luận. Nếu Viettel gặp lỗi hoặc không trả âm thanh trong khoảng 8 giây, Studio gửi câu cần đọc tới Microsoft Edge. Nếu Edge cũng lỗi hoặc quá 7 giây, Studio dùng eSpeak NG trên máy. Giọng ngoại tuyến có thể nghe kém tự nhiên hơn. Lượt tiếp theo sẽ thử lại Viettel. Bỏ chọn dự phòng rồi bấm **Áp dụng** để chỉ dùng Viettel.

Trong danh sách bình luận, **Viettel HTTP 500** cho biết yêu cầu tổng hợp giọng gặp lỗi phía dịch vụ. Mã này chưa đủ để kết luận tài khoản hết hạn mức. Xem nhãn **Dự phòng Edge** hoặc **Giọng máy ngoại tuyến** và trạng thái **Đã phát xong** để biết kết quả. Trên máy mới, cần cài gói Ubuntu `espeak-ng` để dùng giọng ngoại tuyến.

## Phân biệt lỗi trong Studio

- **Không tạo được câu trả lời** cho biết bình luận đã tới Studio. Kiểm tra dữ liệu và dịch vụ AI. **Không phát được giọng** cho biết đã có câu trả lời nhưng bước giọng nói gặp lỗi. Kiểm tra Viettel. **Quá hạn phát âm thanh** nghĩa là Studio chưa nhận được tín hiệu kết thúc đúng hạn.
- Studio tự trả lời các lời chào đơn giản như “Xin chào shop”, câu “ok rồi shop”, một số câu giới thiệu, hỏi danh mục, tư vấn chung và lời báo đã mua. Câu chào kèm yêu cầu như “Chào shop, M220 giá bao nhiêu?” vẫn được xử lý theo sản phẩm. Các câu khác có thể cần Gemini. Mọi lượt có tiếng vẫn cần dịch vụ tạo giọng.
- Studio đặt thời gian chờ 6 giây cho mỗi lần gọi AI, có thể thử lại một lần khi máy chủ lỗi nhanh hoặc phản hồi sai định dạng. Khi dịch vụ tạm gián đoạn, Studio có thể hỏi rõ nhu cầu hoặc trả lời từ danh mục đã xác minh cho câu hỏi giá hoặc tồn kho của đúng một mã. Trạng thái lỗi dịch vụ vẫn được ghi trong nhật ký riêng. Studio không dùng dữ liệu bị lỗi để khẳng định thông tin sản phẩm.
- Dòng trạng thái TikTok chỉ mô tả bộ thu bình luận. Trước khi vào phòng và trước bình luận đầu tiên, Studio tự thử lại một lần sau 2 giây nếu gặp lỗi mạng hoặc hết thời gian chờ. Nếu kênh chưa LIVE, hãy chờ. Khi sai tên kênh, sửa lại tên rồi chọn **Kết nối lại**. Nếu mất kết nối giữa phiên, kiểm tra đúng phòng trước khi kết nối lại.

## Chạy bộ thu riêng để kiểm tra kỹ thuật

Phạm vi: sidecar `scripts/run_tiktok_collector.py` gửi bình luận TikTok thật
đến **SID avatar đã có** qua `/api/comments`. Không tạo avatar, không broadcast
media về TikTok/Facebook. Nguồn không chính thức, không bảo đảm mọi phòng truy
cập được. Ngày 07/12 người dùng xác nhận 7 bước đã đạt trên graph kỹ thuật cũ; graph reviewed mới cần lượt đối chiếu cùng request/âm thanh riêng.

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

`--duration 600` cho phép chạy tối đa **10 phút**, tính cả thời gian kết nối.
Dùng `--duration unlimited` để chạy không hẹn giờ như trong Studio. Nếu cần hẹn giờ, thay bằng `--duration 1800` (30 phút) hoặc `--duration 3600` (1 giờ,
mức tối đa). Khi hết giờ, bộ thu tự dừng với `stop_reason=duration`. Avatar có thể
vẫn chạy. Muốn tiếp tục, chạy lại lệnh với thư mục mới và SID đang hoạt động.

Terminal báo khi kết nối và in thời gian còn lại cùng các bộ đếm mỗi 30 giây
qua `stderr`. `stdout` trả JSON cuối phiên. Trong lần đầu dùng bản mới, khởi động
lại backend và bộ thu, tải lại `/comments.html` bằng Ctrl+Shift+R rồi kết nối
SID mới. Có hai nhóm số liệu cập nhật khoảng 2 giây một lần khi trang đang mở.

- **Bộ thu TikTok** đếm những sự kiện bình luận bộ thu thực sự nhận trong lần chạy
  hiện tại. **Không gửi** gồm câu cũ, trùng ID, quá hạn, vượt dung lượng và các
  lượt dừng trước khi gửi. **Chưa rõ kết quả** cần đối chiếu với máy chủ.
  Sau hơn 10 giây thiếu cập nhật, trang báo mất tín hiệu. Xem terminal nếu chưa
  kết nối được, vì bộ thu bắt đầu báo trạng thái sau khi vào phòng thành công.
- **Phiên avatar** tính theo SID, gồm cả nguồn TikTok và mô phỏng. **Đã nhận**
  bằng số lượt vào hàng đợi cộng số đã gộp và đã lọc. **Đã xử lý** tăng khi
  máy chủ báo kết thúc âm thanh. Cần nghe trên WebRTC để xác nhận người xem
  nghe được. Danh sách gần đây chỉ hiện 20 lượt, tổng số vẫn được giữ theo SID.

Ví dụ, với một SID mới chỉ dùng TikTok, 15 câu đến bộ thu và một câu cũ bị
bỏ qua thì máy chủ có thể nhận 14. Nếu gộp 1 và lọc 2 sẽ còn 11 lượt cần trả lời.

Chạy foreground. Ctrl-C dừng intake,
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
dừng và mở lượt chạy trong thư mục mới. Bộ thu không tự nối lại phòng hay phát
lại dữ liệu từ lần chạy trước. `IdentityRegistry` tối đa 2000 identity/run, không evict; duplicate không
POST lại, conflict không POST và quarantine cả bản gốc còn pending. Bản đã
in-flight không thể thu hồi; dùng evidence/status để đối chiếu.

UI gửi tay vẫn source=`simulated`; record source=`tiktok` hiển thị TikTok. Không
sao chép câu thật vào ô simulated rồi dùng kết quả đó làm bằng chứng tự nhận.

## Certainty và hàng đợi

Một SID có **1 lượt đang xử lý và tối đa 10 lượt chờ**. Khi máy chủ trả HTTP
429 kèm trạng thái `full` hợp lệ, bộ thu chờ 1 giây, 2 giây rồi mỗi 4 giây để
thử lại với nguyên ID và nội dung. Khi còn chỗ, bộ thu tự tiếp tục. Nếu đã bấm
**Tạm ngừng xử lý**, bấm **Tiếp tục xử lý** để hàng đợi chạy. Nếu bình luận
quá `--max-age` trước lần gửi tiếp theo, bộ thu ghi `not_sent/stale` và chuyển
sang câu tiếp theo. Bộ đếm `queue_full` đếm số lần bị báo đầy, một câu có thể
gặp nhiều lần. Hết giờ chạy vẫn dừng bình thường.

Bộ đệm của bộ thu có **50 chỗ**, tính cả lượt đang gửi. Khi tắc nghẽn, lượt đang
chờ thử lại giữ vị trí đầu. Các câu sau được xếp theo nhu cầu mua hàng. Nếu hết
chỗ, câu mới có ưu tiên cao hơn có thể thay câu gần nhất ở mức thấp nhất chưa
gửi (`displaced_by_priority`). Nếu không có câu nào ưu tiên thấp hơn, câu mới
được ghi `buffer_full`. Cả hai trường hợp đều tính vào **Không gửi**.

Các quy tắc dưới đây dành cho bình luận **TikTok**. Gửi tay và replay vẫn
dùng quy trình kiểm thử cũ.

1. Ưu tiên yêu cầu mua hoặc chốt đơn, tiếp đến là hỏi giá hoặc tồn kho, rồi mới
   đến các câu thường. Giữ thứ tự trong cùng mức. Mỗi câu trong hàng đợi máy chủ
   bị vượt tối đa 5 lần. Câu đang phát được nói hết.
2. Trong 15 giây kể từ lúc máy chủ nhận câu đầu, các câu hỏi đơn giản cùng sản
   phẩm và cùng ý có thể dùng chung một lượt đang chờ hoặc đang xử lý. Ví dụ
   “Giá M220?” và “SP001 giá bao nhiêu?” dùng chung câu trả lời. Hỏi còn hàng,
   hỏi kèm điều kiện hoặc chốt đơn được xử lý riêng. Tra `grouped_into` để tìm
   mã lượt chính và kiểm tra kết quả thực tế của lượt đó.
3. Lọc câu chỉ có biểu tượng, đường dẫn đơn lẻ, quảng cáo tăng tương tác và một
   số mẫu rõ ràng ngoài chủ đề. Xem `skip_reason` trên lượt bị lọc. Bộ lọc dùng
   quy tắc tiếng Việt nên câu mơ hồ vẫn có thể qua bước tư vấn.

Mỗi lần gửi dùng một POST sáu chuỗi, tối đa 8192 byte UTF-8, thời hạn 10 giây,
phản hồi tối đa 64 KiB. HTTP 202 `accepted` xác nhận xếp hàng. HTTP 200 có thể
là `duplicate`, `grouped` hoặc `filtered`. Ba trạng thái này không tạo lượt nói mới.
HTTP 409 (tạm ngừng nhận, avatar bận, phương thức không hỗ trợ) và 503 (máy chủ
chưa sẵn sàng, lỗi dọn âm thanh) dừng bộ thu. Các lượt chưa gửi ghi `not_sent`.
401/403/404 dừng kể cả body hỏng; body hỏng vẫn `unknown_delivery`. HTTP chưa
nhận diện, redirect, timeout, body quá lớn/sai schema/cụt hoặc server nhận rồi
mất response đều `unknown_delivery`, không tự retry. Các rejection hợp lệ khác
cũng dừng. Unknown có thể đã commit trên server: không đổi comment ID để thử lại.

Muốn đối chiếu: lấy validated request_id từ terminal; dùng API status hiện có
với SID và token. Request-not-found có thể do pruning, không chứng minh chưa
nhận. Nếu người vận hành quyết định retry, giữ nguyên **toàn bộ canonical sáu
field và native identity** trong capture/intent, tạo attempt evidence riêng và
đối chiếu trước khi POST có chủ đích. Bộ thu chỉ tự thử lại khi xác nhận hàng
đợi đầy. Mỗi lần thử có `attempt_id` riêng. Các lần bị từ chối trước khi thử lại
có dòng `attempt_rejected`. Xem `terminal` để biết kết quả cuối của từng bình luận.

## Thử nhanh trên phòng TikTok của nhóm

1. Dùng SID mới, đợi **Bộ thu TikTok** báo **Đã kết nối** và hàng chờ trống.
   Nhấn **Tạm ngừng xử lý**, giữ chế độ nhận bình luận mở.
2. Từ ứng dụng TikTok, gửi lần lượt “Bảo hành bao lâu?”, “M220 giá bao nhiêu?”,
   “Giá SP001?”, “M220 còn hàng không?”, “Chốt M220”, “Tỷ số bóng đá hôm nay?”.
   Gửi hai câu hỏi giá cách nhau dưới 15 giây. Đợi từng câu xuất hiện trên bảng.
3. Nếu bộ thu nhận đủ cả sáu câu và không có bình luận khác, phiên avatar sẽ có
   **6 đã nhận, 1 đã gộp, 1 đã lọc và 4 đang chờ**. Hai câu hỏi giá có mã riêng
   và cùng trỏ đến một lượt phát. Thứ tự trả lời dự kiến là chốt đơn, giá, còn
   hàng, bảo hành. Nhấn **Tiếp tục xử lý** và nghe từng lượt qua WebRTC.
4. Để thử khi đầy, đợi hết lượt, tạm ngừng xử lý rồi gửi 11 câu khác ý, thuộc
   danh mục của shop. Khi thấy **10/10** và **Chờ gửi 1**, bấm **Tiếp tục xử lý**
   ngay để câu thứ 11 còn hạn. Kiểm tra bộ thu tự gửi tiếp khi có chỗ, bộ đệm về
   0 và mỗi mã chỉ tạo một lượt. Nếu bộ thu hết giờ, chạy lại trong thư mục mới.

## Evidence và lỗi đĩa

Chế độ Studio không đặt thời lượng dùng JSONL gọn, vẫn tối đa 5 tệp 10 MiB và 20.000 mã mỗi kết nối. Khi đạt giới hạn, bộ thu dừng để bảo toàn bằng chứng. Kiểm tra dung lượng rồi nhấn **Kết nối lại**. Quy cách dòng cố định bên dưới áp dụng cho lượt nghiệm thu có thời lượng.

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

## Checkpoint hiện tại — cập nhật 12/12/2026

Mã đã kiểm `8ba7ea3d42411b6a242c616d7489ccabcf0abe83`, nhánh
`feature/week9-live-graph`. Task1 spec/quality và scoped fix review approved;
Task2 và final whole-branch integration review **PENDING**, chưa push mốc này.
[Milestone](../reports/week9/integration-20261212/README.md) có main 421run/419pass/
2skip (log Task1 cùng source), clone mới 421run/419pass/2skip, native25/mock20/
data15/UI/dryrun10 từ Task1; clone mới data/UI/dryrun10/build/exact pins.
Đây là existing-interpreter reproduction; không phải cài lại dependency mới.
Pack `data/week9` và K9/L9 đã giao, còn mapping/rubric/chấm nội dung/nghe.
Các lệnh sau là runbook lượt **mới**, không phải nhật ký đã gọi dịch vụ.

### Tái lập code không cần gọi dịch vụ

Đã thử clone riêng chính mã tuần9, dùng interpreter tuyệt đối hiện có; không cài
vào môi trường media hoặc sao chép `.env`. Máy khác cần môi trường phụ thuộc
phù hợp; [versions đã quan sát](../reports/week9/task8-checkpoint-20261206/dependencies.json)
không phải lockfile đầy đủ. Chọn đích clone chưa tồn tại:

```bash
git clone --no-hardlinks --no-checkout \
  /home/thaitoan/projects/ai-livestream-sales-agent-week9 /tmp/week9-reproduce-NEW
cd /tmp/week9-reproduce-NEW
git checkout --detach 8ba7ea3d42411b6a242c616d7489ccabcf0abe83
PY=/home/thaitoan/miniconda3/envs/livetalking/bin/python
"$PY" -m unittest discover -s tests -p 'test_*.py' -v
"$PY" tests/week7/check_data.py
node tests/comment_ui_test.js
"$PY" scripts/replay_comments.py --session-id validation-only \
  --input tests/week7/comments_week7.json --dry-run
```

Đọc fixture đã commit, không chạy generator hoặc sửa hash/đáp án để đạt test.
Build graph ở bước sau. Clone code không có asset/private evidence hay tài liệu tích hợp viết sau mã đó; đọc handoff từ nhánh bàn giao. [Clone hiện tại](../reports/week9/integration-20261212/reproduction.json) không chứng minh audible rollback.

### Build và pin graph đúng artifact/source

Mặc định vận hành mới dùng **reviewed_handoff simulated** tại `data/week9`.
Khai báo Quynh review chưa phải độc lập human signoff; đọc coverage trong
[data dictionary](week9_data_dictionary.md). Chạy từ repo/clone; `PY` như trên.
Đổi `NEW` mỗi lượt, giữ mọi lượt lỗi:

```bash
BUILD_ROOT="$PWD/.week9-build/operator-NEW"
mkdir -p "$PWD/.week9-build"
mkdir "$BUILD_ROOT"
"$PY" scripts/build_week9_graph.py \
  --pack data/week9 --source-root data/week9 \
  --artifact-root "$BUILD_ROOT" --profile current_catalog > "$BUILD_ROOT/build.json"
export AGENT_RETRIEVAL_MODE=graph
export AGENT_GRAPH_SOURCE_ROOT="$PWD/data/week9"
export AGENT_GRAPH_VERSION=4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e
export AGENT_GRAPH_ARTIFACT_DIR="$BUILD_ROOT/$AGENT_GRAPH_VERSION"
export AGENT_GRAPH_SOURCE_HASHES='{"catalog":{"raw_sha256":"2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f","lf_sha256":"2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f"},"policy":{"raw_sha256":"eca2d3fe7729a2979a1e1a691bb3131196e6a745557c56dabd9bf4dd204d0323","lf_sha256":"eca2d3fe7729a2979a1e1a691bb3131196e6a745557c56dabd9bf4dd204d0323"}}'
"$PY" - "$BUILD_ROOT/build.json" <<'PY'
import json, os, sys
assert json.load(open(sys.argv[1]))['graph_version'] == os.environ['AGENT_GRAPH_VERSION'], 'unexpected graph version; stop'
PY
"$PY" - <<'PY'
from agent.service import _runtime_graph
g = _runtime_graph()  # exact four configured pins; no provider client/call
print('Graph pins loaded:', g.graph_version)
PY
```

`build.json` phải là JSON thành công; nếu build/parse/load lỗi, dừng trước server,
không tiếp tục bằng cấu hình cũ. Mã ví dụ đã được kiểm offline ở checkpoint.
Graph reviewed có digest cố định
`4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`; build khác digest này phải dừng và điều tra trước dịch vụ.
Đối chiếu [graph identity/source pins](../reports/week9/integration-20261212/graph_identity.json)
và [manifest build thật](../reports/week9/integration-20261212/graph_manifest.json).
Manifest chứa timestamp build; graph bytes/pins mới là identity tái lập.
Graph thiếu/stale/pin sai → error; không đổi sang JSON để gọi là graph thành công.
So baseline phải chọn `AGENT_RETRIEVAL_MODE=json_baseline` rõ ràng và ghi khác biệt.

Technical-fixture fallback chỉ để tái lập mốc cũ: chọn rõ
`--pack tests/fixtures/week9/technical_fixture`, source root cùng thư mục đó,
build/pin riêng để thu graph `efa50620…`; ghi technical_fixture/pending. Không
trộn artifact/source/hash giữa hai pack hoặc dùng fallback thay lượt reviewed.

### Cấu hình riêng cho nghiệm thu thật trên graph mới

Git không mang model/avatar. Đã có identity read-only của model và1101 file avatar
ở [asset summary](../reports/week9/task8-checkpoint-20261206/asset_identity.json).
Nếu cần dùng trong checkout khác trên máy Toản, chỉ sau khi kiểm hash/provision
đúng, tạo liên kết tới nguồn hiện có và chỉ đọc; không ghi đè đích, không cài
vào media env hoặc ghi vào asset gốc. Task8 **không** tạo link/load inference:

```bash
mkdir -p models data/avatars
ln -s /home/thaitoan/projects/ai-livestream-sales-agent/models/wav2lip.pth models/wav2lip.pth
ln -s /home/thaitoan/projects/ai-livestream-sales-agent/data/avatars/wav2lip256_avatar1 data/avatars/wav2lip256_avatar1
```

Lệnh `ln` chỉ áp dụng khi đích chưa tồn tại; nếu có, kiểm tra chứ không xóa/ghi đè.
Symlink không cưỡng chế read-only; người vận hành phải giữ quyền/chế độ chỉ đọc
và không dùng lệnh cập nhật asset. Clone Task8 chỉ kiểm code nên không cần link.

Trong terminal server riêng, nhập khóa qua prompt kín; không sao chép `.env` từ
checkout khác. Preflight trước đó thiếu khóa/server; Task8 không mở server.
Ví dụ sau chỉ chạy khi người vận hành chủ động bắt đầu bài thật có quota:

```bash
export LLM_PROVIDER=gemini
# Giữ LLM_MODEL và LLM_BASE_URL hợp lệ của người vận hành; không giả định model mặc định còn sẵn
read -rs -p 'Gemini API key: ' GEMINI_API_KEY; export GEMINI_API_KEY
read -rs -p 'Viettel TTS token: ' VIETTEL_TTS_TOKEN; export VIETTEL_TTS_TOKEN
read -rs -p 'Comment API token: ' COMMENT_API_TOKEN; export COMMENT_API_TOKEN
mkdir -p .week9-private
umask 077
mkdir .week9-private/acceptance-NEW
mkdir .week9-private/acceptance-NEW/traces .week9-private/acceptance-NEW/receipts
export AGENT_TRACE_DIR="$PWD/.week9-private/acceptance-NEW/traces"
export AGENT_ACCEPTANCE_RECEIPT_DIR="$PWD/.week9-private/acceptance-NEW/receipts"
"$PY" app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Nếu dùng checkout khác thì chọn port không xung đột và cập nhật URL collector/UI.
`config.yaml` vẫn có Edge mặc định: giữ explicit Viettel/hn-leyen ở CLI. TTS
không được suy từ file config chưa invoke. Giữ cùng graph env ở **terminal server**;
collector environment không thay thế server graph env. Mở WebRTC Start/loa, lấy
SID mới từ `/offer` hoặc `document.getElementById('sessionid').value`; không dùng
SID0 trước Start. Giữ server chỉ loopback/LAN tin cậy, không mở Internet mặc định.

Trace thường JSONL là prewrite pending/false, rotate2×10MiB. Receipt riêng của
cùng request mới attests prior write, không tự chứng minh nội dung hoặc audio.
Receipt private0700/0600, không rotate; hard cap đúng 10,000 đã sửa và qua review tại e7d7066. Không dùng cap đó làm kế hoạch lưu
bằng chứng; export/bảo toàn trước khi đầy. Thiếu receipt/fsync lỗi → evidence
unconfirmed, dù speech vẫn có thể tiếp tục. Không xuất raw query/trace/native ID
qua public API/Git/video; clip công khai phải che danh tính/token và trỏ tới
aggregate/log hash thật, private mapping giữ tại nơi riêng.

### Chuẩn bị/nhập/chạy evaluator đúng phạm vi

Chuẩn bị offline không dùng quota, không đi qua nguồn/queue/audio, không tạo
answer thật; dùng output mới:

```bash
"$PY" scripts/evaluate_week9.py \
  --output-dir reports/week9/runs/offline-NEW --variant candidate
"$PY" scripts/evaluate_week9.py \
  --output-dir /private/review-import-NEW --import-run /private/review-staging-run
"$PY" scripts/evaluate_week9.py \
  --output-dir /private/comparison-NEW --import-run /private/reviewed-candidate \
  --compare-baseline /private/reviewed-baseline
```

Giữ run gốc bất biến; staging/import chỉ thêm quan sát thật, reviewer/basis/evidence;
không author signoff Quỳnh. Optional paid path dưới đây **direct-agent text-only**,
không gửi HTTP/TTS/collector, không được ghi LIVE. Cần chủ động cho phép quota,
model/key hợp lệ và cùng retrieval mode đã pin:

```bash
"$PY" scripts/evaluate_week9.py --output-dir /private/direct-agent-NEW \
  --execution-mode services --allow-paid-services --sid fresh-session-id \
  --retrieval-mode graph --case P01 --case knowledge:K9-01 --interval 2
```

Chỉ chọn content subset, không đưa action F/E vào câu hỏi; fail đầu dừng, không
retry ngầm. Retest phải output mới với `--retest-run /private/prior-run` và
`--retest-of prior-attempt-id`, đúng một case, giữ lịch sử cũ. K9/L9 đã tích hợp strict schema; giữ mọi raw rubric. Dùng `knowledge:K9-01` rõ suite; K9-11/12 và toàn bộ L9/F/E bị từ chối ở paid text path. K9-05/09 và L9-08 còn rubric/context conflicts, không đổi gold để chấm đạt. Mẫu số
content gồm mọi attempted eligible case kể cả lỗi/thiếu đáp; F/E, K9 kỹ thuật,
L9, audio/retrieval/latency phải tách. Cặp baseline/candidate giữ toàn bộ planned
cohort và incomplete/mismatch; chưa có chấm/nghe thì không có improvement claim.

### Trình tự nghiệm thu hiện tại

Ngày 07/12 người dùng nói **cả 7 bước manual đều đạt**, có nghe câu TikTok cùng
request trên graph kỹ thuật `efa50620…`/mã `115c04e`. [Xác nhận và aggregate](../reports/week9/integration-20261212/historical_runtime.md)
giữ đúng phạm vi: 1 native receipt SP001 và 2 simulated, dispatcher 7 captures/
6 historical không gửi/1 accepted. Số liệu timing, duration từng soak và video
không được giao; ghi user_reported, không ghi failed hoặc số đo agent. Không
chuyển nghiệm thu này sang graph reviewed `4fd24de8…`.

1. Hoàn tất Task2/final whole-branch review; giữ finding/fix và evidence. Chưa có quyết định push/freeze cho mốc tích hợp này.
2. Quỳnh xác nhận mapping loại trừ, coverage policy và revision rubric K9-05/09, L9-08/L9-01; giữ CSV gốc, version/hash riêng cho bản sửa. Bổ sung báo cáo tác giả còn thiếu hoặc giới hạn tuyên bố.
3. Sau đổi graph, server phải load đúng `data/week9`/artifact/version/hai source pins. Dùng cấu hình model/base URL/key hợp lệ đã có. WebRTC/SID mới, private directory mới.
4. Chạy lượt thật mới: native TikTok → canonical → attempt/request → graph receipt đúng `4fd24de8…` → Gemini → Viettel `hn-leyen` → `wav2lip256_avatar1`; đối chiếu và nghe đủ **cùng request**. Giữ failed/unknown, không replay backlog hay đổi ID để thử lại. Đối chiếu native ≥5 câu có người phối hợp cho graph mới.
5. Chấm riêng 21 core + 10 K9 content, flow/technical/live/audio/retrieval. Không gửi operation prose vào paid path. Retest output mới, suite identity và prior attempt rõ ràng. Pure retrieval/fake-provider tests không phải measured service/human pass.
6. Quỳnh thử hướng dẫn phiên mới, kiểm tra dừng, hủy, mất kết nối, sai phiên bản graph và nghe thật. Ctrl+C dừng bộ thu. Đổi SID hoặc phòng cần chạy lại. Khi hàng đợi đầy, kiểm tra bộ thu tự tiếp tục ngay khi có chỗ và bình luận còn hạn.
7. Trên candidate cuối, ghi hai soak 20–30 phút, 12 timing samples (3 câu ×4 lượt, warm-up/mạng tách), audible rollback và hai demo 5–7 phút có tiếng, lượt 2 sau restart. Xác nhận Dec7 được giữ như user attestation; số đo/video hiện chưa có, graph mới chưa có lượt đo/nghe. Không suy p95/SLA từ 12 mẫu. Ghi manifest, giới hạn và quyết định reviewer/human thực tế trước final freeze; không merge main hay tuyên bố Facebook.
