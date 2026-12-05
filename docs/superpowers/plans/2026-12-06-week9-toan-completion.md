# Tuần 9 — Kế hoạch triển khai của Toản để hoàn thiện KOL AI

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bình luận LIVE thật từ phiên được chọn đi tự động qua KG/RAG,
Gemini, Viettel Lê Yến và avatar; hoàn tất nghiệm thu/bàn giao trước tuần10.

**Architecture:** Sidecar nhận TikTok, capture có provenance, POST vào
queue đã có. Graph cục bộ bất biến truy xuất thực thể/quan hệ/fact/policy,
context có evidence cho Gemini; trace riêng gắn request, không đổi media.

**Tech Stack:** Python3.12/môi trường media hiện có; collector venv riêng,
TikTokLive là ứng viên probe và pin sau khi chạy được; graph dùng stdlib
trước, không thêm Neo4j/vector service/model GPU; unittest/aiohttp hiện có.

**Spec:** `docs/superpowers/specs/2026-12-06-week9-real-live-graph-rag.md`.
Đọc cùng `docs/week9_quynh_guide.md` trước thực hiện.

**Trạng thái:** kế hoạch đề xuất ngày06/12, chưa triển khai tuần9. Nền đã
push `f0bcc8e` trên `feature/week8-operator`; mã cuối `edb7807`, suite220.
Các tên file/interface mới bên dưới là thiết kế tương lai, không phải lệnh
đã có để chạy ngay. Ngày D1–D7 chưa tự gán thành ngày lịch học kỳ.

## Global Constraints

- Giữ `answer_question(session_id, question)` trả đúng answer/product_ids/status.
- Giữ avatar wav2lip256_avatar1, Viettel hn-leyen, WebRTC và lifecycle âm thanh.
- API canonical giữ đúng sáu chuỗi, text1–500, IDs≤128, timestamp có múi giờ.
- Giữ10 mục chờ ngoài active, audio timeout120s, dedupe hữu hạn theo SID.
- Chỉ thêm nguồn đã có adapter/test; simulated/replay không biến thành LIVE.
- Không sửa hash/đáp án để xóa lịch sử lỗi, không ghi câu kỳ vọng vào actual.
- Graph không silent fallback thành JSON-success; trace riêng, không mở raw
  event/secret qua API public; không lưu token/cookie trong Git/log công khai.
- Không tự triển khai Facebook hoặc media broadcast thay cho TikTok đang
  thiếu, không hứa mọi phòng live; nếu thử nguồn khác phải ghi quyết định.
- Không deploy Internet mặc định; backend GPU tại máy Toản, LAN tin cậy.
- Không triển khai task tuần9 trong lượt chỉ lập kế hoạch này.

## Review Focus

1. Giao lại sau reconnect, room/SID đổi, ID quá dài hoặc cùng ID khác text:
   Task2/6 phải ổn định identity, ghi conflict và không tự replay backlog.
2. Unknown POST outcome/queue full hoặc pause/SID404: Task6 phải ghi rõ,
   buffer hữu hạn, không đổi ID để retry hoặc tạo avatar tự động.
3. Nguồn stale, edge treo, policy thiếu điều kiện, màu không có: Task3/4
   phải reject build/giữ unknown và truy xuất đúng loại fact.
4. Hai ngưỡng ngân sách trong một câu, named soldout khác gợi ý: Task4
   phải pin từng nhánh và không dựa vào parser chỉ lấy match đầu của baseline.
5. Hai processor thread đồng thời, cancel/late result: Task5/7 phải trace
   đúng request và không đẩy câu/audio sau hủy sang lượt mới.

## 1. Lịch đề xuất và mốc không để trễ

Khoảng37–40 giờ cho Toản, trung bình5–6giờ/ngày; Quỳnh khoảng24giờ theo
guide riêng. Đây là ước lượng phải điều chỉnh theo nguồn thực và lỗi, không
bảo đảm7ngày giải quyết được quyền/khả dụng nền tảng bên ngoài.

| Ngày | Toản thực hiện | Bàn giao Quỳnh | Cổng kiểm tra |
|---|---|---|---|
| D1 | Task0/1, thử TikTok capture-only ngay; bắt đầu contract | Bản baseline, mẫu event đã rà, schema dự kiến, nhật ký nguồn | G1 đạt chỉ khi native ID+text khớp live; có blocker nghĩa là G1 chưa đạt |
| D2 | Task2/3, chốt adapter và build graph | Schema cuối, validator và lỗi mapping | G2: native identity ổn định, graph build có provenance |
| D3 | Task4/5, graph query và nối agent; phần dispatcher | Ví dụ trace/request, lệnh bật graph và baseline | G3: graph offline đúng và TikTok→queue độc lập hoạt động |
| D4 | Task6, ghép bình luận thật tới avatar | Bản đầu cuối và clip/log để Quỳnh chấm | G4: cùng một comment thật→evidence→Gemini→nghe đủ |
| D5 | Task7, hồi quy/sửa lỗi/so trước-sau | Candidate, lỗi đã sửa và cách retest | G5: không còn lỗi giá/kho/policy/audio chặn |
| D6 | Task8, hai phiên20–30phút sau sửa cuối | Log/trace/phiếu đo, runbook thật | G6: hai phiên đạt; lỗi/restart giữa phiên giữ riêng |
| D7 | Quay lui bản mới,2diễn tập, commit/manifest/gói bàn giao | Hình/clip/số liệu/giới hạn/đóng góp sẵn cho báo cáo | G7: baseline và đầu ra chính được phân biệt, tuần10 không còn lần thử cốt lõi chưa làm |

Nếu G1 chưa qua cuối D1: thử phiên phối hợp khác hoặc chẩn đoán điều kiện
kết nối ngay, ghi nguyên nhân; tiếp tục graph độc lập. Không để cuối tuần
mới phát hiện không nhận được bình luận thật. Nếu G4 chưa qua D4, coi là
rủi ro chặn mục tiêu và ưu tiên giải quyết, cắt UI trang trí/nguồn thứ hai.

Khi G1 blocked có thể làm graph và fake-provider tests độc lập, nhưng mapping
field native/nguồn thật vẫn tạm thời, chỉ khóa sau khi kiểm event thật.
Thời lượng task là effort ước lượng, có thể chồng ngày khi dùng hỗ trợ
triển khai song song; D2 có nhiều việc nhất. Nếu Toản làm tuần tự toàn bộ,
cần thêm buổi hoặc điều chỉnh lịch ngay D1, không bỏ test để ép đủ7ngày.

## 2. Bản đồ tệp và interface dùng chung

Tên mô-đun có thể gộp khi quá nhỏ, nhưng không trộn capture/social vào lớp
avatar hoặc để service.py gánh cả graph builder lẫn kết nối nguồn.

| Tệp dự kiến | Trách nhiệm |
|---|---|
| `collectors/contracts.py`, `normalize.py` | CaptureEvent, native identity, timestamp/text normalization và payload sáu trường |
| `collectors/tiktok.py` | Biên TikTokLive, nhận comment/connection, không gọi agent/avatar |
| `collectors/dispatcher.py` | Buffer, authenticated POST, outcome ledger, dừng có kiểm soát |
| `scripts/probe_tiktok_comments.py`, `run_tiktok_collector.py` | CLI capture-only và CLI gửi vào SID đang có |
| `requirements-collector.txt` | Dependency collector tách môi trường, pin bản đã thử |
| `agent/knowledge_graph.py`, `graph_retriever.py` | Nạp/kiểm snapshot và truy xuất fact/edge/policy thực |
| `agent/retrieval.py`, `trace.py` | Mode baseline/graph và trace theo request |
| `scripts/build_week9_graph.py`, `evaluate_week9.py` | Build tái lập và đánh giá bộ cố định, không tự chấm đã nghe |
| `agent/service.py`, `llm.py` | Đưa context truy xuất vào Gemini và gắn trace tường minh |
| `server/comment_queue.py`, `web/comments.js` | Thêm nguồn đã thực hiện, hiển thị nhãn nguồn; giữ hành vi cũ |
| `docs/week9_operator_guide.md`, `reports/week9/` | Runbook, từng lần thử, issues và manifest thực |

Interface đề xuất khóa tại Task2/3, tương thích dữ liệu Quỳnh:

```python
@dataclass(frozen=True)
class CaptureEvent:
    capture_id: str
    platform: str
    native_live_id: str
    native_comment_id: str
    raw_text: str
    received_at: str
    platform_created_at: str | None
    collector_version: str

def canonicalize(event: CaptureEvent, session_id: str) -> dict[str, str]: ...
# đúng sessionid/source/live_id/comment_id/text/created_at; lỗi có mã rõ

def build_graph(inputs_dir: Path, output_dir: Path) -> BuildManifest: ...
def load_graph(artifact_dir: Path) -> KnowledgeGraph: ...

@dataclass(frozen=True)
class RetrievalResult:
    product_ids: tuple[str, ...]
    context_text: str
    evidence_ids: tuple[str, ...]
    traversed_edges: tuple[dict, ...]
    rules_applied: tuple[dict, ...]
    source_version: str
    graph_version: str | None
    mode: str
    outcome: str

def retrieve(question: str, *, mode: str, graph: KnowledgeGraph | None) -> RetrievalResult: ...
def answer_question_with_trace(session_id: str, question: str, *, request_id: str) -> tuple[dict, dict]: ...
def answer_question(session_id: str, question: str) -> dict: ...
```

BuildManifest/KnowledgeGraph là kiểu nội bộ định nghĩa trong knowledge_graph.py,
chứa snapshot hash, node/fact/alias indexes, nguồn và build version. Wrapper
answer_question vẫn ba trường; helper trả trace cho llm.py, không cho client.

## Task 0 — Giữ bản nền và chuẩn bị môi trường (D1, khoảng2giờ)

**Files:** worktree/venv mới, `.gitignore`, `.env.example` nếu cần biến tên
mới; không chép .env thật hoặc model vào Git.

**Consumes:** nền f0bcc8e/edb7807, bộ data/ca hiện có.
**Produces:** nhánh tuần9 riêng, lệnh test baseline, môi trường collector riêng.

- [ ] Xác nhận HEAD/status sạch và origin đã chứa nền; dùng worktree tách
  `feature/week9-live-graph` từ nền đã push, không checkout đè server đang chạy.
- [ ] Liên kết model/avatar đọc dùng lại, dùng Python media hiện cài;
  collector venv riêng. Chưa cài dependency mới vào venv media.
- [ ] Chạy baseline unit + mock + check_data, lưu log/commit/hash trong run mới;
  kỳ vọng suite hiện220, mock20, dữ liệu15; nếu mã đổi thì ghi count thực.
- [ ] Thêm ignore cho capture private/build/runtime log lớn; kiểm không lộ
  secret. Chốt biến tên, không giá trị: collector target/SID/base URL/token,
  AGENT_RETRIEVAL_MODE và graph artifact path.
- [ ] Commit setup cần thiết cùng task đầu sử dụng; không commit worktree/venv.

## Task 1 — Chứng minh nhận TikTok thật trước (D1, khoảng4giờ)

**Files:** create `collectors/tiktok.py`, `scripts/probe_tiktok_comments.py`,
`requirements-collector.txt`, `tests/test_tiktok_probe.py`.
**Consumes:** một @handle/URL của phiên đang live được chọn, môi trường riêng.
**Produces:** capture-only JSONL/private + report an toàn, có native ID/text.

- [ ] Viết test fake provider event: target hợp lệ; chưa live; disconnect;
  comment có ID/text; non-comment không đi agent; timeout probe có hạn.
  Run `python -m unittest tests.test_tiktok_probe -v`, thấy fail đúng phần thiếu.
- [ ] Kiểm tài liệu/API thực của bản TikTokLive cài trong môi trường riêng;
  pin bản đó. Xác nhận đường lấy room ID/comment ID/time, không đoán field.
- [ ] Implement probe `--target --duration 600 --output-dir` (thư mục mới);
  không import app/torch, không có POST hoặc Gemini/Viettel trong probe.
- [ ] Chạy test xanh, sau đó probe thật có người phối hợp; đối chiếu≥5
  bình luận/~10phút nếu nguồn khả dụng. Giữ cả connection failure, không
  bỏ qua lỗi để báo “đã nhận” chỉ vì client connect thành công.
- [ ] G1 đạt khi có ID+text thật khớp nguồn. Nếu blocked, lập issue điều
  kiện/kết nối, thử phiên khác có chủ đích; graph/data vẫn làm độc lập.
- [ ] Commit `feat: add bounded TikTok capture probe` với test/report đã rà.

## Task 2 — Chuẩn hóa identity và hợp đồng queue (D2, khoảng4giờ)

**Files:** create `collectors/contracts.py`, `normalize.py`,
`tests/test_live_normalization.py`; modify `server/comment_queue.py`,
`tests/test_comment_queue.py`, `tests/test_comment_http.py`, tài liệu API.
**Consumes:** CaptureEvent ở Task1 và six-field API hiện tại.
**Produces:** canonicalize(), nguồn tiktok được nhận khi có SID hợp lệ.

- [ ] Viết tests literal cho NFC/dấu/phủ định/model/299k, text rỗng/501 ký
  tự, timestamp provider thiếu, ID dài, ID giống nhau qua reconnect, cùng
  text ID mới, cùng ID text xung đột và room khác. Quan sát đỏ.
- [ ] Chốt capture riêng và schema Quỳnh; platform time thiếu dùng received_at
  cho created_at nhưng giữ timestamp_basis trong capture, không tự bịa.
- [ ] Implement mapping IDs ổn định có namespace/version SHA256 khi cần;
  raw giữ nguyên, canonical chỉ NFC/trim. Ghi conflict trước khi submit.
- [ ] Chỉ thêm source=tiktok vào validator runtime; không thêm facebook khi
  chưa có adapter. Replay fixture vẫn chỉ simulated/replay, source thật
  không được hợp thức hóa bằng đổi nhãn script cũ.
- [ ] Tests source isolation/auth/limits/dedupe xanh và suite hiện có xanh.
  Không sửa giới hạn10/120 hoặc response accepted/duplicate để khớp test mới.
- [ ] Commit `feat: normalize native live comments for authenticated queue`.

## Task 3 — Build graph có provenance từ gói Quỳnh (D2, khoảng5giờ)

**Files:** create `agent/knowledge_graph.py`, `scripts/build_week9_graph.py`,
`tests/test_knowledge_graph.py`; inputs `data/week9/*` từ Quỳnh, dictionary.
**Consumes:** entities/facts/aliases/knowledge_sources chốt tại D2.
**Produces:** build_graph()/load_graph(), artifact bất biến và BuildManifest.

- [ ] Viết tests ID trùng/edge treo/source hash sai/price kiểu sai hoặc âm,
  alias nhập nhằng, thiếu provenance và policy mất điều kiện; quan sát đỏ.
- [ ] Thêm K9-12: giá SP002 đúng kiểu/đúng hash nhưng gắn SP001 phải bị
  từ chối. Resolver tra productID+field hoặc pointer gắn snapshot, đối chiếu
  subject/value thật, không coi selector không rỗng là provenance đã đúng.
- [ ] Chốt required-fields theo policy kind với Quỳnh: free_shipping phải
  có delivery_type=standard, comparator>=, threshold300000; express phải có
  vùng nội thành và fee40000; return phải có days7, lỗi nhà sản xuất,
  yêu cầu hộp/phụ kiện/quà tặng nếu có và loại trừ hư hại. Fixture bỏ một
  điều kiện phải lỗi; source clause/reference được rà để không suy từ tên.
- [ ] Implement validator/build stdlib: JSON snapshot + adjacency indexes,
  typed fact/đơn vị, source selector/hash, build/normalization version.
  Sort ổn định để cùng nguồn/cùng version có cùng content hash; thời điểm
  build nằm manifest riêng, không làm thay content hash.
- [ ] Không tạo cạnh màu=false từ field thiếu. PolicyClause mang điều kiện
  và quan hệ áp dụng; graph dữ liệu không chỉ là file ảnh/sơ đồ.
- [ ] Build gói Quỳnh vào thư mục mới, load lại kiểm hash, trả lỗi rõ nếu
  artifact stale/thiếu, không nạp nửa gói. Chạy tests xanh, Quỳnh rà mapping.
- [ ] Commit importer, schema và snapshot nhỏ đã rà; runtime/index lớn giữ
  ngoài Git nếu có, manifest ghi cách tái tạo.

## Task 4 — Truy xuất graph thực và context bằng chứng (D3, khoảng6giờ)

**Files:** create `agent/graph_retriever.py`, `agent/retrieval.py`,
`tests/test_graph_retriever.py`, `tests/test_retrieval_modes.py`.
**Consumes:** KnowledgeGraph từ Task3; fixed cases tuần8/K9.
**Produces:** retrieve() → RetrievalResult, json_baseline/graph phân biệt.

- [ ] Viết tests SP001 giá299000/kho15/1000DPI/bảo hành12; SP003/SP012
  hết hàng còn truy vấn được; recommendation chỉ stock>0; mousepad≠mouse.
- [ ] Viết tests `<299000` không có, `<=299000` SP001, `<600000` còn hàng
  đủ SP001/SP002; K9-04 hai subquery giữ hai điều kiện. Quan sát test đỏ.
- [ ] Tests policy: đúng300k free standard, hỏa tốc40k; đơn299k nội thành
 20k; đổi7ngày kèm điều kiện/loại trừ; missing color/unknownID/mơ hồ.
- [ ] Implement resolve aliases/IDs/category, duyệt edges và fact thật,
  evaluator điều kiện và truy xuất policy đúng; context chỉ từ evidence
  lấy ra, có IDs/selector. Không gọi selector cũ rồi trang trí graph IDs.
- [ ] Baseline giữ selector JSON cũ riêng; graph build lỗi/mismatch báo
  retrieval error, không âm thầm dùng JSON rồi ghi graph-success.
- [ ] Tests xanh và mỗi ca có evidence/path assertions, không chỉ answer.
  Commit `feat: retrieve grounded product and policy evidence from graph`.

## Task 5 — Nối Gemini và trace đúng request qua thread (D3–D4, khoảng3giờ)

**Files:** create `agent/trace.py`, `tests/test_retrieval_trace.py`;
modify `agent/service.py`, `llm.py`, các test agent/speech liên quan.
**Consumes:** RetrievalResult, datainfo `_timing.request_id` hiện có.
**Produces:** answer_question_with_trace(), legacy wrapper, trace JSONL riêng.

- [ ] Test wrapper đúng ba trường/statuses; ID ngoài retrieved set bị từ
  chối; hai thread/request song song không trộn trace; missing/stale source
  không ghi success; late result sau cancel không phát lời. Quan sát đỏ.
- [ ] Implement helper nhận request_id tường minh; llm_response truyền ID
  trong processor thread, giữ callback/error/cancel/TTS hiện tại. Không
  global last_trace; context chỉ set ở queue worker không đủ qua thread mới.
- [ ] Trace có query/capture reference nếu biết, entities, fact/edge/luật,
  versions/hashes, actual context hoặc ref/hash, mode/outcome/reason và timing.
  Trace lỗi không làm treo pipeline nhưng không chấm evidence đạt nếu thiếu.
- [ ] Chạy test xanh, một câu graph qua Gemini thật có cấu hình sẵn và nghe
  avatar để kiểm integration; ghi quota/mode/answer/trace, không dùng mock
  để khẳng định dịch vụ thật. Commit module/changes sau kiểm.

## Task 6 — Dispatcher và lượt thật xuyên suốt (D3–D4, khoảng4giờ)

**Files:** create `collectors/dispatcher.py`, `scripts/run_tiktok_collector.py`,
`tests/test_live_dispatcher.py`; modify `web/comments.js` nếu cần nhãn nguồn;
create phần runbook nguồn trong `docs/week9_operator_guide.md`.
**Consumes:** CaptureEvent/canonicalize(), authenticated existing API+SID.
**Produces:** capture→submission/request ledger, CLI start/stop/status có hạn.

- [ ] Test 202accepted/200duplicate, 429full/409pause-busy, 404SID mất,
  timeout unknown-delivery, queue local đầy, log disk đầy, room/SID đổi,
  stop/reconnect không tự dồn backlog. Fake HTTP ở biên, queue thật khi cần.
- [ ] Test redirect không chuyển bearer, baseURL userinfo/query/fragment
  bị từ chối, response>64KiB/sai schema/cụt, 2xx hỏng hoặc server đã nhận
  nhưng mất response thành unknown_delivery, không tự gửi lại; 401/403 dừng.
- [ ] Implement buffer≤50, timeout POST10s, evidence segments append-only
  ≤5×10MiB/run; dừng trước khi ghi đè segment cũ hoặc hết chỗ và báo rõ.
  Test đạt cap/disk-full vẫn giữ bằng chứng trước; diagnostic rotate tách
  riêng nếu cần. Không automatic retry; giữ event identity cho
  thao tác retry có chủ đích. Ghi mọi outcome, không gọi buffered=delivered.
- [ ] CLI nhận target, baseURL, sessionID, outputdir mới và token-env;
  chỉ loopback/LAN được người vận hành chọn, không in secret vào args/log.
  404 dừng dispatch; operator tạo SID mới/run mới, không tự tạo avatar.
- [ ] Giữ UI gửi tay nhãn simulated; record TikTok có nhãn source thật,
  không dựng dashboard mới để giải quyết việc CLI đã làm được.
- [ ] Chạy test xanh; mở live chọn, gửi câu thật qua ứng dụng TikTok và
  lưu chuỗi source ID→request→graph trace→answer→nghe đủ. G4 mục tiêu D3,
  muộn nhấtD4. Commit sau full-suite và review biên nguồn/hàng đợi.

## Task 7 — Công cụ đánh giá và sửa hồi quy (D5, khoảng5giờ)

**Files:** create `scripts/evaluate_week9.py`, `tests/test_week9_evaluation.py`,
run artifacts `reports/week9/runs/<id>/`, `issues.md`, knowledge/live validation.
**Consumes:** 21ca nội dung,9thao tác tuần8, K9/L9; helper trace hoặc run records.
**Produces:** bảng lần thử nguyên gốc và summary kiểm được mẫu số/phiên bản.

- [ ] Tests không ghi đè run, cùng case attempt khác giữ cả lỗi, giữ
  not_run/not_observed, loại F/E và K9 kỹ thuật khỏi content accuracy;
  lỗi dịch vụ không bị loại khỏi số lượt đầu-cuối; quan sát đỏ.
- [ ] Implement runner offline/dịch vụ thật tách cờ rõ. Mặc định không gọi
  API trả phí; CLI gọi thật cần operator chủ động. Không tự điền audio full
  từ completed. Ghi mode/source/hash/model và request/evidence nếu có.
- [ ] Chạy baseline/candidate trên cùng snapshot/câu hỏi/settings; kết luận
  whole-system trước/sau nếu còn khác prompt/context/errorlogic, không gọi
  ablation riêng graph. Báo improved/unchanged/regressed cùng ví dụ thật.
- [ ] Cùng Quỳnh chạy lại30 và K9/L9 theo từng mode hợp lệ. Sửa lỗi chặn,
  thêm regression test trước sửa; commit sau mỗi cụm và retest ca liên quan.
- [ ] Thử lỗi LLM/TTS/noaudio, stop/cancel/disconnect/restart với cách tạo
  lỗi ghi rõ. Nếu thêm hook thì local-only, defaultoff, không endpoint công
  khai, test không chạy ngoài môi trường thử; không cần mở hook chỉ để
  đổi nhãn biến thể cấu hình cũ thành ca đã thử literal.

## Task 8 — Ổn định, chạy lại được và bàn giao (D6–D7, khoảng4–6giờ)

**Files:** `docs/week9_operator_guide.md`, `docs/week10_handoff.md`,
`reports/week9/freeze_manifest.md`, evidence index và run/soak/rollback riêng.
**Consumes:** ứng viên qua G4/G5, trace và kết quả Quỳnh.
**Produces:** ứng viên cuối đã thử, tài liệu chạy lại và đủ dữ kiện viết báo cáo.

- [ ] Chạy full suite/mock/data/graphbuild/dryrun, ghi count thực và hash;
  không cố định220 khi suite đã mở rộng. Review độc lập trước freeze/push.
- [ ] Hai phiên20–30phút sau sửa cuối, ít nhất bằng chứng LIVE cho nguồn
  chính; 12mẫu câu ngắn theo protocol kế thừa, n/median/min–max và audio
  nghe tách server. Không cố restart/đổi khóa trong phiên dự kiến đạt.
- [ ] Quỳnh làm theo runbook từ phiên mới; sửa bước thiếu. Kịch bản dừng
  có kiểm soát, đổiSID, collector404, graphstale, khôi phục dịch vụ rõ.
- [ ] Clone/checkout riêng bản tuần9 gồm code+graphmanifest; nạp artifact
  theo hash, cấu hình secret cục bộ, reuse assets rõ; chạy test và nghe
  giá/hết hàng/duplicate. Muốn nói khôi phục nguồn thật thì thử collector
  thật trên checkout đó, không lấy rollback nền tuần8 thay phần tuần9.
- [ ] Hai lượt diễn tập5–7phút (lượt2sau restart), video có tiếng/case
  ngoài kịch bản; tệp công khai che token/danh tính, clip dẫn tới log thật.
- [ ] Manifest: code commit, dirty state, source/graph/case hashes,
  dependencies, model/avatar/voice, từng platform/mode đã thử, issue mở,
  evidence paths, contribution. Code thay sau freeze cần mốc mới và retest.
- [ ] Commit/push nhánh tuần9 đã kiểm, gói tuần10 gồm kiến trúc thực,
  phương pháp/dữ liệu, kết quả, hình/clip, hạn chế và đóng góp. Không tự
  merge main hoặc tuyên bố cả Facebook khi chưa thử.

## 3. Điều kiện nói hoàn thiện đồ án về kỹ thuật

- [ ] Một bình luận thật từ live đang chọn được nhận tự động, đúng ID/text.
- [ ] Payload→request→graph evidence→Gemini→TTS→avatar nối cùng lượt và nghe đủ.
- [ ] Graph truy xuất thực và có nguồn; missing/ambiguous/anti-hallucination đạt.
- [ ] Queue/dedupe/controls/error/recovery giữ đúng; không lỗi dữ kiện/audio chặn.
- [ ] Hồi quy/chạy dài/quay lui/runbook/video/manifest có bằng chứng đúng version.
- [ ] Quỳnh bàn giao phần dữ liệu/chấm/bằng chứng, Toản đối chiếu bản tích hợp.
- [ ] Nguồn/mode/giới hạn hiện rõ; chưa có LIVE hoặc KG thật thì chưa đạt mục tiêu.

Không dùng con số test cao hoặc video dựng để thay hệ thống chạy. Tuần10
viết báo cáo từ sản phẩm và số liệu đã kiểm chứng; nếu còn blocker phải
ghi trạng thái thật và xử lý, không đổi mô phỏng thành kết quả LIVE.
