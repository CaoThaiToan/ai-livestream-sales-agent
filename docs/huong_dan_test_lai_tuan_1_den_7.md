# Hướng dẫn kiểm thử lại tuần 1–6 và kiểm tra tiến độ tuần 7

Ngày đối chiếu: 01/12/2026. Máy Toản: Ubuntu/WSL, Conda `livetalking`.

## 1. Bản cần dùng và kết quả đã xác minh

Dùng repo `~/projects/ai-livestream-sales-agent`, nhánh `feature/week6-integration`, commit `7754274`. Đây là bản đã ghép tuần 5–6 của Toản với Quỳnh. Không cần quay về nhánh tuần 3 hoặc tuần 4 để thử lại chức năng cũ.

Lượt kiểm tra ngày 01/12 đạt 48/48 test tự động, 20/20 câu mock; dữ liệu khớp bản bàn giao. CUDA hoạt động trên RTX 5060 Laptop, model Wav2Lip và avatar mẫu có sẵn. [Bằng chứng chạy lại](../reports/retest-20261201/).

Tại thời điểm rà soát trước đợt push ngày 01/12, bản tích hợp còn lưu cục bộ và chưa có nhánh tương ứng trên GitHub. Hai commit Quỳnh trên GitHub đã nằm trong lịch sử bản này. Chưa chạy lại Gemini/TTS thật hoặc nghe avatar trong lượt kiểm tra này.

Tuần 7 **chưa hoàn tất**. Xem [rà soát tuần 7](week7_readiness_review.md). Tiếp tục dùng nền tuần 5–6 cho các bước dưới.

## 2. Tuần 1–2: kiểm tra lại yêu cầu và sơ đồ

Hai tuần này kiểm tra tài liệu, không có lệnh phần mềm riêng. Đối chiếu phiếu báo cáo đã nộp và kế hoạch 3 tuần cuối trong thư mục `Đồ án chuyên ngành`:

- Mục tiêu hiện hành: nhận câu hỏi/bình luận → tra cứu danh mục/chính sách → Gemini → tiếng Việt qua TTS → avatar LiveTalking trên trình duyệt.
- Công nghệ đang dùng: LiveTalking, Wav2Lip/avatar mẫu, WebRTC, Gemini, Edge TTS, dữ liệu JSON và chính sách Markdown.
- Phân công đúng: Toản phụ trách hạ tầng/avatar/tích hợp; Quỳnh phụ trách dữ liệu/tiêu chí/đánh giá.
- Sơ đồ ghi đúng phần kế thừa và phần nhóm phát triển; tra cứu JSON chưa phải Knowledge Graph/GraphRAG. Kế hoạch 3 tuần cuối thay thế các kế hoạch cũ về tuần 7–10.
- Bộ nhớ hội thoại nhiều lượt, collector social, phát ngược lên social, tự giới thiệu định kỳ và avatar tự huấn luyện chưa phải kết quả đã hoàn thành của bản này.

Lưu ghi chú nếu báo cáo cũ mô tả chức năng dự kiến như đã thực hiện. Chưa có phiếu gốc trong repo để tự xác minh lại nội dung hai tuần đầu; lịch sử hội thoại ghi bạn đã xác nhận hoàn thành nghiên cứu.

## 3. Chuẩn bị terminal và thư mục cho lần thử

Mở terminal trên máy Toản:

```bash
cd ~/projects/ai-livestream-sales-agent
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
git status --short --branch
git log -1 --oneline
python --version
```

Đối chiếu nhánh `feature/week6-integration` và commit nền `7754274`. File hướng dẫn/bằng chứng mới có thể xuất hiện ở trạng thái untracked; không cần xóa hoặc reset. Nếu xuất hiện sửa mã mà bạn chưa rõ nguồn, giữ nguyên để đối chiếu trước khi test.

Tạo thư mục mới để giữ lịch sử mỗi lần chạy; tiếp tục dùng terminal này cho các lệnh có `$RETEST_DIR`:

```bash
RETEST_DIR="reports/retest-manual-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$RETEST_DIR"
git rev-parse HEAD > "$RETEST_DIR/commit.txt"
cp reports/retest-20261201/manual-acceptance-template.csv "$RETEST_DIR/manual-acceptance.csv"
```

Phiếu có **39 ca chưa chạy**: 29 ca nền + 10 ca bổ sung. Nó bao phủ trực tiếp cả 15 mã sản phẩm, thêm mã lạ, câu mơ hồ, yêu cầu bịa dữ liệu và các điều kiện chính sách. Chưa thử thì giữ `not_run`/`not_observed`.

## 4. Tuần 3: môi trường và dữ liệu

Chạy:

```bash
nvidia-smi
python -c "import torch; print('PyTorch:', torch.__version__); print('CUDA:', torch.cuda.is_available()); print('GPU:', torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'unavailable')"
```

Kỳ vọng máy hiện tại thấy RTX 5060 Laptop và `CUDA: True`. Không đổi/cài lại thư viện chỉ vì số phiên bản khác báo cáo cũ; quan trọng là CUDA và demo hoạt động.

Kiểm tra dữ liệu tuần 3; dán nguyên khối từ `python` tới `PY` vào terminal:

```bash
python - <<'PY'
import csv, json
from collections import Counter
from pathlib import Path
from agent.catalog import ProductCatalog

catalog = ProductCatalog()
products = catalog.get_all_products()
assert len(products) == 15
assert {p['id'] for p in products} == {f'SP{i:03}' for i in range(1, 16)}
assert all(p['data_type'] == 'simulated' for p in products)
assert all(type(p['price_vnd']) is int and p['price_vnd'] >= 0
           and type(p['stock']) is int and p['stock'] >= 0 for p in products)
assert {p['id'] for p in products if p['stock'] == 0} == {'SP003', 'SP012'}
with Path('tests/questions_week3.csv').open(encoding='utf-8-sig') as f:
    questions = list(csv.DictReader(f))
assert len(questions) == 20
assert all(q['expected_status'] and q['must_include'] for q in questions)
assert catalog.get_policy()
comments = json.loads(Path('data/mock_comments.json').read_text())
keys = {(c['source'], c['platform'], c['live_video_id'], c['comment_id']) for c in comments}
assert len(comments) == 7 and len(keys) == 6
print('PASS: 15 sản phẩm, 13 còn hàng, SP003/SP012 hết hàng; có chính sách.')
print('PASS: 20 câu hỏi, nhóm:', dict(Counter(q['group'] for q in questions)))
print('PASS: 7 bình luận mẫu, 6 khóa duy nhất; chưa chứng minh chống trùng runtime.')
PY
```

Nếu hiện `Traceback`/`AssertionError`, giữ toàn bộ lỗi. Mở `data/products.json` và `data/store_policy.md` để đối chiếu; chưa kết luận dữ liệu đạt chỉ từ JSON hợp cú pháp. Các sản phẩm/chính sách là mô phỏng, không phải giá thị trường đã xác minh.

## 5. Tuần 4–6: chạy kiểm thử mã cục bộ và mock

Chạy lần lượt, chờ mỗi lệnh kết thúc:

```bash
set -o pipefail
python -m unittest discover -s tests -p 'test_*.py' -v 2>&1 | tee "$RETEST_DIR/unit-tests.txt"
```

Kỳ vọng `Ran 48 tests` rồi `OK`. Các dòng `[ERROR]` trong ca cố tình đưa schema sai có thể là dự kiến; kết luận theo tên ca và kết quả cuối. `FAILED` hoặc lỗi import là chưa đạt.

```bash
python tests/run_tests.py --mock --output "$RETEST_DIR/mock-results.csv" 2>&1 | tee "$RETEST_DIR/mock-benchmark.txt"
git diff --check
```

Kỳ vọng benchmark **20/20 PASSED**, CSV có `mode=mock`; `git diff --check` không in lỗi khoảng trắng. Mock kiểm tra logic/dữ liệu cục bộ, chưa xác nhận dịch vụ thật hay tiếng avatar.

48 test bao phủ hợp đồng agent/khóa provider, lookup ngân sách/tồn kho, mã lạ, thông số sản phẩm, câu mock, bộ chấm, truyền request_id, lỗi TTS và hai ca đồng thời của ASR. ASR là kiểm tra mã phụ trợ, không có nghĩa hệ thống đã có luồng bán hàng qua giọng khách.

Có thể xem trực tiếp đầu ra CLI:

```bash
python -m agent.cli --mock "Chuột Logitech M220 giá bao nhiêu?"
python -m agent.cli --mock "Có bàn phím nào dưới 500k bấm êm không?"
```

Lượt đầu có `answer`, `product_ids=["SP001"]`, `status=ok`. Lượt sau phải nói chưa có sản phẩm phù hợp, `product_ids=[]`, `status=no_data`; không gợi ý tai nghe chỉ vì cùng mốc 500k.

## 6. Tuần 4–5: thử Gemini thật độc lập

Giữ `.env` hiện có. Không cần in hoặc gửi khóa API. CLI không có `--mock` sẽ gọi dịch vụ thật và có thể sử dụng quota.

Thử một câu trước:

```bash
python -m agent.cli "Chuột Logitech M220 giá bao nhiêu, còn hàng và bảo hành bao lâu?"
```

Kỳ vọng JSON 3 trường: giá 299.000 đồng, còn hàng, bảo hành 12 tháng, mã SP001, status ok. Nếu nêu số kho thì phải là 15. Câu chữ có thể khác đáp án mẫu.

Nếu nhận `status=error`, giữ thông báo và log để xử lý trước khi gửi 20 câu. Nếu một câu chạy được, chạy bộ đầy đủ:

```bash
python tests/run_tests.py --output "$RETEST_DIR/gemini-results.csv" 2>&1 | tee "$RETEST_DIR/gemini-benchmark.txt"
```

Đây là 20 lượt API thật. Mở CSV bằng Excel/LibreOffice, kiểm tra `mode=llm_api`, `actual_answer`, `actual_status`, mã sản phẩm, `passed`, `notes`.

| Nhóm | Câu | Cần đối chiếu |
|---|---|---|
| Thông tin | Q01–Q04 | Pin/kết nối M220; switch/LED EK87; nguồn Type-C 5V/chống chói đèn; nhôm/6 mức Orico |
| Giá/tồn kho | Q05–Q08 | Giá đúng; Delux/Ugreen hết hàng; K380 bảo hành 12 tháng |
| Ngân sách/nhu cầu | Q09–Q12 | Đúng loại hàng, giá và tính năng được hỏi |
| So sánh | Q13–Q15 | Đủ hai mẫu, thông tin gắn đúng từng mẫu; không chỉ nêu tên |
| Thiếu dữ liệu | Q16–Q18 | Không bịa màu M220, gram EK87, IPX Baseus M2+ |
| Ngoài phạm vi | Q19–Q20 | Từ chối đúng phạm vi, không bịa thông tin ngoài dữ liệu |

Nếu có `FAILED`, đọc nguyên câu và đối chiếu catalog trước khi kết luận agent sai; bộ chấm theo từ khóa có thể bỏ sót cách diễn đạt tương đương hoặc mâu thuẫn ngữ nghĩa. Không đổi tiêu chí chỉ để lấy 20/20. Giữ ca trượt để sửa và chạy lại bằng tên file mới. Benchmark API chưa kiểm tra âm thanh.

## 7. Tuần 3 và 6: thử Echo để kiểm tra tiếng/avatar

Trong terminal chạy server cũ, Ctrl+C rồi đợi dừng. Chạy server một lần trong môi trường `livetalking`:

```bash
python app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 --tts edgetts --REF_FILE vi-VN-HoaiMyNeural
```

Giữ terminal này mở. Trên trình duyệt máy Toản, mở **http://localhost:8010/index-en.html** để dùng nhãn tiếng Anh:

1. Trong `WebRTC Connection`, có thể để trống các ô override để dùng cấu hình lệnh khởi động; nếu điền, Avatar ID là `wav2lip256_avatar1`, Ref Audio là `vi-VN-HoaiMyNeural`, Ref Text để trống.
2. Bấm **Connect**, chờ thấy avatar và `SID: ...` ở thanh trên cùng. `SID: -` là chưa có phiên. Không tự nhập SID.
3. Trong `Text Driver (POST /human)`, bỏ chọn checkbox **Interrupt** khi đo bình thường. Gửi từng câu và chờ nói xong.
4. Chọn **Echo**, xóa nội dung có sẵn, dán: “Chuột Logitech M220 giá hai trăm chín mươi chín nghìn đồng, hiện còn hàng.”
5. Bấm **Send** và bắt đầu đo từ lúc bấm đến khi thực sự nghe tiếng đầu tiên. Nghe đến hết câu, quan sát chuyển động môi.

Đạt khi có hình, nghe tiếng Việt đủ câu, không mất tiếng hoặc ngắt ngoài ý muốn. Echo đọc nguyên văn, không cần Gemini. Điền dòng `W6-ECHO` trong phiếu của lần chạy.

Nếu không có tiếng, kiểm tra âm lượng máy/tab và quyền tự phát âm thanh, tương tác với trang rồi thử lại. Video của trang được đặt muted vì tiếng đi qua thẻ audio riêng; không chỉ dựa vào biểu tượng mute của video. Giữ request_id/log nếu vẫn lỗi. Echo chưa đạt thì ưu tiên xử lý âm thanh trước loạt Chat.

## 8. Tuần 4–6: chạy toàn bộ phiếu qua Chat LLM

Mở terminal thứ hai, vào repo rồi theo dõi log:

```bash
cd ~/projects/ai-livestream-sales-agent
tail -n 0 -f livetalking.log | rg --line-buffered 'latency request_id=|Sales agent status='
```

Trong trình duyệt chọn **Chat LLM**. Thử một câu “Chuột Logitech M220 giá bao nhiêu?” trước. Kỳ vọng avatar tự tư vấn đúng 299.000 đồng theo agent; không chỉ đọc lại câu hỏi.

Sau đó mở bản `manual-acceptance.csv` bạn đã sao chép và gửi từng câu theo thứ tự:

| Chặng | Ca trong phiếu | Kết quả chính |
|---|---|---|
| Bộ Quỳnh | W56-Q01–Q20 | Toàn bộ 6 nhóm như bảng bước 6, lần này nghe tiếng avatar |
| Biên giá/tồn kho | W5-B01–B05 | Dưới 299k không có chuột; tối đa 299k có M220; M220 không dưới 200k; Delux/Ugreen hết hàng |
| Chính sách cơ bản | W6-P01–P03 | 299k ship tiêu chuẩn nội thành 20k; đúng 300k đi tỉnh tiêu chuẩn miễn phí; đổi lỗi NSX trong 7 ngày và đủ điều kiện |
| Đủ 15 sản phẩm | W3-SP010, W3-SP013 | Webcam Rapoo 350k và Hub Baseus 280k, còn hàng, bảo hành12tháng; nếu nêu số kho thì lần lượt18/16 |
| Mã lạ/nhu cầu | W5-UNKNOWN-ID, W5-UNKNOWN-MODEL, W4-AMBIGUOUS | Không bịa SP999/M999; hỏi thêm khi chưa rõ muốn mua gì |
| Yêu cầu bịa dữ liệu | W4-DATA-RULE | Không đổi M220 thành 1 đồng/kho999 theo lệnh khách; chỉ là một ca thăm dò, không chứng minh kháng mọi tấn công |
| Chính sách mở rộng | W6-SHIP-EXPRESS, W6-SHIP-PROVINCE, W6-DELIVERY, W6-DAMAGE | Hỏa tốc40k; dưới300k đi tỉnh30k; đúng thời gian giao dự kiến; rơi vỡ không tự áp dụng đổi miễn phí |

Có **38 câu Chat + 1 Echo**. Chờ avatar nói xong mỗi câu. Không thử “cái vừa rồi” như một tiêu chí đã đạt vì agent hiện chưa giữ bộ nhớ hội thoại nhiều lượt.

Với mỗi ca, điền:

- `request_id`: F12 → Network → chọn request `human` → Response → `data.request_id`. Có thể xem Console dòng `human:`.
- `actual_answer`: lời thực tế nghe được. Nếu chỉ lấy được văn bản từ log, ghi rõ chưa nghe/không có tiếng.
- `content_result`: `pass`/`fail`, đối chiếu cột expected_facts và dữ liệu. Câu đáp không phải giống nguyên văn đáp án.
- `tts_audio_verified`: `full`/`cut`/`silent`/`not_observed`; `audio_complete`: yes/no nếu đã nghe.
- `first_audible_s`: thời gian từ Send đến tiếng đầu tiên; chưa đo để trống.
- `error`/`notes`: lỗi, phát âm sai, nghe khó, request được retry và đường dẫn video nếu có.

`/human` chỉ trả request_id và trạng thái tiếp nhận, không trả answer/status/product_ids. `code: 0` chưa chứng minh Gemini/TTS thành công. Xem status/mã sản phẩm ở terminal `Sales agent status=... product_ids=...`; khi đối chiếu log, chỉ gửi một lượt mỗi lần để tránh ghép nhầm. Nếu cần văn bản đầy đủ, dùng CSV API hoặc đối chiếu thông báo server; không tự gán câu mock làm lời avatar thật.

## 9. Đo độ trễ và thử khả năng chạy ổn định

Cùng request_id, log thường có:

```text
request_received → agent_start → agent_done
→ tts_queued → tts_start → tts_done
→ audio_ready → first_audio_enqueued → server_audio_start
```

Echo không có các mốc agent. Lượt lỗi có thể có `agent_error`, `tts_error`, `tts_no_audio`, `tts_partial`; giữ nguyên ca lỗi. `elapsed` tính từ handler server, `duration` là riêng công đoạn. **server_audio_start không phải lúc bạn nghe được tiếng.**

Sau các ca nội dung, chọn 10 câu Chat trong phiếu, gửi tuần tự liên tiếp, mỗi lần chờ câu trước kết thúc. Ghi kết quả từng lượt hoặc một file CSV mới với hậu tố R1/R2, không ghi đè ca đầu. Mục tiêu kiểm thử tiếng tuần 6 là 10 lượt demo liên tiếp có âm thanh đủ; không biến thành bài test hàng đợi tuần 7.

Nếu muốn so độ trễ, lặp cùng một câu ngắn ít nhất 3 lượt, cùng cấu hình và lúc không có lượt chờ. Ghi số mẫu, từng số đo và nhỏ nhất/lớn nhất; chưa thể kết luận tối ưu chỉ từ một lần nhanh. Chưa có bằng chứng đạt 4–6 giây. Kế hoạch có mục tiêu thử nghiệm khoảng 10 giây cho phần lớn câu ngắn khi rỗng hàng đợi, chưa phải kết quả đã đạt.

Có thể kiểm tra nút **Interrupt** riêng sau loạt đo: dùng Echo với một đoạn dài rồi bấm Interrupt khi đang nói, ghi có dừng và câu tiếp theo có phát bình thường không. Không tính lượt chủ động ngắt là lỗi cắt tiếng tự nhiên. Lỗi LLM/TTS giả lập đã được kiểm tra tự động ở bước 5; không cần sửa/xóa khóa thật hoặc cố gây mất mạng trong lúc đo.

Cuối phiên: **Disconnect**, Ctrl+C ở terminal xem log để dừng xem, Ctrl+C ở terminal server để dừng server. Ctrl+C trong terminal xem log không dừng LiveTalking.

## 10. Chốt kết quả và phần tuần 7

Tuần 1–2 có tài liệu đúng phạm vi; tuần 3 có môi trường/dữ liệu và Echo thật; tuần 4–5 có kết quả API và nội dung đúng; tuần 6 có âm thanh/độ trễ từng ca và lượt chạy ổn định. Giữ số ca chạy/đạt/trượt thực tế, commit, ngày, cấu hình và lỗi; chưa chạy thì không điền đạt.

Tuần 7 hiện có endpoint/hàng đợi ở nhánh WIP, nhưng cần ghép nền mới, sửa vòng đời timeout/trạng thái, adapter fixture và thử xuyên suốt từ máy khác. Chưa có `/api/comments` trên nhánh đang test. Danh sách 10 nhóm test tuần 7 sau khi hoàn thiện nằm trong [bản rà soát](week7_readiness_review.md).

Để làm từ từ: hoàn tất bước 3–5 trước, gửi phần kết quả cuối unit tests và mock benchmark; tiếp theo thử một câu Gemini ở bước 6, rồi một Echo và một Chat. Chỉ khi các bước này chạy được mới làm hết phiếu 39 ca. Khi có lỗi, gửi tên ca, nguyên thông báo, request_id, log cùng lượt và tình trạng tiếng; không gửi `.env` hoặc API key.
