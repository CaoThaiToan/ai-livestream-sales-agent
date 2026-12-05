# Chốt nền tuần 7–8 theo xác nhận người vận hành — 06/12/2026

## Căn cứ và quyết định

Toản phản hồi sau bộ hướng dẫn thử đầy đủ:

> đã test xong toàn bộ phần tesst mà bạn hướng dẫn, công việc đã ổn hoàn toàn. Bạn hãy kiểm tra 1 lần nữa cho tôi công việc đến tuần 8 của tôi và quỳnh đã hoàn thành xong hay chưa. Nếu đã hoàn thành xong hãy push lên git, sau đó hãy lên plan cụ thể cho tôi trước khi bắt đầu tuần 9 và hoàn thành đồ án

Ghi nhận đây là xác nhận của người vận hành cho toàn bộ phạm vi đã hướng
dẫn, tiếp nối các xác nhận 05/12; không phải quan sát nghe độc lập của
công cụ hoặc chữ ký riêng của Quỳnh. Phạm vi được báo đạt gồm: 10 câu tuần
7; nội dung/luồng tuần 8; pause nhận/xử lý, hủy/dừng; F04 đầy queue; lỗi và
khôi phục, ngắt avatar/restart; hai phiên 20–30 phút theo hướng dẫn và
quay lui có tiếng. Giờ/thời lượng cụ thể, mã lượt, lời đáp nguyên văn và
clip chưa được cung cấp, nên để trống.

**Quyết định: chấp nhận hoàn thành nền chức năng tuần 7–8 của Toản và
Quỳnh theo kiểm thử mã + xác nhận thủ công của Toản, với giới hạn bằng
chứng ghi dưới đây.** Không còn lỗi chức năng chặn được phát hiện qua rà
soát cuối. Chưa gọi đây là archive đo/clip đầy đủ hoặc nghiệm thu toàn bộ
mục tiêu cuối của đồ án.

## Biến thể thử lỗi và giới hạn

- E01 là thiếu API key, agent error/failed, rồi restart bình thường/SID
  mới và nghe lại. Không tuyên bố lỗi mạng một lần hoặc phục hồi cùng SID.
- E02 là token TTS thử bị từ chối, không audio/không completed giả, rồi
  restart bình thường/SID mới. Không có hook trả WAV rỗng hoặc một lỗi
  duy nhất rồi tự phục hồi trong cùng SID. Nhánh WAV rỗng/im lặng được
  kiểm offline trong suite, giữ riêng với quan sát dịch vụ thật.
- Quy trình dừng là Stop avatar rồi Ctrl+C có kiểm soát; không hứa cleanup
  sau kill cứng hoặc Ctrl+C tùy ý giữa media.
- `manual-confirmation-matrix.csv` ghi 30 mã ca user_reported; E01/E02 ghi
  documented_variant. Không chép kỳ vọng vào actual_answer hoặc tạo ID,
  độ trễ, số event/clip thiếu. Phiếu preparation cũ vẫn là ảnh chụp chưa chạy.
- Chưa có xác nhận riêng Quỳnh, không ghi Toản xác nhận thay là chữ ký của Quỳnh.

## Kiểm tra mã và sửa nhỏ cuối

- Lệch API/hợp đồng: pause/resume nhận request_id không hợp lệ. Quan sát
  test đỏ cho bốn action, thêm guard trả 400, test xanh và suite **220/220**.
- Guard chỉ xử lý payload sai; UI hợp lệ chỉ gửi request_id cho hủy/dừng,
  không đổi đường audio đã được Toản nghe.
- Sửa mô tả GET status cho đúng answer/product_ids/agent_status đã có từ
  tuần 8; không thay response agent ba trường.
- Fresh mock **20/20**, dữ liệu 15 sản phẩm/SP003-SP012 hết hàng, input
  qua local HTTP **6/6**, fixture dry-run 10 và 21 hợp lệ. Tự động không
  gọi Gemini/Viettel hoặc chứng minh nghe tiếng.
- Git xác nhận chứa nền tuần 7 Toản và commit Quỳnh ffcc0d4/9bb79fe.
  Mã sau sửa guard: `edb7807`; chi tiết/hashes ở manifest.json.

## Phần chuyển tuần 9

Nền này là simulated/replay qua LAN, queue, agent, Viettel Lê Yến và avatar.
Collector TikTok/Facebook thật và truy xuất KG/RAG thực chưa có. Không dùng
quyết định chốt nền để tuyên bố đã hoàn thành nguồn thật hoặc toàn đồ án.
Phần Quỳnh tuần 9 theo docs/week9_quynh_guide.md; kế hoạch Toản được soạn
trước khi triển khai. Thu trace/clip chi tiết trên bản tích hợp tuần 9 để
viết báo cáo; giữ giới hạn hồ sơ hiện tại trung thực.
