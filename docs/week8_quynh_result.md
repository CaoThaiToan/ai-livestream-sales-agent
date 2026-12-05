# Kết quả tuần 8 của Quỳnh

> Cập nhật 06/12: chốt nền tích hợp theo test mã + Toản xác nhận toàn bộ
> hướng dẫn đạt, với E01/E02 là biến thể cấu hình. Xem
> [kết luận cuối](../reports/week8/final-review-20261206/user-confirmation.md).
> Chưa có số đo/clip từng lượt hoặc xác nhận riêng Quỳnh; giữ hồ sơ lịch
> sử bên dưới, không đổi preparation thành kết quả tự quan sát.

> Cập nhật tích hợp 04/12/2026: đã gộp cả hai nhánh Quỳnh vào backend tuần 8.
> Báo cáo bên dưới là ảnh chụp ngày 02/12, không phải kết quả chạy trên bản mới.
> Xem [trạng thái chung](week78_integration_status.md) và [hướng dẫn vận hành](week8_operator_guide.md).
> Mô phỏng là chế độ kiểm thử/dự phòng; mục tiêu cuối vẫn là bình luận thật
> và Knowledge Graph/RAG theo chỉ đạo mới của Toản.

- **Trạng thái hiện tại:** `partial` — **Chưa đủ điều kiện chốt N14** (đã hoàn tất bộ 30 ca chuẩn, bảng ghi nhận, nhật ký lỗi, hướng dẫn vận hành và khung khóa phiên bản; chưa thể thực chạy nghiệm thu hai thiết bị, đo độ trễ và phiên 20–30 phút vì nhánh tích hợp chưa có backend `/api/comments` và UI LAN từ Toản).
- **Nhánh làm việc:** `feature/quynh-week8-evaluation` (tách từ `feature/quynh-week7-tests` `ffcc0d4c78850670b3ad7dc5ec9b26ae5f400473` trên nền `origin/feature/week6-integration` `8815e61`)
- **Ngày cập nhật:** `2026-12-02`

---

## 1. Mục tiêu và phiên bản thử
- **Mục tiêu tuần 8 (N8–N14):** Hoàn thiện bộ 30 ca nghiệm thu (19 tư vấn + 5 điều phối + 4 lỗi/khôi phục + 2 chống bịa), chuẩn hóa bảng chấm kết quả và độ trễ, chuẩn bị kiểm thử hai thiết bị, phiên chạy dài 20–30 phút, tài liệu vận hành demo và gói khóa phiên bản trước tuần cuối.
- **Phiên bản mã nguồn & môi trường kiểm tra:**
  - Máy Quỳnh: Windows, `.venv` Python `3.12.0` (chỉ chạy môi trường nhẹ).
  - Commit nền backend hiện có: `8815e61912a018555335af98f4fe9b334ada2fc9` (`origin/feature/week6-integration`); commit hồ sơ tuần 7: `ffcc0d4c78850670b3ad7dc5ec9b26ae5f400473`.
  - Theo `docs/week7_readiness_review.md` và kiểm tra trực tiếp `server/routes.py`, backend `/api/comments` và giao diện gửi LAN tuần 7–8 chưa có trên nhánh tích hợp remote.

## 2. Nguồn bình luận và cấu hình hai thiết bị
- **Nguồn bình luận chính:** `simulated` (MÔ PHỎNG) theo chốt N2 tại `reports/week7/source_decision.md`. Không gắn nhãn TikTok thật cho dữ liệu mô phỏng.
- **Cấu hình hai thiết bị:** Chưa chạy thử thực tế do chưa có URL LAN từ Toản. Đã soạn sẵn quy trình kết nối hai thiết bị (không dùng `localhost` trên thiết bị thứ hai, kiểm tra avatar trước khi gửi, nghe trực tiếp tại máy Toản) trong `docs/demo_operator_guide.md`.

## 3. Catalog/chính sách và bộ 30 ca
- **Kiểm tra dữ liệu (`tests/week7/check_data.py`):** Đạt (`15` sản phẩm, hết hàng `SP003` và `SP012`, `data_type: simulated`).
  - `data/products.json` SHA256: `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
  - `data/store_policy.md` SHA256: `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
- **Bộ 30 ca nghiệm thu (`tests/week8/acceptance_cases.csv`):**
  - `19` ca tư vấn: `P01–P06` (giá/tồn kho), `B01–B05` (lọc ngân sách/ranh giới), `I01–I04` (thông số/chính sách), `M01–M04` (thiếu dữ liệu/mơ hồ/ngoài phạm vi).
  - `5` ca điều phối hàng đợi: `F01–F05` (chống trùng, khác mã cùng text, batch 5 câu FIFO, quá tải `L+1`, hủy `waiting`).
  - `4` ca lỗi & khôi phục: `E01–E04` (LLM lỗi, TTS không audio, ngắt avatar, dừng/khôi phục).
  - `2` ca chống bịa theo yêu cầu sai lệch: `A01–A02`.
- **Về bộ chấm cũ (`tests/run_tests.py`):** Không sử dụng tỷ lệ `PASSED` của `tests/run_tests.py` (tuần 3–4) làm số liệu nghiệm thu tuần 8 do bộ chấm cũ dùng `questions_week3.csv`, ghi đè `results_week4.csv` và chưa kiểm tra đủ toàn bộ `expected_facts` / ID. Thực hiện chấm tay theo rubric hành vi dựa trên dữ kiện thực tế trong `reports/week8/results.csv`.

## 4. Kết quả nội dung, âm thanh, luồng và độ trễ
- **Tổng hợp 30 ca (`reports/week8/results.csv`):**
  - Nội dung (19 ca tư vấn + 2 ca chống bịa): `0` đạt / `0` chạy (`21` ca đang ở trạng thái `not_run`).
  - Điều phối & lỗi (`F01–F05`, `E01–E04`): `0` chạy (`9` ca đang ở trạng thái `not_run`).
  - Âm thanh: `0` lượt nghe đủ (`30` ca ở trạng thái `not_observed`).
  - Luồng: `0` event thực chạy (`not_run`).
- **Độ trễ (`reports/week8/latency.csv`):** Đã chuẩn hóa bảng đo tách 3 đồng hồ (`queue_wait_s`, `agent_s`/`tts_s`/`server_audio_start_s`, và `heard_first_audio_s`). Chưa ghi số đo thực tế vì chưa chạy trên server LiveTalking; không ước lượng hay điền số 0 thay cho chưa đo.

## 5. Phiên thử dài và thử khôi phục
- Đã lập kế hoạch và biểu mẫu nhật ký cho phiên 20–30 phút tại `reports/week8/session_run.md` (chia 3 giai đoạn: 0–5 phút gửi chậm, 5–15 phút batch + trùng + hủy/quá tải, 15–30 phút chính sách + thiếu dữ liệu + lỗi/khôi phục).
- **Trạng thái thực chạy:** Chưa chạy (phụ thuộc backend `/api/comments` và test hooks của Toản).

## 6. Lỗi đã sửa, lỗi còn lại, giới hạn
- **Lỗi còn lại (`reports/week8/issues.md`):**
  - `W8-BUG-001` *(Chặn demo)*: Chưa có bản tích hợp tuần 7–8 (`/api/comments`, giao diện LAN, điều khiển hàng đợi, test hook lỗi) trên nhánh remote.
- **Giới hạn thực tế (báo cáo trung thực):**
  - Hệ thống dữ liệu hiện tại là tra cứu JSON mô phỏng 15 sản phẩm (`data/products.json`), **không phải** Knowledge Graph / GraphRAG.
  - Nguồn bình luận là **`simulated` (mô phỏng)**, **không phải** bình luận TikTok LIVE thật.
  - Chưa có số đo độ trễ thực tế hoặc video phiên 20–30 phút tại thời điểm lập báo cáo.

## 7. Minh chứng và freeze manifest
- `tests/week8/acceptance_cases.csv` — Bộ 30 ca nghiệm thu đã khóa nội dung kỳ vọng
- `reports/week8/results.csv` — Bảng tổng hợp kết quả 30 ca (trạng thái `not_run` / `not_observed`)
- `reports/week8/latency.csv` — Bảng đo 3 đồng hồ độ trễ (chưa có số đo thực tế)
- `reports/week8/session_run.md` — Khung nhật ký phiên chạy dài 20–30 phút
- `reports/week8/issues.md` — Nhật ký lỗi (`W8-BUG-001`)
- `reports/week8/freeze_manifest.md` — Hồ sơ khóa phiên bản (đang ở trạng thái `CHƯA ĐỦ ĐIỀU KIỆN CHỐT N14`)
- `docs/demo_operator_guide.md` — Hướng dẫn vận hành demo hai thiết bị

## 8. Việc bàn giao tuần cuối
1. Phối hợp Toản ghép xong backend tuần 7–8 lên nhánh tích hợp và kiểm tra ngay luồng hai thiết bị (`N8–N9`).
2. Chạy đầy đủ 30 ca (`acceptance_cases.csv`), các ca dừng/hủy/lỗi/khôi phục (`N10`) và phiên 20–30 phút (`N12–N13`), quay video và lấy log `latency request_id=`.
3. Cập nhật kết quả thật vào `reports/week8/results.csv`, `latency.csv`, `session_run.md`, `docs/demo_operator_guide.md` (thêm URL/ảnh chụp giao diện thật), `freeze_manifest.md` và báo cáo này.
4. Sửa các lỗi chặn demo/quan trọng còn tồn tại, sau đó diễn tập kịch bản demo 5–7 phút cho buổi bảo vệ.
