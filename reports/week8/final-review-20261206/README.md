# Rà soát cuối nền tuần 7–8 — 06/12/2026

- `user-confirmation.md`: lời xác nhận, quyết định và giới hạn; không có
  quan sát audio độc lập hoặc chữ ký riêng Quỳnh được tự tạo.
- `manual-confirmation-matrix.csv`: 30 mã ca user_reported; E01/E02 là
  biến thể cấu hình. ID/lời đáp/độ trễ/clip chưa có để trống.
- `manifest.json`: commit mã, hash dữ liệu/bộ ca/cấu hình, phần đã chốt
  và phần chưa có của đồ án. Không chứa .env hoặc khóa.
- `unit-tests.txt`: fresh 220 tests OK sau sửa validation.
- `control-regression-red.txt`, `control-regression-green.txt`: test HTTP
  trước/sau guard; bốn subtest đỏ thuộc một test case.
- `mock-benchmark.txt`, `mock-results.csv`: 20/20 mock, không gọi dịch vụ.
- `data-check.txt`: 15 sản phẩm, SP003/SP012 hết hàng, hash thực.
- `week7-input-offline-http.csv`: 6/6 input qua HTTP local; avatar/processor
  giả, queue paused; không LLM/TTS/audio.
- `quynh-week7-dry-run.json`, `week8-21-cases-dry-run.json`: kiểm fixture
  offline, chưa gửi request tới avatar thật.
- `python-packages.json`: tên/version dependency; model/avatar/khóa ngoài Git.

Giữ nguyên báo cáo preparation và các lần thử trước ở thư mục lịch sử.
Kết luận là hoàn tất nền theo test mã + người vận hành, không phải đã có
archive số đo/clip đầy đủ hoặc hoàn tất nguồn thật/KG-RAG.
