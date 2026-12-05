# Tiến độ tuần 8 sau tích hợp — 04/12/2026

> Cập nhật 06/12: chốt nền theo Toản xác nhận toàn bộ hướng dẫn và fresh
> 220/220 unit, 20/20 mock, 6/6 input HTTP. Xem
> [kết luận cuối](../reports/week8/final-review-20261206/user-confirmation.md).
> Phần 05/12 dưới đây giữ diễn biến cũ; ID/clip/số đo chưa có không điền
> thay. Tuần 9 chưa triển khai.

> Cập nhật 05/12: đã có xác nhận Toản về LAN gửi từ điện thoại, nghe lời đáp,
> chống trùng/ID mới, năm câu FIFO, pause xử lý/hủy chờ/resume, pause nhận/
> resume nhận và dừng lời đang nói rồi gửi câu mới.
> [Biên bản xác nhận](../reports/week8/manual-confirmations-20261205.md).
> Sáu câu tuần 7 bổ sung cũng đã được Toản báo đạt; tổng phạm vi đã xác
> nhận tương ứng tiêu chí 14/30 ca tuần 8. [Phần thử tiếp](../reports/week8/manual-20261205-01/manual-guide.md).

Đã hoàn thiện phần mã N8–N10 theo kế hoạch, gộp bộ ca/đáp án Quỳnh N11 và
chuẩn bị công cụ ghi bằng chứng cho N11–N14. Tại checkpoint 05/12 chưa
nghiệm thu toàn bộ; 06/12 đã nhận xác nhận người vận hành cho toàn bộ phạm
vi hướng dẫn. Giới hạn archive và biến thể E01/E02 ghi ở kết luận cuối.

- Trang điện thoại: `/comments.html` và `comments.js`, cùng nguồn với server,
  không dùng Chat LLM để thay luồng bình luận.
- API/queue: đủ sáu điều khiển và snapshot/câu trả lời gắn đúng lượt.
- Fixture mới của Quỳnh đã dùng được với CLI replay, giữ tương thích fixture cũ.
- Công cụ chuẩn bị hồ sơ không mạng: `scripts/prepare_week78_acceptance.py`.
- Kết quả kiểm tra và ảnh UI giả API: `reports/week8/integration-20261204/`.
- Tại checkpoint 05/12, N8–N10 có xác nhận cho các nhóm nêu trên nhưng
  lỗi/ngắt kết nối/restart, bộ 30 ca, chạy dài và quay lui chưa được chốt.
  Xác nhận 06/12 đã bao phủ toàn bộ hướng dẫn; nền được chấp nhận. Giới
  hạn hiện tại là thiếu ID/clip/số đo từng lượt và xác nhận riêng Quỳnh,
  cùng phạm vi E01/E02 được thử bằng biến thể cấu hình.

Chi tiết: [trạng thái chung](week78_integration_status.md),
[hướng dẫn vận hành](week8_operator_guide.md).
