# Kiểm tra bản gộp Toản/Quỳnh — 04/12/2026

Mã kiểm tra: `5f3dbad` (`feature/week8-operator`). Gộp `ffcc0d4` và `9bb79fe`
của Quỳnh qua merge `26f5139`, giữ lịch sử và các phiếu gốc chưa chạy.

| Kiểm tra | Kết quả | Giới hạn |
|---|---|---|
| unittest toàn dự án | 219/219 đạt | LLM/TTS/media được giả trong test |
| Benchmark cũ --mock | 20/20 đạt | Không đánh giá Gemini thật hoặc bộ 30 ca |
| Catalog Quỳnh | 15 sản phẩm; SP003/SP012 hết hàng | Catalog/chính sách mô phỏng |
| Fixture Quỳnh tuần 7 | 10/10 dry-run hợp lệ | Không gửi mạng |
| Bộ chuẩn bị tuần 8 | 21/21 câu dry-run hợp lệ + 9 thao tác riêng | 30 verdict vẫn not_run |
| 6 ca V7 đầu vào | 6/6 HTTP cục bộ đạt | Server route thật, worker/avatar giả và paused; không tiếng |
| Chrome UI | đạt 320/390/1280 px, không tràn ngang | Headless, API bị intercept; không phải điện thoại thật |
| UI behavior | sáu action, duplicate, lỗi mạng/deadline, XSS, token/no-JS, stale SID | Mock DOM/network và browser API giả |
| Khôi phục bằng archive | thất bại 1 fail + 1 error ở acceptance prep | Archive thiếu .git để ghi đúng commit |
| Khôi phục bằng Git checkout riêng | 219/219 đạt | Clone cục bộ, cùng Python env; không media/dịch vụ |
| Rà soát độc lập | Không còn phát hiện functional/security cần sửa | Trong phạm vi code và hợp đồng đã rà |

## File bằng chứng

- `unit-tests.txt`, `mock-benchmark.txt`, `mock-results.csv`, `data-check.txt`.
- `quynh-week7-dry-run.json`, `week8-21-cases-dry-run.json`.
- `week7-input-offline-http.csv` và `.txt`: HTTP thực trên aiohttp test
  server, không tự điền phiếu LAN/nghe của Quỳnh. Ca invalid trả HTTP400
  với `code/msg`; không bắt buộc có `data.status`.
- `browser-summary.json`, `browser-mocked-api-*.png`: ảnh trên desktop Chrome
  với viewport giả điện thoại; câu trả lời xuất hiện trong ảnh do test API
  cung cấp, không phải kết quả Gemini/avatar thực.
- `week78_browser_check.py`, `week78_http_check.py`: bản script kiểm tra
  đúng môi trường local của lượt chạy này. Browser dùng Playwright trong
  `/tmp/week78-browser-tools`, Chrome hệ thống; không thêm dependency app.
- `rollback-offline-*`: giữ lần archive không đạt; `rollback-git-checkout-*`:
  lượt checkout đạt sau khi xác định cần Git metadata. Không sửa code để
  bỏ yêu cầu truy vết commit, không xóa kết quả trượt.
- `candidate-manifest.json`, `python-packages.json`: mã/hash/cấu hình dự kiến
  và thư viện thực dùng. Không chứa token hoặc `.env`.

Log test có các lỗi nhà cung cấp được **cố ý giả lập**, aiohttp
NotAppKeyWarning/DeprecationWarning và lời thông báo preparation. Không
đọc chúng thành lỗi dịch vụ thật hoặc nghiệm thu audio thật.

Không chạy live services vì môi trường tuần 8 chưa có token/khóa/server.
Không điền thay phiếu nghe. Chưa nghiệm thu 30 ca, hai thiết bị gửi/nhận,
hai phiên 20–30 phút hoặc quay lui có tiếng. N14 vẫn chưa chốt.

Hồ sơ mới sẵn cho người thử: `../acceptance-ready-20261204/`.
Khi thực chạy phải đối chiếu commit hiện tại và ghi mã lượt/evidence mới;
có sửa mã thì tạo run mới. Hướng dẫn:
[`docs/week8_operator_guide.md`](../../../docs/week8_operator_guide.md).
