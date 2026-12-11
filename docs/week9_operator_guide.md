# Tuần 9 — vận hành nguồn TikTok và dispatcher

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
6. Quỳnh thử runbook phiên mới; kiểm stop/cancel/disconnect/stale pins/controlled recovery và nghe thật ở môi trường vận hành. Ctrl-C intake không drain backlog; SID/room khác cần run mới. Chỉ intentional restart, không auto retry.
7. Trên candidate cuối, ghi hai soak 20–30 phút, 12 timing samples (3 câu ×4 lượt, warm-up/mạng tách), audible rollback và hai demo 5–7 phút có tiếng, lượt 2 sau restart. Xác nhận Dec7 được giữ như user attestation; số đo/video hiện chưa có, graph mới chưa có lượt đo/nghe. Không suy p95/SLA từ 12 mẫu. Ghi manifest, giới hạn và quyết định reviewer/human thực tế trước final freeze; không merge main hay tuyên bố Facebook.
