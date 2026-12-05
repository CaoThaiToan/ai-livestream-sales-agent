# Xác nhận thủ công của Toản — 05/12/2026

> Cập nhật 06/12: Toản xác nhận toàn bộ bài hướng dẫn đạt. Xem
> [rà soát cuối](final-review-20261206/user-confirmation.md). Phần dưới giữ
> diễn biến trước đó, không phải trạng thái hiện tại.

- Sau lỗi agent thiếu API key trên trang vận hành và hướng dẫn bổ sung
  `LLM_PROVIDER`/`GEMINI_API_KEY`, Toản phản hồi: “đã nghe được”.
- Ghi nhận người dùng nghe được lời đáp ở lượt sau khi xử lý cấu hình.
  Chưa có lời đáp nguyên văn/request ID/clip của lượt thành công trong
  phản hồi này; chưa kết luận đúng nội dung, đủ cuối câu hoặc mã ca cụ thể.
- Ở thời điểm xác nhận nghe đầu tiên, chưa đánh dấu các bài khác là đạt.
- IP LAN kiểm tra khi hướng dẫn tiếp: `192.168.0.102`; địa chỉ có thể đổi
  sau khi đổi mạng hoặc được DHCP cấp lại. Chỉ dùng trong mạng thử hiện tại.

## Xác nhận sau bốn nhóm bài kiểm tra

Toản phản hồi: “hiện tại đax đạt hết tất cả yêu cầu và đầ ra bạn hướng dẫn”.
Phạm vi xác nhận là bốn nhóm trong hướng dẫn ngay trước phản hồi:

| Nhóm bài | Kết quả theo Toản |
|---|---|
| Gửi M220 từ điện thoại cùng LAN, nghe trên máy tính | Đạt; lời đáp giá 299.000 đồng, nghe đủ câu theo tiêu chí hướng dẫn |
| Gửi lại cùng bình luận và gửi mới cùng nội dung | Đạt; duplicate không phát lại, ID mới được xử lý riêng |
| Năm câu liên tiếp M220/Delux/dưới299k/tốiđa299k/SP999 | Đạt; đúng nội dung, thứ tự, không chồng/bỏ/cắt câu theo tiêu chí hướng dẫn |
| Pause xử lý, gửi hai câu, hủy Hub rồi resume | Đạt; chỉ câu M220 phát, câu Hub đã hủy không phát |

Đây là xác nhận người thử trong hội thoại; chưa kèm request ID, clip hoặc
thời gian từng ca. Không tạo các dữ kiện ấy thay người thử. Bộ năm câu vừa
thử chỉ phủ một phần ca tư vấn, không tự điền đủ 10/30 dòng phiếu Quỳnh.
Ở lượt xác nhận bốn nhóm này, chưa có xác nhận riêng cho pause nhận,
dừng lời đang nói, lỗi/khôi phục, hai phiên chạy dài hoặc quay lui.

## Xác nhận thêm pause nhận và dừng lời đang nói

Sau hướng dẫn riêng hai bài dưới đây, Toản phản hồi: “đã đúng với kết quả
bạn dự đoán”. Ghi nhận cả hai đạt theo báo cáo của người thử:

| Nhóm bài | Kết quả theo Toản |
|---|---|
| Pause nhận, gửi mới, resume nhận rồi gửi lại cùng bình luận | Khi pause, bình luận bị từ chối và không vào queue/không phát; sau resume, gửi lại được nhận và avatar trả lời |
| Dừng lượt so sánh DareU EK87/Aula F75 khi đang nói, chờ dọn lượt rồi gửi câu giá M220 | Lời đang nói dừng, phần còn lại không phát lại; câu mới được trả lời bình thường, không lẫn audio cũ |

Đây là xác nhận trong hội thoại, chưa kèm request ID, clip hoặc thời gian
từng thao tác. Khôi phục sau dừng lời đã được người thử xác nhận; chưa suy
rộng sang lỗi dịch vụ, ngắt kết nối, khởi động lại server hoặc quay lui.
Các phản hồi lặp lại cùng nội dung xác nhận không được tính thành lượt
thử độc lập mới.

## Xác nhận sáu câu bổ sung của bộ tuần 7

Sau hướng dẫn sáu câu còn lại, Toản phản hồi: “đã đúng với kết quả , bạn
hãy hướng dẫn tiếp tục hoàn thiện test tuần 8”. Ghi nhận đạt theo tiêu chí
đã hướng dẫn, không coi lời đáp kỳ vọng là bản chép lời đáp thực tế:

| Ca tuần 7 | Câu hỏi | Tiêu chí Toản xác nhận đạt |
|---|---|---|
| Q7-03 | Logitech M220 có dưới 200 nghìn không? | Không; giá 299.000 đồng |
| Q7-05 | Hub Ugreen 70411 còn hàng không? | Hết hàng |
| Q7-06 | Chuột Logitech M220 có độ phân giải bao nhiêu DPI? | 1000 DPI |
| Q7-07 | Chuột Logitech M220 bảo hành bao lâu? | 12 tháng |
| Q7-09 | Mẫu này còn không? | Hỏi lại tên/mã sản phẩm; hướng dẫn thử đầu tiên trên SID mới |
| Q7-10 | Đơn đúng 300 nghìn có miễn phí giao tiêu chuẩn không? | Có, ngưỡng từ 300.000 đồng |

Cùng bốn câu trong nhóm năm câu trước đó, xác nhận đã phủ nội dung 10 câu
tuần 7 của Quỳnh. Chưa có mã lượt, bản chép câu trả lời hoặc thời gian từng
ca để bổ sung phiếu nghe chi tiết; không sửa các phiếu lịch sử thành kết
quả có đo đạc.

Đối chiếu phạm vi các hướng dẫn và xác nhận với bộ tuần 8:

- Nội dung đã được Toản báo đạt: P01, P03, P04, B01, B02, B03, I01, I02,
  M01, M03. Một số câu tuần 7 khác cách diễn đạt nhưng cùng tiêu chí dữ kiện.
- Luồng đã được Toản báo đạt: F01, F02, F03, F05.
- Tổng cộng phủ tiêu chí 14/30 ca theo xác nhận hội thoại; không phải 14
  dòng có đầy đủ request ID/log/đo độ trễ trên một lượt chạy mới.
- Còn 11 câu nội dung: P02, P05, P06, B04, B05, I03, I04, M02, M04,
  A01, A02; cùng F04 và E01–E04 cần thử riêng.

Hồ sơ lượt tiếp: [manual-20261205-01](manual-20261205-01/manual-guide.md).
Bộ results.csv trong đó được tạo mới ở trạng thái chưa chạy; bảng
conversation-coverage.csv ghi riêng phạm vi xác nhận trước khi tạo hồ sơ.
Sau bộ 30 ca còn hai phiên chạy dài và khôi phục/quay lui trên bản ứng viên.
