# Bản tích hợp tuần 7–8 của Toản và Quỳnh — cập nhật 06/12/2026

> **Kết luận:** chấp nhận nền tuần 7–8 theo test mã và Toản xác nhận đã
> hoàn tất toàn bộ hướng dẫn. Fresh 220/220 unit, 20/20 mock, 6/6 input
> HTTP; xem [rà soát cuối](../reports/week8/final-review-20261206/user-confirmation.md).
> E01/E02 là biến thể cấu hình ghi rõ. Chưa có số đo/clip từng lượt hoặc
> xác nhận riêng Quỳnh. Bình luận thật và KG/RAG là phần tuần 9.

## Diễn biến 05/12 trước xác nhận cuối

> Cập nhật 05/12: Toản xác nhận đạt các nhóm kiểm tra vừa được hướng dẫn:
> điện thoại gửi/nghe trên máy tính, duplicate/ID mới, năm câu FIFO và
> pause xử lý/hủy chờ/resume; sau đó xác nhận thêm pause nhận/resume nhận
> và dừng lời đang nói rồi gửi câu mới. Xem [biên bản xác nhận](../reports/week8/manual-confirmations-20261205.md).
> Sau đó Toản xác nhận thêm sáu câu còn lại của bộ tuần 7. Đối chiếu tiêu
> chí đã phủ nội dung 14/30 ca tuần 8; xem [hướng dẫn lượt tiếp](../reports/week8/manual-20261205-01/manual-guide.md).
> Xác nhận này không tự nghiệm thu toàn bộ 30 ca, chạy dài hoặc quay lui.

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
| Bộ 10 câu riêng của Quỳnh | Toản đã xác nhận nội dung/nghe theo bốn câu trước và sáu câu bổ sung ngày 05/12; chưa kèm ID/clip; giữ nguyên phiếu voice_results.csv lịch sử |
| Kiểm thử mã | Fresh 06/12: 220/220 unit, 20/20 mock, 6/6 input HTTP; xem final-review-20261206 |
| Hai thiết bị gửi qua trang mới | Toản xác nhận đạt 05/12; xem biên bản bốn nhóm test |
| Duplicate, ID mới, năm câu FIFO, pause xử lý/hủy chờ/resume | Toản xác nhận đạt 05/12 theo hướng dẫn; chưa kèm ID/clip từng ca |
| Pause nhận/resume nhận; dừng lời đang nói rồi gửi câu mới | Toản xác nhận đạt 05/12; không lẫn audio cũ theo tiêu chí hướng dẫn; chưa kèm ID/clip từng ca |
| 30 ca tuần 8 | Toản xác nhận toàn bộ hướng dẫn đạt 06/12; phủ 30 mã với E01/E02 documented variants; chưa có phiếu/log từng lượt |
| Hai phiên 20–30 phút | Thuộc phạm vi Toản xác nhận đã hoàn tất; chưa có giờ/thời lượng/clip cụ thể |
| Quay lui có tiếng | Thuộc phạm vi xác nhận người thử; bằng chứng offline trước đó giữ riêng |
| Khóa nền N14 | Chấp nhận theo vận hành + test mã, kèm giới hạn hồ sơ; chưa có archive đo đầy đủ hoặc xác nhận riêng Quỳnh |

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

## Tiêu chí chốt nền và kết luận 06/12

1. Toản mở đúng bản tích hợp, giọng Lê Yến, Gemini và token API; Quỳnh tự
   gửi trên điện thoại, ghi 6 ca đầu vào + 10 ca nghe tuần 7 theo bộ của mình.
2. Thực hiện 30 ca, nghe/ghi riêng nội dung, audio, flow; không còn lỗi
   nghiêm trọng về giá/tồn kho/sản phẩm, chồng lời hoặc audio sau hủy.
3. Hai phiên chạy dài, đủ log/thời gian, phục hồi và phiên đạt sau sửa cuối.
4. Khóa commit/dữ liệu/dependency, thử quay lui và nghe lại ca giá/hết hàng/
   duplicate; Quỳnh đối chiếu hồ sơ và xác nhận.

Không bỏ các bước này và không gọi kiểm thử mock là nghiệm thu toàn bộ.

Toản xác nhận đã thực hiện toàn bộ hướng dẫn. Hồ sơ cuối ghi lời xác nhận
theo từng phạm vi, không tạo dữ liệu thiếu. Có thể chuyển nền tuần 7–8
sang triển khai tuần 9; archive số đo/clip và xác nhận riêng Quỳnh vẫn là
giới hạn hồ sơ. Mốc 14/30 trong diễn biến 05/12 không còn là trạng thái mới.
