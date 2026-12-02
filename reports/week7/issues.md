# Nhật ký lỗi kiểm thử Tuần 7 (Quỳnh)

> Dùng để ghi nhận lỗi thực tế khi kiểm thử đầu vào, luồng nói KOL AI và hàng đợi 10 phút. Mỗi lỗi ghi rõ mức độ, commit/SHA256 dữ liệu, mã truy vết và kết quả kiểm tra lại.

## W7-BUG-001: Nhánh tích hợp hiện tại chưa có endpoint `/api/comments` và hàng đợi tuần 7
- **Mức độ:** chặn demo
- **Commit và SHA256 dữ liệu:**
  - Commit: `8815e61912a018555335af98f4fe9b334ada2fc9` (`origin/feature/week6-integration` → nhánh `feature/quynh-week7-tests`)
  - `data/products.json` SHA256: `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
  - `data/store_policy.md` SHA256: `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
- **Source / live_id / comment_id / request_id:** `simulated` / `quynh-week7-01` / `Q7-01..Q7-10`, `V7-01..V7-06` / chưa phát sinh `request_id`
- **Các bước tái hiện:**
  1. Fetch toàn bộ nhánh từ `origin` (`git fetch origin`).
  2. Kiểm tra `server/routes.py` và `docs/week7_readiness_review.md` trên nhánh mới nhất `origin/feature/week6-integration` (`8815e61`).
- **Kỳ vọng và bằng chứng dữ liệu:** Nhánh tích hợp tuần 7 có endpoint nhận bình luận (`/api/comments`), cơ chế chống trùng, hàng đợi FIFO, trả `request_id` và URL/quy tắc phiên để Quỳnh thực hiện N3–N7.
- **Kết quả thực tế, thời điểm và log đã che bí mật:**
  - Thời điểm kiểm tra: `2026-12-02T21:10+07:00`.
  - `server/routes.py` chỉ đăng ký `/human`, `/humanaudio`, `/set_audiotype`, `/record`, `/interrupt_talk`, `/is_speaking`, `/api/admin/*`, `/sse`, `/api/asr`; chưa có route `/api/comments`.
  - Theo `docs/week7_readiness_review.md`, mã nháp tuần 7 đang ở nhánh `wip/week7-before-week56-20261130` (chưa push lên remote và chưa ghép lên nền `feature/week6-integration`, còn các điểm cần sửa về adapter schema, timeout hủy audio cũ và callback `audio-end`).
- **Ảnh/video hoặc bản chép lời:** Đối chiếu trực tiếp tại `docs/week7_readiness_review.md` và `server/routes.py`.
- **Người xử lý:** Toản (ghép mã backend tuần 7 lên nhánh tích hợp, cung cấp URL và quy tắc phiên); Quỳnh (chạy lại N3–N7 ngay khi có URL).
- **Lần kiểm tra lại và kết quả:** Chưa kiểm tra lại (chờ Toản push nhánh tích hợp tuần 7).

---

<!-- Mẫu bổ sung khi có lỗi phát sinh trong quá trình chạy N3–N7 với backend Toản:
## W7-BUG-002: Tên lỗi cụ thể
- **Mức độ:** chặn demo / quan trọng / nhỏ
- **Commit và SHA256 dữ liệu:**
- **Source / live_id / comment_id / request_id:**
- **Các bước tái hiện:**
- **Kỳ vọng và bằng chứng dữ liệu:**
- **Kết quả thực tế, thời điểm và log đã che bí mật:**
- **Ảnh/video hoặc bản chép lời:**
- **Người xử lý:** Toản hoặc Quỳnh
- **Lần kiểm tra lại và kết quả:**
-->
