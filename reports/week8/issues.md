# Nhật ký lỗi nghiệm thu Tuần 8 (Quỳnh)

> Phân loại mức độ theo Mục 8:
> - **Chặn demo:** không có luồng nói, queue treo, crash.
> - **Quan trọng:** sai giá/tồn kho/chính sách, bịa thông số, phát trùng hoặc hủy không hiệu lực.
> - **Nhỏ:** bố cục/chữ chưa đẹp.

## W8-BUG-001 (liên thông W7-BUG-001): Chưa có bản tích hợp tuần 7–8 trên remote để chạy nghiệm thu hai thiết bị & hàng đợi
- **Mức độ:** chặn demo
- **Commit và SHA256 dữ liệu:**
  - Commit nền hiện tại: `ffcc0d4c78850670b3ad7dc5ec9b26ae5f400473` (nhánh `feature/quynh-week8-evaluation`, tách từ `feature/quynh-week7-tests` trên nền `origin/feature/week6-integration` `8815e61`)
  - `data/products.json` SHA256: `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
  - `data/store_policy.md` SHA256: `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
- **Source / IDs:** `simulated` / chưa có `live_id` thực chạy và chưa có `request_id`
- **Các bước tái hiện:**
  1. Chạy `git fetch origin` và kiểm tra danh sách nhánh trên remote (`2026-12-02T21:29+07:00`).
  2. Kiểm tra `server/routes.py` và `docs/week7_readiness_review.md`.
- **Kỳ vọng và bằng chứng dữ liệu:** Nhánh tích hợp có `/api/comments`, giao diện gửi bình luận LAN cho thiết bị thứ hai, điều khiển tạm dừng/hủy hàng đợi và test hooks `LLM`/`TTS` lỗi theo thiết kế tuần 7–8.
- **Kết quả thực tế:** Chưa có nhánh tích hợp tuần 7–8 từ Toản trên `origin`; `server/routes.py` chưa có `/api/comments`, chưa thể kiểm thử `P01..A02` qua 2 thiết bị và phiên 20–30 phút.
- **Ảnh/video hoặc log:** Tham chiếu `docs/week7_readiness_review.md` và `reports/week7/issues.md`.
- **Người xử lý:** Toản (ghép backend tuần 7–8, mở URL LAN và test hooks); Quỳnh (chạy lại toàn bộ 30 ca ngay khi có URL).
- **Lần kiểm tra lại và kết quả:** Chưa kiểm tra lại (chờ Toản bàn giao nhánh/URL).

---

<!-- Mẫu ghi thêm khi kiểm thử N8–N14 với bản chạy của Toản:
## W8-BUG-002: Tên lỗi cụ thể
- **Mức độ:** chặn demo / quan trọng / nhỏ
- **Commit và SHA256 dữ liệu:**
- **Source / live_id / comment_id / request_id:**
- **Các bước tái hiện:**
- **Kỳ vọng và bằng chứng dữ liệu:**
- **Kết quả thực tế:**
- **Ảnh/video hoặc log đã che bí mật:**
- **Người xử lý:** Toản hoặc Quỳnh
- **Lần kiểm tra lại và kết quả:**
-->
