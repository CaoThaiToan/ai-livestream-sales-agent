# Kết quả tuần 5 — bản tích hợp Toản và Quỳnh

Cập nhật 30/11/2026 trên nhánh `feature/week6-integration`.

## Phần đã ghép

- Toản: tra cứu có cấu trúc và tích hợp avatar từ `24cafcd`.
- Quỳnh: bộ chấm, tiêu chí CSV, báo cáo và bảng bàn giao từ `3eda6c9` trên nhánh `feature/product-agent`.
- Danh mục chuẩn là `data/products.json`: 15 mã SP001–SP015, 13 sản phẩm còn hàng, SP003/SP012 hết hàng, toàn bộ là dữ liệu mô phỏng. Ba mã DEMO của catalog cũ giữ riêng, không tự ánh xạ sang SP.
- Bảng bàn giao 18 dòng được đối chiếu; xem [kiểm định dữ liệu](../reports/week6/handoff-audit.json).

## Các điểm sửa sau khi nhận bàn giao

1. Giữ bộ lọc của Toản: biên giá `<`/`<=`, tồn kho và hỏi đích danh sản phẩm. Thông số như Ra95/V1 không còn bị nhầm thành mã mẫu lạ; vẫn từ chối M999/SP999.
2. Siết hợp đồng agent: sai kiểu, câu trả lời rỗng, mã không tồn tại hoặc status lạ phải trả `error`, không được âm thầm bỏ mã rồi báo `ok`.
3. Bộ chấm yêu cầu đúng tập mã sản phẩm, đủ thông tin thực sự được hỏi và dữ kiện cấm; hỗ trợ giá triệu/nghìn và dấu phân cách hàng nghìn. Không khớp 450.000 với 1.450.000. Câu “không nhận đơn” được phân biệt với câu nhận đặt hàng.
4. Tiêu chí cũ chưa bắt buộc pin, switch/LED, nguồn điện, số nấc điều chỉnh hoặc khác biệt khi so sánh. Sau khi thêm tiêu chí đúng câu hỏi, mock cũ chỉ đạt [13/20](../reports/week5/mock-results-before-fixes.csv). Lỗi này được giữ làm căn cứ sửa, không hạ tiêu chí để lấy lại tỷ lệ đạt.
5. Bổ sung mock từ mô tả/tính năng danh mục, tôn trọng nhóm hàng/ngân sách/tồn kho. Kết quả mock chỉ kiểm tra dữ liệu và mã cục bộ, không đánh giá Gemini hay tiếng avatar.
6. Script benchmark trả exit code khác 0 khi có ca trượt; mặc định lưu riêng theo mode trong `reports/week5/`, không ghi đè lịch sử tuần 4.

## Bằng chứng và kết quả mới

Kết quả kiểm tra sau tích hợp xem [báo cáo tuần 6](week6_result.md) và [CSV mock mới](../reports/week5/mock-results-integrated.csv). Bộ chấm dựa trên từ khóa/dữ kiện nên người thử vẫn phải đọc câu trả lời để phát hiện mâu thuẫn, nhầm dữ kiện giữa hai sản phẩm hoặc khẳng định ngoài dữ liệu.

Bản [mock 20/20 Quỳnh bàn giao](../reports/week5/mock-results.csv) giữ nguyên và có thể tái hiện với tiêu chí cũ. Không dùng tỷ lệ đó làm kết quả của tiêu chí mới hoặc Gemini thật.

Lịch sử của hai thành viên được giữ riêng tại [báo cáo Toản](week5_toan_result.md) và [báo cáo Quỳnh](week5_quynh_result.md). Đây là bản ghi theo thời điểm, đọc trạng thái hiện hành trong tài liệu này. Toản đã từng xác nhận avatar trả lời đúng với thời gian ước lượng chung 20–35 giây; chưa có bản chép lời/số đo riêng cho từng ca và không suy ra độ chính xác 100% từ xác nhận đó.

## Phần còn lại để nghiệm thu cuối

Chạy câu hỏi thật qua Gemini → Edge TTS → avatar trên bản tích hợp mới, đối chiếu nội dung và điền [phiếu nghiệm thu chung](../reports/week6/final-acceptance.csv). Hướng dẫn ở [kiểm thử cuối tuần 5–6](week56_final_check.md). Chưa có kết quả mới thì giữ `not_run`/`not_observed`.
