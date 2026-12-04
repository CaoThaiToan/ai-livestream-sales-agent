# Quyết định nguồn bình luận

- **Ngày thử và commit:** 2026-12-02 — commit `8815e61912a018555335af98f4fe9b334ada2fc9` (nhánh `feature/quynh-week7-tests`, tách từ `origin/feature/week6-integration`)
- **Nguồn đã thử:** `simulated` (chưa có phiên TikTok LIVE phối hợp và chưa có collector/endpoint `/api/comments` trên nhánh tích hợp hiện tại để thử nguồn `tiktok` thật)
- **Số bình luận gửi / số nhận được:** `0 / 0` cho nguồn live (chưa có endpoint `/api/comments` trên bản tích hợp `8815e61`; đã kiểm tra CLI `--mock` nội bộ hoạt động bình thường)
- **Mã bình luận và đường dẫn minh chứng:** Chưa phát sinh bình luận live; đối chiếu hiện trạng backend tại `docs/week7_readiness_review.md` và `server/routes.py`
- **Thời gian quan sát kết nối:** Chưa áp dụng (chưa có phiên TikTok LIVE / collector kết nối backend)
- **Lỗi hoặc điều kiện chưa đáp ứng:**
  1. Chưa có phiên TikTok LIVE phối hợp có collector đẩy bình luận thật vào backend.
  2. Theo `docs/week7_readiness_review.md`, endpoint `/api/comments` và hàng đợi của Toản hiện nằm trên nhánh nháp `wip/week7-before-week56-20261130`, chưa được ghép lên nhánh tích hợp `feature/week6-integration` và chưa có collector TikTok thật.
- **Nguồn chính chốt cuối N2:** **MÔ PHỎNG (`simulated`)** — dùng bộ fixtures `tests/week7/comments_week7.json` gửi vào pipeline theo đúng nhãn `simulated` (không copy tay vào Chat LLM, không gắn nhãn TikTok thật).
- **Phương án dự phòng:** Khi Toản ghép xong nhánh backend tuần 7 lên nhánh tích hợp và cung cấp URL/quy tắc phiên, Quỳnh gửi trực tiếp mảng `simulated` (hoặc `replay` nếu có bản ghi) qua endpoint để kiểm thử N3–N7; nếu bổ sung được collector TikTok LIVE ở giai đoạn sau sẽ thử nghiệm bổ sung 5 bình luận thật trong 10 phút và cập nhật lại biên bản này.
- **Người xác nhận:** Quỳnh (chờ Toản đối chiếu & xác nhận thêm thông số bàn giao bên dưới)
- **Trao đổi với giảng viên nếu cần:** Nếu đề cương nghiệm thu bắt buộc nguồn social thật (TikTok/Facebook LIVE) thay cho `simulated`, nhóm cần trao đổi ngay với giảng viên để xác nhận phạm vi nghiệm thu, không tự đổi tiêu chí.

---

## Thông tin Toản cần bàn giao để Quỳnh chạy tiếp N3–N7

| Thông tin | Điều cần xác nhận từ Toản | Trạng thái hiện tại |
|---|---|---|
| URL nhận và trang gửi | Địa chỉ endpoint thực tế (ví dụ `/api/comments`), request body, header cần thiết và cấu trúc response | Chờ Toản ghép backend tuần 7 & gửi URL |
| Phiên nguồn và phiên avatar | `live_id` dùng trong mẫu ánh xạ sang `sessionid` avatar nào (`sessionid` bắt buộc hay ánh xạ trên server) | Chờ Toản xác nhận |
| Quy tắc trạng thái | Tên trạng thái trả về chính xác cho `accepted`, `duplicate`, `invalid`, `full`, `completed`, `failed` | Chờ Toản xác nhận |
| Giới hạn | Độ dài text tối đa (đề xuất 500 ký tự) và kích thước hàng đợi tối đa (đề xuất 10) | Chờ Toản xác nhận cấu hình |
