# Hướng Dẫn Vận Hành Demo Hai Thiết Bị (Demo Operator Guide)

> **Cập nhật tích hợp 04/12/2026:** trang `/comments.html` và backend đã có
> trong nhánh `feature/week8-operator`. Dùng [hướng dẫn bản tích hợp](week8_operator_guide.md)
> để chạy và ghi kết quả. Nội dung bên dưới giữ bản bàn giao Quỳnh ngày 02/12;
> không dùng route admin để lấy SID hoặc coi các chỗ “chờ” là hiện trạng mã mới.

> **Lưu ý hiện trạng:** Giao diện gửi bình luận LAN tuần 7–8 của Toản hiện chưa ghép lên nhánh tích hợp. Các thông số `[CHỜ TOẢN CUNG CẤP]` bên dưới sẽ được điền đúng theo giao diện thực tế khi Toản bàn giao (không tự đặt tên nút hoặc URL chưa tồn tại).

---

## 1. Điều kiện mạng và chuẩn bị hai thiết bị
- **Thiết bị 1 (Máy Toản — Ubuntu/GPU):** Chạy server LiveTalking, kết nối WebRTC/Avatar và mở trình duyệt hiển thị hình + phát tiếng KOL AI.
- **Thiết bị 2 (Máy Quỳnh hoặc điện thoại):** Phải kết nối **cùng mạng nội bộ (LAN/Wi-Fi)** với máy Toản.
  - **Không** mở `localhost` hoặc `127.0.0.1` trên điện thoại/máy Quỳnh (vì `localhost` trỏ về chính thiết bị đang mở, không phải máy Toản).
  - Dùng đúng địa chỉ IP LAN và cổng do Toản cung cấp (dạng `http://<IP_LAN_TOAN>:<PORT>/...`).
  - Không tự mở port router hoặc công khai server ra Internet.
- Nếu không truy cập được: ghi lại thời điểm, URL đã mở và lỗi trình duyệt; báo Toản kiểm tra bind IP (`0.0.0.0`), firewall hoặc mạng LAN.

---

## 2. Khởi tạo phiên và kiểm tra trước khi gửi
1. **URL trang vận hành / Avatar (máy Toản):** `[CHỜ TOẢN CUNG CẤP — hiện có sẵn các trang nền trong web/ như index.html, dashboard.html, admin.html]`
2. **URL trang gửi bình luận LAN (thiết bị Quỳnh):** `[CHỜ TOẢN CUNG CẤP khi ghép backend tuần 7–8]`
3. **Kết nối Avatar trước khi gửi:**
   - Kiểm tra phiên avatar trên máy Toản đã ở trạng thái kết nối và phát được âm thanh thử (hoặc kiểm tra qua `GET /api/admin/sessions`).
   - Ghi lại `sessionid` avatar đang chạy, mã phiên nguồn `live_id` (tạo mã mới cho mỗi lượt thử có chủ đích), `source` (`simulated` — MÔ PHỎNG), và mã commit đang chạy.
4. **Chọn nguồn bình luận:** Giữ đúng nhãn **`simulated`** (mô phỏng). Không nhập câu hỏi trực tiếp vào chế độ Chat LLM thủ công để thay cho luồng nhận bình luận.

---

## 3. Thao tác gửi bình luận & theo dõi trạng thái (theo kịch bản 5–7 phút)
1. **Kiểm tra câu tư vấn cơ bản (`P01`, `P03`):**
   - Nhập/gửi `P01` (*"M220 giá bao nhiêu?"*) từ thiết bị Quỳnh; chờ avatar trên máy Toản nói xong hoàn toàn rồi mới gửi `P03` (*"Delux M618 Mini còn hàng không?"*).
   - Nghe trực tiếp tại máy Toản hoặc qua chia sẻ màn hình có bật âm thanh (chưa nghe thì ghi `not_observed`, không suy ra từ log).
2. **Kiểm tra ranh giới ngân sách & chống bịa (`B01`, `B02`, `M02`):**
   - Gửi `B01` (dưới 299k → không có chuột phù hợp), `B02` (tối đa 299k → `SP001`), và `M02` (M220 màu hồng → thừa nhận thiếu dữ liệu màu).
3. **Kiểm tra hàng đợi & chống trùng (`F01`, `F03`):**
   - Gửi một batch nhỏ các câu khác `comment_id` liên tiếp, sau đó gửi lại một mã trùng (`source`/`live_id`/`comment_id` giống hệt) để quan sát hệ thống báo trùng và không phát lại lời thoại.
4. **Theo dõi trạng thái & độ trễ:**
   - Quan sát trạng thái trả về (`accepted`, `duplicate`, `rejected`/`full`, `completed`, `failed`/`cancelled` — tên chính xác cập nhật theo API Toản).
   - Đối chiếu trace `request_id`: tách biệt thời gian chờ hàng đợi (`tts_queued` → `tts_start` / worker start) với thời gian xử lý (`agent_done`, `tts_done`) và thời điểm thực sự nghe tiếng đầu tiên trên trình duyệt.

---

## 4. Nhận biết quá tải / lỗi & liên hệ Toản khôi phục
- **Khi quá tải hàng đợi (`full` / bị từ chối ở `L+1`):** Dừng gửi thêm, kiểm tra số mục đang chờ (`pending`), không spam gửi lại liên tiếp.
- **Khi lỗi LLM/TTS, mất tiếng hoặc đứng hàng đợi:**
  - Ghi lại thời điểm, `live_id`, `comment_id`, `request_id` và ảnh/video màn hình.
  - `[CHỜ TOẢN CUNG CẤP tên nút/API dừng phát, hủy waiting, reset phiên khi ghép UI tuần 7–8]`
  - Liên hệ Toản để khôi phục phiên/worker; sau khi khôi phục, gửi thử 1 bình luận mới về Logitech M220 để xác nhận luồng nói hoạt động lại bình thường trước khi tiếp tục.

---

## 5. Ảnh màn hình giao diện thực tế
- *(Bổ sung ảnh chụp màn hình đúng giao diện Toản bàn giao sau khi mở URL LAN tuần 7–8; không dùng ảnh giao diện giả hoặc đặt tên nút chưa tồn tại).*
