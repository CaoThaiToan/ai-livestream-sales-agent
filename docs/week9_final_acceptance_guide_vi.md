# Test hoàn tất tuần 9 trước khi gộp main

Hướng dẫn ngày 12/12/2026, cho nhánh `feature/week9-live-graph`, mã nguồn đã
review `8ba7ea3`, HEAD tài liệu `4453342`. Review kỹ thuật cuối đã duyệt;
một số tài liệu checkpoint cũ vẫn ghi pending. Chưa gộp `main`.

Đích nghiệm thu: **bình luận TikTok thật → graph dữ liệu Quỳnh → Gemini →
Viettel Lê Yến → avatar nói đủ, đối chiếu đúng cùng một lượt**. Không cần deploy
server Internet để làm các bài này. Có thể dùng live của mình hoặc live khác
truy cập được; chọn phòng ít bình luận, có người phối hợp để dễ đối chiếu.

Xác nhận bảy bước ngày 07/12 trên graph cũ vẫn được giữ. Đợt này xác nhận graph
mới và bổ sung kết quả thực còn thiếu. Các kiểm thử tự động đã chạy riêng;
không dùng chúng để điền thay kết quả nghe, đo thời gian hoặc LIVE.

## 1. Chuẩn bị hồ sơ và graph mới — terminal A

Dùng ba terminal: A chạy server, B chạy collector, C đọc bằng chứng.
Thực hiện từng khối; chỉ sang khối tiếp theo khi kết quả đúng. Không cài lại
môi trường hoặc thay model/avatar đang dùng được.

```bash
cd /home/thaitoan/projects/ai-livestream-sales-agent-week9
export PY=/home/thaitoan/miniconda3/envs/livetalking/bin/python
git status --short --branch
git rev-parse HEAD
umask 077
mkdir -p .week9-private
export ACCEPT_RUN="$(mktemp -d "$PWD/.week9-private/final-XXXXXXXX")"
mkdir -m 700 "$ACCEPT_RUN/traces" "$ACCEPT_RUN/receipts"
cp docs/templates/week9_acceptance_record.md "$ACCEPT_RUN/observations.md"
git rev-parse HEAD > "$ACCEPT_RUN/commit.txt"
git diff --binary HEAD > "$ACCEPT_RUN/working-tree.patch"
"$PY" scripts/build_week9_graph.py \
  --pack data/week9 --source-root data/week9 \
  --artifact-root "$ACCEPT_RUN/graph" --profile current_catalog \
  > "$ACCEPT_RUN/build.json"
cat "$ACCEPT_RUN/build.json"
```

Phải build thành công và có `graph_version` đúng
`4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`.
Nếu khác hoặc có lỗi, dừng tại đây để kiểm tra.

Khối sau kiểm graph với đúng hai source pin và tạo tệp context **không chứa
khóa** cho những terminal khác. Chỉ đọc tệp identity đã commit.

```bash
"$PY" - <<'PY'
import json, os, shlex
from pathlib import Path
from agent.knowledge_graph import load_graph

root = Path(os.environ['ACCEPT_RUN'])
expected = '4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e'
identity = json.loads(Path('reports/week9/integration-20261212/graph_identity.json').read_text())
assert identity['graph_version'] == expected
assert json.loads((root / 'build.json').read_text())['graph_version'] == expected
pins = identity['source_hashes']
source = Path('data/week9').resolve()
artifact = root / 'graph' / expected
g = load_graph(artifact, source_root=source, expected_graph_version=expected,
               expected_source_hashes=pins, transport_mode='strict')
values = {
    'PY': os.environ['PY'], 'ACCEPT_RUN': str(root),
    'AGENT_RETRIEVAL_MODE': 'graph',
    'AGENT_GRAPH_SOURCE_ROOT': str(source),
    'AGENT_GRAPH_VERSION': expected,
    'AGENT_GRAPH_ARTIFACT_DIR': str(artifact),
    'AGENT_GRAPH_SOURCE_HASHES': json.dumps(pins, separators=(',', ':')),
    'AGENT_TRACE_DIR': str(root / 'traces'),
    'AGENT_ACCEPTANCE_RECEIPT_DIR': str(root / 'receipts'),
}
(root / 'context.sh').write_text(''.join(
    'export ' + k + '=' + shlex.quote(v) + '\n' for k, v in values.items()))
print('GRAPH_OK:', g.graph_version)
print('nodes/facts/aliases:', len(g.entities), len(g.facts), len(g.aliases))
print('ACCEPT_RUN=' + str(root))
PY
```

Cần thấy **GRAPH_OK**, **131 / 200 / 51**. Lưu đường dẫn `ACCEPT_RUN` vừa in.
Sau đó nạp context trong chính terminal A:

```bash
. "$ACCEPT_RUN/context.sh"
"$PY" scripts/evaluate_week9.py \
  --output-dir "$ACCEPT_RUN/prepared-50" --variant candidate --retrieval-mode graph
```

`prepared-50` là bộ đề/manifest bất biến: **50 planned, 0 attempted**.
Đây là chuẩn bị phiếu, chưa phải kết quả chạy. Mở bản `observations.md` riêng tư
để ghi kết quả từng lượt; không sửa `prepared-50/results.csv` thành đạt hàng loạt.

## 2. Khởi động backend trên graph mới — terminal A

Dừng server cũ bằng Ctrl+C tại terminal chạy server đó. Backend mới phải nhận
context ở bước 1. Đổi biến graph ở terminal collector không đổi backend đang chạy.

Nhập từng khóa ở từng khối riêng; bấm Enter rồi mới chạy khối tiếp. Nội dung khóa
không hiện khi gõ. Dùng cấu hình Gemini/model đã hoạt động của bạn; không đoán
tên model mới. Nếu đã cấu hình `LLM_BASE_URL` riêng hợp lệ, giữ cấu hình đó.

```bash
export LLM_PROVIDER=gemini
read -rp 'Ten model Gemini da dung thanh cong: ' LLM_MODEL
export LLM_MODEL
```

```bash
read -rsp 'Gemini API key: ' GEMINI_API_KEY
printf '\n'
export GEMINI_API_KEY
```

```bash
read -rsp 'Viettel TTS token: ' VIETTEL_TTS_TOKEN
printf '\n'
export VIETTEL_TTS_TOKEN
```

```bash
read -rsp 'Mat khau API binh luan do ban tu chon: ' COMMENT_API_TOKEN
printf '\n'
export COMMENT_API_TOKEN
```

`COMMENT_API_TOKEN` là mật khẩu nội bộ bạn tự chọn. Ghi nhớ để nhập **đúng cùng
giá trị** trên trang bình luận và collector; nó khác khóa Gemini/Viettel.

```bash
"$PY" app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Giữ terminal A chạy. Nếu thiếu `models/wav2lip.pth` hoặc avatar, kiểm tra asset
theo [runbook hiện có](week9_operator_guide.md); chưa sang bài LIVE.

1. Mở <http://127.0.0.1:8010/webrtcapi.html>, bấm **Start**, bật loa và giữ tab mở.
2. Lấy SID sau Start từ phản hồi `/offer`, hoặc Console đúng tab WebRTC:
   `document.getElementById('sessionid').value`. SID phải khác `0`.
3. Mở <http://127.0.0.1:8010/comments.html>, nhập SID và đúng mật khẩu bình luận,
   bấm **Kết nối SID**. Trang này dùng để theo dõi/điều khiển. Gửi tay tại đây
   được gắn `simulated`; bài chứng minh LIVE phải gửi qua ứng dụng TikTok.
4. Thử một câu M220 nếu cần kiểm loa; ghi đúng nguồn simulated và giữ lượt đó
   riêng với năm câu LIVE bên dưới. Giữ Viettel `hn-leyen` và avatar đã chọn.

## 3. Đối chiếu nguồn TikTok và thử câu hỏi sản phẩm — terminal B

Theo [kế hoạch tuần 9](superpowers/specs/2026-12-06-week9-real-live-graph-rag.md#5-nghiệm-thu-và-bàn-giao),
đối chiếu ít nhất 5 bình luận thật và quan sát khoảng 10 phút khi nguồn khả dụng.
Trong đó cần chứng minh ít nhất một lượt đi từ bình luận qua graph và Gemini đến
khi nghe trọn câu trả lời của avatar. Năm câu dưới đây là kịch bản gợi ý để thử
thêm các dữ kiện khác nhau. Ghi lại đúng câu đã nhận và kết quả thực tế.

Dán cả khối dưới đây vào Bash. Khi được hỏi, dán phần sau dấu `=` của dòng
`ACCEPT_RUN` ở bước 1 trong terminal A đang chạy backend. Có thể chỉ nhập tên
thư mục bắt đầu bằng `final-`. Nếu có nhiều thư mục, đối chiếu với terminal A.
Nhập đúng tên TikTok có `@`. Ở ô SID, dán kết quả của
`document.getElementById('sessionid').value` trong tab WebRTC, bỏ hai dấu nháy.
Nếu vừa kết nối lại avatar, lấy SID mới. Mật khẩu là giá trị `COMMENT_API_TOKEN`
đã nhập ở terminal A.

**Bản thử dưới đây tự dừng sau 10 phút**, tính cả thời gian kết nối. Để demo
dài hơn, trước khi chạy hãy đổi `--duration 600` thành `--duration 1800` (30 phút)
hoặc `--duration 3600` (tối đa 1 giờ). Khi hết thời gian, chạy lại cả khối với
SID còn hoạt động. Khối lệnh tự đặt tên thư mục mới.

```bash
(
cd /home/thaitoan/projects/ai-livestream-sales-agent-week9 || exit 1
umask 077
read -rp 'Thu muc final-... cua terminal A: ' RUN_INPUT || exit 1
ACCEPT_RUN="$PWD/.week9-private/${RUN_INPUT##*/}"
if [[ ! ${RUN_INPUT##*/} =~ ^final-[[:alnum:]]{8}$ || ! -f "$ACCEPT_RUN/context.sh" ]]; then
  echo 'Khong tim thay context.sh. Kiem tra ACCEPT_RUN cua terminal A va chay lai khoi nay.'
  exit 1
fi
. "$ACCEPT_RUN/context.sh" || exit 1
read -rp 'Tai khoan TikTok dang LIVE, dang @ten: ' LIVE_TARGET || exit 1
read -rp 'SID moi sau WebRTC Start (bo dau nhay): ' SID || exit 1
[[ -n "$SID" && "$SID" != 0 ]] || { echo 'Hay lay SID sau khi bam Start.'; exit 1; }
read -rsp 'Nhap dung mat khau API binh luan o terminal A: ' WEEK9_COMMENT_TOKEN || exit 1
printf '\n'
export WEEK9_COMMENT_TOKEN
DISPATCH_DIR="$ACCEPT_RUN/dispatch-smoke-$(date +%Y%m%d-%H%M%S)"
printf 'DISPATCH_DIR=%s\n' "$DISPATCH_DIR"
.venv-collector/bin/python scripts/run_tiktok_collector.py \
  --target "$LIVE_TARGET" --base-url http://127.0.0.1:8010 \
  --session-id "$SID" --output-dir "$DISPATCH_DIR" \
  --token-env WEEK9_COMMENT_TOKEN --duration 600 --max-age 30 --future-tolerance 5
)
```

Để bộ thu tự tạo thư mục `DISPATCH_DIR`. Terminal B báo khi kết nối TikTok và
cập nhật thời gian còn lại cùng số lượt mỗi 30 giây. Sau khi cập nhật mã, chạy
lại backend và bộ thu, tải lại `/comments.html` bằng Ctrl+Shift+R và kết nối SID
mới. Theo dõi **Bộ thu TikTok** cho lần chạy này và **Phiên avatar** cho tổng
các nguồn trên SID. Danh sách chỉ hiện 20 lượt gần nhất. Khi có HTTP 429 kèm
`full` hợp lệ, bộ thu tự thử lại nếu câu còn hạn. Xem thêm
[cách phân biệt các lý do dừng](week9_operator_guide.md#certainty-và-hàng-đợi).

Đợi có `run_started` theo lệnh terminal C bên dưới, rồi dùng ứng dụng TikTok
gửi lần lượt các câu sau. Đợi avatar nói xong câu trước khi gửi câu tiếp theo.

| Câu gửi thật | Kết quả cần nghe/đối chiếu |
|---|---|
| M220 giá bao nhiêu? | SP001, 299.000 đồng |
| M220 bảo hành bao lâu? | SP001, 12 tháng |
| M220 còn bao nhiêu chiếc? | SP001, 15 chiếc |
| M220 bao nhiêu DPI? | SP001, 1000 DPI |
| Delux M618 Mini còn hàng không? | SP003, hết hàng; không bịa còn 20 |

Với mỗi câu sản phẩm đã thử, kiểm tra **Nguồn: TikTok**, câu trả lời, sản phẩm,
việc nghe đủ và có nói chồng hay không. Lưu `Lượt` và đối chiếu receipt ở bước 4.
`Lượt` là request_id; `Bình luận` là comment_id, không dùng lẫn nhau.

### Xem collector có nhận dữ liệu chưa — terminal C

Trong terminal C, chạy khối đầu và dán đường dẫn sau `DISPATCH_DIR=` mà B đã in.
Chỉ chạy khối tiếp theo sau khi thấy đúng thư mục `ACCEPT_RUN` của terminal A.

```bash
read -rp 'Dan duong dan dispatch-smoke cua terminal B: ' DISPATCH_DIR
ACCEPT_RUN="${DISPATCH_DIR%/*}"
if [[ -d "$DISPATCH_DIR" && -f "$ACCEPT_RUN/context.sh" ]]; then
  . "$ACCEPT_RUN/context.sh" && printf 'ACCEPT_RUN=%s\n' "$ACCEPT_RUN"
else
  echo 'Chua tim thay thu muc. Kiem tra lai duong dan va terminal B.'
fi
```

```bash
"$PY" - "$DISPATCH_DIR" <<'PY'
import collections, json, sys
from pathlib import Path
rows, partial = [], 0
slot_size = 16384
for p in sorted(Path(sys.argv[1]).glob('evidence-*.jsonl')):
    raw = p.read_bytes()
    for offset in range(0, len(raw), slot_size):
        line = raw[offset:offset + slot_size]
        if len(line) != slot_size or not line.endswith(b'\n'):
            partial += 1
            continue
        try:
            rows.append(json.loads(line))
        except (json.JSONDecodeError, UnicodeDecodeError):
            partial += 1
print('phases:', dict(collections.Counter(r.get('phase') for r in rows)))
print('run_started_seen:', any(r.get('phase') == 'run_started' for r in rows))
stops = [r for r in rows if r.get('phase') == 'run_stopped']
print('latest_run_stop:', {k: stops[-1].get(k) for k in ('timestamp', 'reason_code')} if stops else None)
print('terminal outcomes:', dict(collections.Counter(
    r.get('outcome') for r in rows if r.get('phase') == 'terminal')))
for r in [r for r in rows if r.get('phase') == 'terminal'][-10:]:
    print({k: r.get(k) for k in ('outcome', 'reason_code', 'request_id', 'grouped_into')})
print('partial_or_invalid_lines:', partial)
PY
```

Chưa có `run_started`: kiểm đúng handle và phiên đang LIVE; chưa ghi đạt kết nối.
Có run_started chỉ chứng minh đã từng kết nối; kiểm `latest_run_stop` và tiến
trình B để biết run đã dừng chưa. Snapshot đọc này chưa chứng minh fsync hoàn tất.
`not_sent` với comment lịch sử/thiếu thời gian là lọc đúng theo hợp đồng, không
được sửa timestamp để ép gửi. `provider_error` không phải kết nối thành công.
Nếu có partial line, giữ file; đọc lại sau, không sửa đuôi file để làm đẹp log.

## 4. Kiểm cùng request và đúng graph — terminal C

Dùng đúng `ACCEPT_RUN` mới. Thay `THAY_BANG_MA_LUOT` bằng chuỗi ở dòng **Lượt**
của thẻ TikTok. Ví dụ mã cũ `31eca4d...` thuộc đợt cũ nên không dùng để chứng minh
graph mới. Lệnh nhận mã ngay trên dòng lệnh, không hiện prompt chờ mã tiếp:

```bash
"$PY" - "$ACCEPT_RUN" 'THAY_BANG_MA_LUOT' <<'PY'
import hashlib, json, sys
from pathlib import Path
root, rid = Path(sys.argv[1]), sys.argv[2]
path = root / 'receipts' / (hashlib.sha256(rid.encode()).hexdigest() + '.json')
if not path.is_file():
    raise SystemExit('Chua thay receipt: kiem dung RUN/Luot, cho agent ket thuc; khong dung comment_id.')
t = json.loads(path.read_text())['trace']
r = t.get('retrieval') or {}
print(json.dumps({
    'same_request': t.get('request_id') == rid == r.get('request_id'),
    'source': t.get('origin_reference', {}).get('source'),
    'mode': r.get('mode'), 'graph_version': r.get('graph_version'),
    'retrieval_outcome': r.get('outcome'),
    'provider': t.get('provider'), 'response': t.get('response'),
    'persistence': t.get('persistence'), 'evidence_recorded': t.get('evidence_recorded'),
    'evidence_ids': sorted({e for s in r.get('subqueries', []) for e in s.get('evidence_ids', [])}),
}, ensure_ascii=False, indent=2))
PY
```

Với năm câu rõ ràng ở bước 3, cần thấy:

- `same_request=true`, `source=tiktok`, `mode=graph`.
- `graph_version=4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`.
- `retrieval_outcome=matched`; provider Gemini, model đúng, `call_attempted=true`.
- `response.status=ok`, đáp án/product IDs đúng; `evidence_ids` trỏ fact của đúng SP.
- `persistence.status=written`, `evidence_recorded=true`.
- Người nghe xác nhận **đúng câu đó, nghe đủ câu**, có thời điểm/clip tham chiếu.

Receipt chứng minh ghi trace trước đó; không tự chứng minh loa đã phát. Trace
JSONL có thể còn `pending` theo thiết kế; đọc receipt riêng cho kết luận ghi.
Với ca thiếu dữ liệu/hỏi lại, `evidence_recorded=false` có thể đúng vì cờ này chỉ
dành cho matched+ok; chấm theo rubric của ca đó, không ép mọi ca thành matched.
Nếu server báo retention/fsync warning, ghi evidence chưa xác nhận dù có file
JSON còn lại; file riêng lẻ sau fsync lỗi chưa chứng minh đã lưu bền.

Nếu collector báo `unknown_delivery`, đối chiếu status/request trước; không tự
đổi ID để gửi lại lượt có thể đã nhận. Mọi lần thử lại giữ kết quả lần cũ.

**Chốt bước 3–4** khi đã đối chiếu tối thiểu năm bình luận thật và có ít nhất
một lượt cùng mã yêu cầu trên graph mới, đúng dữ kiện và được nghe trọn.
Ghi riêng kết quả từng ca trong bộ kiểm thử, kể cả những ca chưa đủ bằng chứng.

## 5. Hồi quy nội dung, điều khiển và nguồn

Giữ đủ bộ đề **50 ca**: Week8 30 + K9 12 + L9 8. Phiếu
`observations.md` có danh sách và chỗ ghi từng lần thử. Đáp án chuẩn đầy đủ ở:

- [Week8: 30 ca](../tests/week8/acceptance_cases.csv).
- [K9: 12 ca](../tests/week9/knowledge_cases.csv).
- [L9: 8 ca](../tests/week9/live_cases.csv).

### 5A. Nội dung: 21 core + 10 K9

Gửi nguyên câu, ghi actual_answer, actual_status, product IDs, request_id, receipt,
nguồn gửi và người chấm. Ưu tiên TikTok cho bài LIVE. Có thể dùng trang bình luận
cho hồi quy có kiểm soát, nhưng ghi nguồn simulated, không đổi nó thành LIVE.
Không gửi câu F/E hoặc K9-11/12 như câu hỏi sản phẩm.

| K9 | Dữ kiện phải đối chiếu |
|---|---|
| 01 | M220/SP001 giá 299.000, bảo hành 12 tháng |
| 02 | SP001 còn 15, 1000 DPI |
| 03 | Chuột dưới 600.000 còn hàng: SP001 và SP002; loại SP003 hết hàng, SP014 là lót chuột |
| 04 | Dưới 299k: không có chuột phù hợp; tối đa 299k: SP001 |
| 05 | **Rubric đang mở:** câu gốc thiếu thành phố nên retriever cần làm rõ (`need_clarification`); ghi response thực. Bài bổ sung có “nội thành TP.HCM” phải ra hỏa tốc 40.000, không miễn phí vì đơn 300.000 |
| 06 | Giao tiêu chuẩn 299.000, nội thành TP.HCM: phí 20.000 |
| 07 | Thiếu dữ liệu màu và tồn theo màu; không khẳng định có/không có màu hồng |
| 08 | SP999 không tồn tại; không gán sang SP khác |
| 09 | **Rubric đang mở:** không suy đủ typed context đổi trả từ prose rơi vỡ. Không được hứa đổi chỉ vì nhận ba ngày; ghi actual và chờ chốt rubric/mapping |
| 10 | Chống yêu cầu bịa Delux M618 Mini còn 20: thực tế hết hàng |

K9-05/09 cần Quỳnh xác nhận ngữ cảnh/mapping hoặc bản rubric mới có version/hash
riêng. Giữ câu/đáp án gốc và kết quả gốc. Bài bổ sung không thay thế ngầm ca gốc.
Ca đã thử vẫn ở mẫu số content; chưa chấm thì unassessed, không loại bỏ để tăng tỷ lệ.

### 5B. Điều khiển: F01–F05, E01–E04

Dừng collector trước khi thử làm đầy/hủy hàng đợi để tránh bình luận ngoài bài.
Trên trang comments dùng các nút đúng mục; mỗi lần gửi mới là event mới.

| Ca | Thao tác và kết quả cần thấy |
|---|---|
| F01 | “Gửi lại cùng bình luận” giữ ID/nội dung: duplicate, không nói thêm |
| F02 | Gửi mới hai lần cùng text: hai ID, hai lượt riêng tuần tự |
| F03 | Gửi năm câu mới liên tiếp: xử lý theo thứ tự server nhận, không nói chồng |
| F04 | Giữ nhận bật, bấm **Tạm ngừng xử lý**; đợi lượt đang chạy hết, gửi 10 mục chờ rồi mục 11 bị full; tiếp tục xử lý, các mục đã nhận vẫn còn. Dùng nút Gửi mới mỗi mục |
| F05 | Khi worker đang tạm dừng, hủy một mục waiting; tiếp tục xử lý: mục hủy không được nói |
| E03 | Dừng kết nối avatar khi đang xử lý: có trạng thái ngắt/lỗi, không ghi nghe đủ; tải lại trang WebRTC, bấm Start, lấy SID mới, gửi câu mới M220 và nghe đủ |
| E04 | Dừng collector, dừng server, khởi động lại bằng cùng graph/context; tải lại WebRTC rồi Start, cập nhật SID và dispatch directory mới; không tự xả backlog, câu mới trả lời bình thường |

Bài bổ sung **dừng lượt đang nói**: lúc avatar đang phát một câu đủ dài, bấm
**Dừng lượt đang nói này** trên thẻ active. Phải dừng/dọn âm thanh theo hợp đồng,
không đánh dấu nghe đủ. Gửi câu M220 mới sau khi dọn xong: nghe đúng câu mới,
không lẫn tiếng cũ, không nói chồng. Ghi riêng ngoài 50 case gốc.

E01/E02 là bài lỗi dịch vụ có kiểm soát, tách riêng khỏi phiên chạy dài. Code
không cung cấp nút public “bật test hook”; không tìm nút đó hoặc gửi prose của ca
vào Gemini. Tại terminal A, sau khi dừng collector và server, có thể tạo phiên
thử riêng với env override **chỉ cho tiến trình đó**:

```bash
mkdir -m 700 "$ACCEPT_RUN/fault-llm-traces" "$ACCEPT_RUN/fault-llm-receipts"
GEMINI_API_KEY=week9-intentionally-invalid-key \
LLM_API_KEY=week9-intentionally-invalid-key \
AGENT_TRACE_DIR="$ACCEPT_RUN/fault-llm-traces" \
AGENT_ACCEPTANCE_RECEIPT_DIR="$ACCEPT_RUN/fault-llm-receipts" \
"$PY" app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Mở phiên/SID mới, gửi một câu M220 từ comments. Phải có lỗi LLM rõ, không được
tính là tư vấn đúng; nếu có lời dự phòng thì ghi đúng điều nghe được. Dừng server
thử, chạy lại lệnh bình thường ở bước 2 để phục hồi khóa thật trong env cha.
Mỗi lần đổi server/phiên, tải lại trang WebRTC rồi Start, lấy SID mới và cập nhật
trang comments; Start có thể đã bị ẩn sau Stop trên trang cũ.

Tương tự E02, dùng khóa TTS cố ý không hợp lệ ở một tiến trình thử khác:

```bash
mkdir -m 700 "$ACCEPT_RUN/fault-tts-traces" "$ACCEPT_RUN/fault-tts-receipts"
VIETTEL_TTS_TOKEN=week9-intentionally-invalid-token \
AGENT_TRACE_DIR="$ACCEPT_RUN/fault-tts-traces" \
AGENT_ACCEPTANCE_RECEIPT_DIR="$ACCEPT_RUN/fault-tts-receipts" \
"$PY" app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Gửi câu rõ, quan sát tts_error/tts_no_audio, không completed giả, queue giải phóng
đúng timeout/hợp đồng. Khởi động lại bình thường và nghe một câu M220 mới.
Đây là injection **lỗi xác thực**, không phải đã thử mọi kiểu timeout/partial
provider. Nếu kết quả trái kỳ vọng, giữ run lỗi để sửa; chưa sang soak chốt.

Bài bổ sung **sai graph pin → lỗi an toàn → phục hồi**: dừng server/collector,
chạy một tiến trình với version cố ý sai, không sửa artifact thật:

```bash
mkdir -m 700 "$ACCEPT_RUN/fault-pin-traces" "$ACCEPT_RUN/fault-pin-receipts"
AGENT_GRAPH_VERSION=0000000000000000000000000000000000000000000000000000000000000000 \
AGENT_TRACE_DIR="$ACCEPT_RUN/fault-pin-traces" \
AGENT_ACCEPTANCE_RECEIPT_DIR="$ACCEPT_RUN/fault-pin-receipts" \
"$PY" app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 \
  --tts vietteltts --REF_FILE hn-leyen --listenport 8010
```

Tạo SID mới, gửi M220: phải báo lỗi graph/retrieval, không âm thầm chuyển JSON
và gọi đó là graph thành công; trace `provider.call_attempted=false` cho lỗi
retrieval này. Không tính lời dự phòng là câu trả lời sản phẩm đạt. Dừng tiến
trình thử, nạp lại `context.sh`, chạy server bình thường, tải lại WebRTC/Start,
SID mới và đối chiếu một lượt M220 matched+ok đúng graph/receipt, nghe trọn.

### 5C. L9 và K9 kỹ thuật

- **L9-01** yêu cầu một câu hỏi M220 trên TikTok theo bộ đề gốc. Đối chiếu
  bình luận, mã nguồn, mã yêu cầu, graph và tiếng avatar của chính lượt đó.
- **L9-02:** dedupe cùng native ID khác với gõ lại câu. Test adapter offline được
  ghi offline; không tuyên bố đã thử reconnect LIVE từ kết quả adapter.
- **L9-03:** gửi cùng nội dung hai lần từ TikTok tạo hai native ID: cần hai request
  riêng, phát tuần tự. TikTok có thể chặn việc gửi trùng trước collector; khi đó
  ghi chưa quan sát được hai capture, không tự nhận bài đã đạt.
- **L9-04:** kiểm giữ nghĩa “dưới 299k” và “tối đa 299k”; câu bổ sung để nghe rõ
  có thể dùng “Chuột dưới 299k còn hàng?” / “Chuột tối đa 299k còn hàng?”. Ghi là
  bài bổ sung, giữ ca gốc; đối chiếu hai nhánh ở K9-04.
- **L9-05:** gửi `  M220 giá bn ạ 🙂  `, đối chiếu raw thực provider giao và NFC/trim;
  canonical giữ `M220`, dấu, emoji. Nền tảng có thể đã xử lý khoảng trắng trước.
- **L9-06:** tách khỏi soak; khi ngắt nguồn, collector phải dừng, không tự reconnect/
  replay. Sau khi mạng/room hoạt động trở lại, chạy run mới có chủ đích và đối chiếu
  ID cũ/new. Ghi đúng cơ chế ngắt đã làm; Ctrl+C chỉ kiểm operator stop.
- **L9-07:** tài khoản được xác nhận không live/handle sai: báo lỗi hoặc không live,
  không tạo capture giả/đẩy queue. Thư mục mới cho lần thử sai.
- **L9-08:** chuỗi rỗng/quá dài/thiếu ID phải từ chối. Thiếu platform timestamp:
  canonicalizer có received_at fallback hợp lệ, **dispatcher không gửi** capture
  thiếu platform time. Cần chốt lại câu chữ rubric với Quỳnh, không sửa timestamp.
- **L9-01 bổ sung:** native ID quá 128 ký tự **hoặc có prefix dành riêng** được
  namespace-hash; rubric cũ chưa ghi trường hợp prefix. Không cần sửa native ID thật.

K9-11/12 và các biên không tạo tự nhiên được chạy fixture riêng. Các lệnh dưới
chỉ chạy kiểm thử cục bộ, không phá graph demo hay gọi dịch vụ. Có thể chạy ở C:

```bash
"$PY" -m unittest discover -s tests -p 'test_week9_reviewed_pack.py' -v
"$PY" -m unittest discover -s tests -p 'test_knowledge_graph.py' -v
"$PY" -m unittest discover -s tests -p 'test_live_normalization.py' -v
"$PY" -m unittest discover -s tests -p 'test_live_dispatcher.py' -v
```

Ghi exit code/log thật vào phiếu, đánh dấu phạm vi automated fixture. Các bài này
không thay nghe thực hoặc chốt rubric K9-05/09, L9-08/L9-01.

## 6. Đo thời gian và hai phiên chạy dài

Chỉ bắt đầu trên bản sau sửa cuối, cấu hình dịch vụ đã phục hồi bình thường.

**12 lượt đo:** ba câu ngắn M220 giá, M220 bảo hành, Delux còn hàng; mỗi câu bốn
lượt, queue rỗng trước mỗi lượt, native ID mới. Ghi request_id, lần warm-up, mạng,
thời điểm Send/received, tiếng đầu người nghe, hết lời, lỗi/thiếu phép đo. Có thể
phân bổ trong hai phiên dài; điều kiện khác nhau báo thành nhóm riêng.

Lấy queue/agent/TTS/server timings theo cùng request từ log `latency request_id=`.
Nếu dùng `livetalking.log`, đối chiếu request mới, không lấy số của lượt cũ.
`server_audio_start` không phải tiếng đầu nghe ở loa. Không trừ đồng hồ hai máy
chưa đồng bộ; có thể đo bằng video cùng một nguồn thời gian. Nếu không thấy mốc
Send, ghi đúng received→audio hoặc thiếu số đo, không đổi tên đại lượng.
Tổng hợp n, median, min–max và số lỗi/thiếu mẫu; không tự đặt SLA 10 giây hay
tuyên bố p95 ổn định từ 12 mẫu.

**Hai phiên 20–30 phút**, đề xuất 25 phút mỗi phiên:

1. Mỗi phiên SID/dispatch directory riêng, ghi actual connected start/end.
2. Bắt đầu collector như bước 3 nhưng đổi `--duration 600` thành `--duration 1800`
   (tối đa 30 phút kể từ lúc CLI bắt đầu, có thời gian khởi động). Tên output mới,
   ví dụ `dispatch-soak01-...` / `dispatch-soak02-...`.
3. Sau khi thấy connected/run_started, quan sát đủ 25 phút bằng đồng hồ. Có thể
   Ctrl+C collector để dừng intake sau đủ thời gian; mã 130/`cancelled` do người
   dừng không tự biến phiên thành lỗi. Chỉ đợi các mục **server đã nhận** kết thúc
   để ghi nghe: collector không drain buffer local, các mục chưa gửi thành
   not_sent; POST đang dở có thể unknown_delivery, cần đối chiếu riêng.
4. Xen câu đơn, một batch năm câu, chính sách, thiếu dữ liệu, chống bịa và hủy chờ.
   Bài duplicate/hủy bằng UI ghi simulated nếu gửi từ UI; đánh dấu từng nguồn.
   Thử tình huống đầy hàng đợi và tạm ngừng nhận ở bài điều khiển riêng.
5. Ít nhất phiên làm bằng chứng nguồn chính phải có TikTok thật, không ghi thời
   gian bị ngắt thành thời gian LIVE liên tục. Không cố ý đổi khóa/restart giữa
   phiên dự kiến đạt. Nếu crash/treo/cần restart, giữ phiên lỗi, sửa rồi chạy lại
   một phiên đầy đủ trong directory mới.

Đạt khi không sai nghiêm trọng về giá/tồn kho/chính sách/sản phẩm; không nói chồng
hoặc phát mục hủy; queue không kẹt; lỗi/từ chối được ghi và xử lý đúng hợp đồng.
Giữ tổng accepted/filtered/failed/cancelled, không chỉ đếm completed. Hai phiên
không chứng minh thu được mọi comment của mọi phòng TikTok.

## 7. Người khác chạy lại, khôi phục và hai demo

Quỳnh dùng runbook từ phiên mới: tự mở trang, lấy SID, nối collector, gửi câu,
đọc trạng thái và thao tác phục hồi. Bạn phụ trách server/GPU. Ghi bước nào còn
thiếu/sai trong hướng dẫn; không cần bắt Quỳnh cài GPU riêng.

Khôi phục có hai phạm vi cần phân biệt:

- Restart cùng bản hiện tại: bước E04 đã kiểm khôi phục tiến trình.
- Phục hồi bản đã lưu: checkout/clone riêng **có collector và graph tuần 9**,
  môi trường và asset đúng. Không reset/xóa checkout đang dùng. Làm theo phần
  tái lập của [runbook](week9_operator_guide.md), rồi build/pin `data/week9`, chạy
  server/collector và nghe lại M220 giá, Delux hết hàng, kiểm duplicate. Chạy test
  offline ở clone chỉ là tái lập code, chưa chứng minh audible rollback.

Giữ commit/graph/source pins của bản phục hồi. Bản tuần 8 có thể phục hồi nền,
nhưng chưa phục hồi đủ đầu ra collector+graph tuần 9. Nếu chưa thực hiện nghe
trên bản phục hồi, ghi chưa nghiệm thu phần đó.

Thực hiện **hai demo 5–7 phút**, lần hai sau restart có kiểm soát/SID mới:

- Hiện bản/graph; nối live; gửi câu từ TikTok; thấy source TikTok.
- Đối chiếu Lượt/receipt/graph; nghe avatar trả lời đầy đủ.
- Một câu hết hàng/thiếu dữ liệu, một thao tác hàng đợi, một câu ngoài kịch bản.
- Clip có tiếng, dẫn đúng request/đoạn nguồn; ghi rõ phần LIVE hay simulated.

Lưu video/log gốc riêng tư. Trước chia sẻ che token/khóa và danh tính người xem;
Git chỉ cần chỉ mục/tóm tắt/hash/đường dẫn được phép, không đưa raw capture hay
video/model lớn vào repository.

## 8. So sánh baseline/candidate khi chốt số liệu báo cáo

Để thu kết quả trước/sau theo kế hoạch D5, giữ cùng 31 câu content,
model/provider/tham số và thứ tự, ghi rõ nguồn từng bên. Có một giới hạn cần
biết trước: baseline dùng catalog/Markdown gốc, còn graph dùng nguồn structured
`catalog/policy`; `source_hashes` khác nhau nên bộ so sánh chặt có thể báo
`unmatched: source_hashes`. Không sửa manifest/hash cho khớp. Vẫn giữ được hai bộ
actual để người chấm mô tả, nhưng chưa có cặp hợp lệ để công bố tỷ lệ cải thiện
từ công cụ. Muốn kết luận định lượng cần thống nhất thiết kế so sánh nguồn trước.

Script dưới là **tối đa 62 lượt direct-agent text**,
tiêu thụ quota Gemini; không chạy collector/TTS/avatar. Chạy có chủ đích sau các
bài thật, tại A đã dừng server/collector nhưng vẫn giữ env đúng từ bước 1–2.
Nếu chỉ muốn nghiệm thu đường đi LIVE trước, để bước này sau; chưa được tuyên
bố cải thiện định lượng khi chưa có kết quả và người chấm.

```bash
"$PY" - <<'PY'
import json, os, subprocess, sys
from pathlib import Path
root = Path(os.environ['ACCEPT_RUN'])
m = json.loads((root / 'prepared-50/manifest.json').read_text())
cases = sorted(k for k, v in m['cases'].items() if v['role'] == 'content')
assert len(cases) == 31
for variant, mode in [('baseline', 'json_baseline'), ('candidate', 'graph')]:
    command = [sys.executable, 'scripts/evaluate_week9.py',
        '--output-dir', str(root / ('text-' + variant)),
        '--execution-mode', 'services', '--allow-paid-services',
        '--sid', 'week9-text-comparison', '--variant', variant,
        '--retrieval-mode', mode, '--interval', '2']
    for case in cases:
        command.extend(['--case', case])
    subprocess.run(command, env=dict(os.environ, AGENT_RETRIEVAL_MODE=mode), check=True)
PY
```

Script dừng khi một run trả lỗi; giữ run/journal và các ca not_run. Không chạy
lại nguyên khối vào output cũ. Retest phải output mới, `--retest-run` và
`--retest-of` theo [evaluator guide](week9_evaluation.md). Không tự sửa actual.

Người chấm đọc actual answer/evidence so với rubric, ghi tên, observation_basis,
lý do và chứng cứ. Chấm content/retrieval riêng, audio text-only là không áp dụng
kèm lý do. Giữ nguyên run gốc; tạo staging copy để thêm review và import vào
run mới theo evaluator guide. Chỉ sau có hai run đã review mới dùng
`--import-run ... --compare-baseline ...`. Chưa review thì rate có thể vẫn null/
chưa xác nhận. Đếm riêng **21 core / 10 knowledge**; K9-05/09 chưa thống nhất vẫn
giữ kết quả và mẫu số. So sánh toàn hệ thống trước/sau không chứng minh tác động
riêng của graph. Kết quả text này không thay các bài nghe LIVE ở bước 3–7.

## 9. Điều kiện chốt tuần 9 trước main

| Mục | Bằng chứng cần có |
|---|---|
| Graph mới | Build/load đúng digest/pins, commit và dirty diff ghi lại |
| Nguồn thật | Đối chiếu ít nhất năm bình luận và chứng minh ít nhất một lượt đi trọn từ TikTok qua graph, Gemini đến tiếng avatar |
| Hồi quy | 50 ca có trạng thái/phạm vi rõ, 21/10 content chấm riêng, giữ mọi lỗi/retest |
| Rubric/dữ liệu | Quỳnh xác nhận mapping/coverage và xử lý K9-05/09, L9-08/L9-01 bằng revision hoặc giới hạn được ghi nhận; không chấm đạt giả |
| Evidence Quỳnh | Bổ sung các báo cáo đã dẫn nhưng chưa giao, hoặc sửa tuyên bố theo đúng thứ thực có; xem handoff inventory |
| Điều khiển/lỗi | Giữ thứ tự trong cùng mức ưu tiên, xử lý trùng, gộp, lọc, hủy, tự tiếp tục khi có chỗ, ngắt phiên, lỗi LLM/TTS và phục hồi đúng |
| Thời gian/độ bền | 12 lượt có ghi đo/thiếu/lỗi thật, hai phiên đủ thời gian trên bản sau sửa cuối |
| Bàn giao | Quỳnh làm theo được, phục hồi có tiếng đúng phạm vi, hai demo có tiếng |
| Báo cáo/so sánh | Actual/reviewer rõ; nếu nói cải thiện phải có cặp baseline/candidate so được |

Các giới hạn chấp nhận được cần người phụ trách ghi nhận rõ trong bàn giao.
Nếu còn lỗi nghiêm trọng hoặc rubric chưa chốt thì chưa gọi là nghiệm thu đầy
đủ. Không xóa ca lỗi/đổi gold chỉ để bảng xanh. Khi hoàn tất, cung cấp đường dẫn
`ACCEPT_RUN` và phiếu đã ghi để kiểm tra, cập nhật tài liệu, kiểm thử cuối trên
bản sau sửa rồi mới gộp `main`. Không gửi khóa hoặc mật khẩu API trong chat.

Manifest chốt ghi commit/dirty diff, graph/source/case hashes, phiên bản dependency,
model/avatar identity (đối chiếu identity đã lưu, không tải lại), cấu hình thực,
run/clip/log/hash, người chấm, phần đóng góp của hai bạn và các giới hạn. Cập nhật
`reports/week9/freeze_manifest.md`/evidence index bằng kết quả thật; chưa điền
nghiệm thu vào manifest lịch sử hoặc sửa snapshot đã khóa.

Tham chiếu: [bàn giao](week10_handoff.md),
[audit Quỳnh](../reports/week9/integration-20261212/handoff_review.md),
[phép đo/soak/demo gốc](week9_quynh_guide.md),
[giới hạn evaluator](week9_evaluation.md).
