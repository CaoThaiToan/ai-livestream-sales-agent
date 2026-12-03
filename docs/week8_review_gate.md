# Cổng rà soát tuần 8 (G0)

Ngày ghi nhận: 03/12/2026 (Asia/Ho_Chi_Minh).

- Toản đã yêu cầu tiếp tục thực hiện tuần 8 trong cuộc trao đổi ngày 03/12. Chỉ đạo này được dùng làm ủy quyền để bắt đầu phần N8–N10 theo kế hoạch đã soạn.
- Bản nền là nhánh `feature/week8-operator`, tách từ commit tuần 7 `87f5986`; avatar/giọng giữ nguyên.
- Kết quả người dùng đã xác nhận trước khi bắt đầu: nghe đủ bộ 10 câu trên máy tính; avatar trên điện thoại nhận đủ câu trả lời, hơi trễ lúc đầu rồi mượt; nghe giọng Lê Yến thấy phù hợp.
- Chưa có xác nhận của Quỳnh về lịch/khối lượng, bộ 30 ca, thao tác trên trang mới hoặc phiếu/clip nghe cho N8–N14. Chưa có kết quả gửi trực tiếp bình luận từ trình duyệt điện thoại đến API có token; N8 sẽ tạo đường đó.
- Mạng LAN thử nghiệm phải là mạng tin cậy; token API nhập trên trang điện thoại qua HTTP chưa được mã hóa đường truyền. Không mở dịch vụ ra Internet.
- N11–N14 chưa triển khai/nghiệm thu; không đánh dấu G14 đạt chỉ dựa trên unit/mock test hoặc trạng thái server.
