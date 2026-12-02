# Nhật ký phiên thử liên tục 20–30 phút (N12–N13)

- **Trạng thái phiên:** `not_run` (chờ Toản ghép backend tuần 7–8, mở URL LAN và test hooks)
- **Ngày/giờ bắt đầu:** *(chưa chạy)*
- **Ngày/giờ kết thúc:** *(chưa chạy)*
- **Commit bản chạy:** *(chờ bản tích hợp tuần 7–8 từ Toản; nền hiện tại `ffcc0d4c78850670b3ad7dc5ec9b26ae5f400473`)*
- **SHA256 `data/products.json`:** `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
- **SHA256 `data/store_policy.md`:** `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
- **Nguồn bình luận (`source`):** `simulated` (MÔ PHỎNG)
- **Mã phiên nguồn (`live_id`):** *(tạo mới có chủ đích khi bắt đầu chạy, ví dụ `quynh-week8-session-01`)*
- **Avatar / giọng TTS:** *(chờ Toản xác nhận thông số thực tế khi bật LiveTalking)*
- **Cấu hình queue / timeout:** *(chờ Toản xác nhận giá trị khóa L và timeout)*

---

## Kế hoạch chạy phiên 20–30 phút (theo Mục 7)
1. **0–5 phút đầu:** Gửi chậm từng ca tư vấn (`P01..P06`, `B01..B05`), đo `queue_wait_s`, `agent_s`, `tts_s`, `server_audio_start_s` và bấm giờ `heard_first_audio_s` (lặp 3 lần một số câu ngắn ở trạng thái `queue` rỗng để lấy trung vị và min–max).
2. **5–15 phút giữa:** Gửi batch 5 câu khác ID (`F03`), thử ca trùng mã (`F01`), ca cùng text khác mã (`F02`), thử hủy `waiting` (`F05`) và làm đầy `pending = L` (`F04`).
3. **15–30 phút cuối:** Thử chính sách (`I01..I04`), thiếu dữ liệu/chống bịa (`M01..M04`, `A01..A02`), và các ca lỗi/khôi phục đã hẹn với Toản (`E01..E04`).

---

## Tổng hợp số lượng sự kiện (điền sau khi chạy)

| Chỉ số | Giá trị | Ghi chú |
|---|---:|---|
| Tổng event đã gửi | 0 | Chưa chạy |
| Số event được nhận mới (`accepted`) | 0 | Chưa chạy |
| Số event báo trùng (`duplicate`) | 0 | Chưa chạy |
| Số event bị từ chối (`rejected` / `full`) | 0 | Chưa chạy |
| Số event hoàn tất (`completed`) | 0 | Chưa chạy |
| Số event lỗi / hủy (`failed` / `cancelled`) | 0 | Chưa chạy |

---

## Nhật ký thay đổi mode / restart / sự cố trong phiên
*(Ghi theo thời gian thực khi chạy; nếu gặp lỗi chặn demo phải dừng và ghi phiên thất bại, không xóa log phiên cũ).*
