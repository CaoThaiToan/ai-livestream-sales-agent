# Khóa phiên bản cuối N14

> Cập nhật 06/12: đây là manifest chuẩn bị lịch sử 02/12. Trạng thái nền
> hiện tại theo [manifest mới](final-review-20261206/manifest.json) và
> [kết luận/giới hạn](final-review-20261206/user-confirmation.md).
> Không sửa số liệu lịch sử thành kết quả đo chưa được cung cấp.

> **Trạng thái hiện tại:** `CHƯA ĐỦ ĐIỀU KIỆN CHỐT N14` (đã khóa xong phần dữ liệu, nguồn dự kiến và bộ 30 ca chuẩn phía Quỳnh; phần chạy tích hợp hai thiết bị, 30 ca thực tế và phiên 20–30 phút đang chờ Toản bàn giao backend tuần 7–8).

- **Ngày/giờ khóa và người xác nhận:** Chưa chốt cuối (bản chuẩn bị hồ sơ ngày `2026-12-02` bởi Quỳnh; cần Toản đối chiếu và chốt lại sau khi chạy đủ 30 ca + phiên 20–30 phút).
- **Commit của bản chạy và commit của bộ câu hỏi:**
  - Commit bản chạy tích hợp: *(chờ Toản cung cấp nhánh/commit đã ghép tuần 7–8; bản nền hiện tại `8815e61`)*
  - Commit bộ câu hỏi tuần 7: `ffcc0d4c78850670b3ad7dc5ec9b26ae5f400473` (`feature/quynh-week7-tests`)
  - Nhánh chứa bộ 30 ca tuần 8: `feature/quynh-week8-evaluation` (sẽ cập nhật commit chính xác sau khi commit)
- **SHA256 `products.json` / `store_policy.md`:**
  - `data/products.json`: `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
  - `data/store_policy.md`: `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
- **Nguồn chính:** `simulated` (MÔ PHỎNG — giữ nguyên nhãn mô phỏng, không gắn nhãn TikTok thật)
- **Nguồn dự phòng và bằng chứng đã chạy:** Chưa chạy kiểm thử nguồn live/replay (`reports/week7/source_decision.md`); đã chạy `tests/week7/check_data.py` (15 SP, hết hàng `SP003`, `SP012`).
- **Schema/version; giới hạn text; pending; timeout:**
  - Schema comment tuần 7–8: `source`, `live_id`, `comment_id`, `text`, `created_at` (cần Toản xác nhận thêm trường `sessionid` nếu bắt buộc khi ghép adapter).
  - Giới hạn text đề xuất: `500` ký tự; `pending` tối đa đề xuất: `10` (chờ Toản xác nhận giá trị khóa `L` và `timeout` thực tế).
- **Avatar, giọng TTS và cách tạo phiên:** *(Chờ Toản xác nhận thông số khởi chạy LiveTalking thực tế, ví dụ model/avatar_id/REF_FILE và quy trình tạo phiên trên bản tuần 7–8).*
- **Bộ `acceptance_cases.csv` và rubric đã khóa:** Đã tạo và khóa nội dung kỳ vọng 30 ca (`P01..P06`, `B01..B05`, `I01..I04`, `M01..M04`, `F01..F05`, `E01..E04`, `A01..A02`) tại `tests/week8/acceptance_cases.csv`; chấm theo hành vi/dữ kiện thực tế (không dùng tỷ lệ pass của `tests/run_tests.py` tuần 3–4).
- **Số ca đã chạy / chưa chạy / đạt / lỗi:**
  - Đã chạy thực tế: `0 / 30`
  - Chưa chạy (`not_run`): `30 / 30` (19 ca tư vấn + 11 ca điều phối/lỗi/chống bịa)
  - Đạt: `0` | Lỗi: `0`
- **Lỗi còn lại, mức độ và cách khôi phục:**
  - `W8-BUG-001` (Chặn demo): Chưa có bản tích hợp `/api/comments`, giao diện LAN và test hooks tuần 7–8 từ Toản để thực chạy nghiệm thu.
- **Đường dẫn video, log và kết quả:**
  - Bộ ca chuẩn: `tests/week8/acceptance_cases.csv`
  - Kết quả & độ trễ (đang chờ chạy): `reports/week8/results.csv`, `reports/week8/latency.csv`
  - Phiên 20–30 phút & lỗi: `reports/week8/session_run.md`, `reports/week8/issues.md`
  - Video/log server thực tế: *(Chưa có — bổ sung sau khi chạy cùng Toản).*
- **Việc dành cho tuần cuối:**
  1. Hoàn tất chạy thực tế 30 ca nghiệm thu bằng hai thiết bị + phiên 20–30 phút ngay khi Toản mở backend tuần 7–8.
  2. Điền đầy đủ `results.csv`, `latency.csv`, `session_run.md`, cập nhật `freeze_manifest.md` và `docs/demo_operator_guide.md` bằng URL/ảnh màn hình thật.
  3. Sửa các lỗi phát sinh mức chặn demo/quan trọng (nếu có), kiểm tra lại nhóm cốt lõi và diễn tập kịch bản demo 5–7 phút.
