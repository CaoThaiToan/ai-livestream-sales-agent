# Bản tích hợp tuần 7–8 của Toản và Quỳnh — 04/12/2026

## Phạm vi đã gộp

- Toản: nền tuần 7 `87f5986` (queue/agent/TTS/avatar và plugin Viettel Lê Yến),
  API điều khiển tuần 8 `6de68cc` cùng trang vận hành bổ sung trong đợt này.
- Quỳnh: `ffcc0d4` (9 file tuần 7) và `9bb79fe` (8 file tuần 8). Nhánh tuần
  8 của Quỳnh chứa cả commit tuần 7; merge một lần giữ lịch sử cả hai.
- Dùng worktree tuần 8; không sửa bản tuần 5–6 hoặc tuần 7 đang lưu riêng.

Yêu cầu người dùng: hoàn thiện nền và hồ sơ tuần 7–8 của cả hai trước khi
làm tiếp nguồn bình luận thật và Knowledge Graph/RAG. Điều này không thay
đổi mục tiêu cuối đã ghi tại [yêu cầu đầu ra](output_requirements_clarification.md).

## Những gì đã có trong bản tích hợp

- API bình luận/queue/điều khiển có xác thực, FIFO/chống trùng, hủy/dừng và
  câu trả lời gắn request ID.
- Trang `/comments.html`: gửi từ trình duyệt điện thoại, theo dõi queue/
  câu trả lời, explicit replay giữ ID, sáu điều khiển và token trong bộ nhớ.
- Bộ 10 câu tuần 7, 6 ca đầu vào và 30 ca tuần 8 của Quỳnh.
- Replay tương thích fixture chuẩn mới của Quỳnh và fixture mock cũ;
  kiểm tra toàn bộ đầu vào trước khi gửi, không tự retry, dry-run không mạng.
- Công cụ `prepare_week78_acceptance.py` tạo hồ sơ mới không ghi đè: 21 câu
  có thể gửi, 9 thao tác riêng, kết quả ban đầu chưa chạy, manifest/hash.
- [Hướng dẫn chạy hai thiết bị và nghiệm thu](week8_operator_guide.md).

## Ranh giới bằng chứng

Các báo cáo Quỳnh đẩy ngày 02/12 trên nền `8815e61` là ảnh chụp lịch sử:
backend mới chưa có trên nhánh của Quỳnh khi lập báo cáo. Nay mã đã gộp,
nhưng các ô chưa chạy vẫn chưa thành đạt. Hồ sơ gốc được giữ nguyên.

| Mục | Bằng chứng/trạng thái |
|---|---|
| Dữ liệu | 15 sản phẩm; SP003/SP012 hết hàng; chính sách/catalog mô phỏng |
| Nghe trước khi gộp | Toản đã xác nhận nghe đủ 10 câu, điện thoại nhận media, chọn Lê Yến; xem week8_review_gate.md |
| Bộ 10 câu riêng của Quỳnh | Phiếu voice_results.csv còn chưa chạy; không tự kế thừa bằng chứng bộ 10 câu khác |
| Kiểm thử mã | Xem báo cáo integration-20261204; tách rõ offline/browser giả API với dịch vụ thật |
| Hai thiết bị gửi qua trang mới | Cần Toản/Quỳnh thực hiện và nghe trên máy Toản |
| 30 ca tuần 8 | Bộ câu hỏi/đáp án đã gộp; chưa có kết quả nghiệm thu thực |
| Hai phiên 20–30 phút | Chưa chạy trên dịch vụ/âm thanh thật trong đợt gộp |
| Khóa N14 | Chưa đạt; cần đủ kết quả thủ công và quay lui có tiếng |

Môi trường công cụ lúc gộp chưa có server tại 8010, không có token Viettel
hoặc khóa Gemini trong môi trường/.env tuần 8. Không tự đọc/sao chép bí mật
từ thư mục khác và không điền thay các kết quả nghe. Kiểm thử tự động dùng
môi trường Python tuần 7 đã cài; Python hệ thống thiếu dependency.

## Hash và tài liệu cũ

Catalog nội dung không đổi. SHA256 byte LF trong Git:
`2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f`.
Hash `e57b2143...` Quỳnh ghi là cùng file sau chuyển CRLF trên Windows.
Chính sách có hash `1c86bc23...` trùng. Manifest mới ghi raw/LF/CRLF;
không sửa các hash lịch sử để giả thành cùng môi trường.

Mô tả runner trong báo cáo Quỳnh ngày 02/12 nói tới phiên bản cũ.
`tests/run_tests.py` hiện có kiểm tra schema/ID/dữ kiện và không mặc định
ghi đè kết quả tuần 4; tuy nhiên vẫn không dùng được CSV nghiệm thu tuần 8.

## Điều kiện để nói “hoàn tất toàn bộ tuần 7–8”

1. Toản mở đúng bản tích hợp, giọng Lê Yến, Gemini và token API; Quỳnh tự
   gửi trên điện thoại, ghi 6 ca đầu vào + 10 ca nghe tuần 7 theo bộ của mình.
2. Thực hiện 30 ca, nghe/ghi riêng nội dung, audio, flow; không còn lỗi
   nghiêm trọng về giá/tồn kho/sản phẩm, chồng lời hoặc audio sau hủy.
3. Hai phiên chạy dài, đủ log/thời gian, phục hồi và phiên đạt sau sửa cuối.
4. Khóa commit/dữ liệu/dependency, thử quay lui và nghe lại ca giá/hết hàng/
   duplicate; Quỳnh đối chiếu hồ sơ và xác nhận.

Không bỏ các bước này và không gọi kiểm thử mock là nghiệm thu toàn bộ.
