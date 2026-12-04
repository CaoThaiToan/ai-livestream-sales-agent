# Làm rõ mục tiêu đầu ra — 04/12/2026

Nguồn: chỉ đạo trực tiếp của Toản trong phiên tiếp nối handoff
`codex_handoff_01a22878_recent.md`, kèm sơ đồ máy đang livestream TikTok
chuyển bình luận về máy có KOL AI. Đây là ghi nhận yêu cầu, không phải
biên bản đã nghiệm thu hoặc thiết kế triển khai đã được duyệt.

## Yêu cầu người dùng đã xác định

- Đầu ra chính là KOL AI tự nhận và phản hồi bình luận livestream **thật**.
- TikTok là nguồn cần ưu tiên kiểm chứng theo sơ đồ; có thể dùng phiên live
  của Toản hoặc của người khác. Facebook là nền tảng khác có thể xem xét.
- Luồng đích: bình luận thật → bộ nhận/chuẩn hóa → chống trùng/hàng đợi →
  truy xuất tri thức sản phẩm/chính sách bằng Knowledge Graph/RAG → LLM
  tạo câu trả lời → TTS → avatar KOL AI phát lời.
- Người dùng nêu rõ Knowledge Graph/RAG là thành phần của mục tiêu;
  không tự loại thành phần này khỏi phạm vi chỉ vì mã hiện tại chưa có.
- Bình luận mô phỏng chỉ là phương án dự phòng trong trường hợp không
  lấy được bình luận thật. Mô phỏng không thay thế điều kiện hoàn thành
  đầu ra chính. Phân biệt đầu vào mô phỏng với dữ liệu catalog mô phỏng.
- Không tự chuyển việc nhận nguồn thật thành tính năng tùy chọn hoặc
  mặc định để sang tuần cuối. Phải cập nhật kế hoạch theo yêu cầu này.

## Ranh giới cần diễn đạt chính xác

- Cần chọn một phiên live đang hoạt động để kết nối; mục tiêu đọc bình
  luận từ phiên của mình/người khác chưa phải bảo đảm truy cập mọi phiên
  TikTok trong mọi điều kiện hoặc thu thập toàn bộ TikTok.
- Sơ đồ hiện thể hiện bình luận đi về máy KOL AI và avatar nói trên máy
  đó. Việc đưa hình/tiếng trở lại livestream là chiều tích hợp riêng,
  chưa được chỉ đạo rõ trong lần làm rõ này.
- Knowledge Graph và RAG không đồng nghĩa. Thiết kế cần xác định cách
  biểu diễn thực thể/quan hệ và truy xuất bằng chứng thực sự; không chỉ
  đổi tên phần lọc JSON hiện có thành GraphRAG.

## Khoảng thiếu đã kiểm tra trong mã hiện tại

Bản đối chiếu: nhánh `feature/week8-operator`, commit `6de68cc`.

- `server/comment_queue.py` chỉ nhận `simulated`/`replay`, chưa có collector
  TikTok/Facebook thật.
- `agent/service.py` gọi bộ lọc `agent/query.py`, đưa dữ liệu JSON và chính
  sách vào prompt; chưa có đồ thị tri thức hoặc retriever dựa trên đồ thị.
- Đã có hàng đợi/API điều khiển và đường agent → TTS → avatar để tái sử dụng.
- Chưa có trang gửi/giám sát bình luận tuần 8 và bằng chứng nghiệm thu
  30 ca, chạy dài, khóa bản/quay lui tuần 8.
- Kiểm tra offline ngày 04/12: 206 unit/integration test và 20/20 mock đạt;
  không chứng minh đã nhận bình luận thật hoặc có Knowledge Graph/RAG.

## Hướng khảo sát tiếp theo (đề xuất kỹ thuật)

Ưu tiên chứng minh nhận được nội dung và ID bình luận từ một phiên
TikTok LIVE cụ thể trước khi nối dịch vụ LLM/TTS. Sau đó thiết kế adapter
vào queue hiện có và lớp truy xuất tri thức; giữ giọng Lê Yến/avatar hiện tại.
Chỉ công bố thành công khi có bằng chứng cùng một bình luận thật đi
xuyên suốt tới lời đáp nghe được của avatar.

Tài liệu thư viện được đọc ngày 04/12/2026:
[TikTokLive](https://github.com/isaackogan/TikTokLive). Tác giả mô tả
kết nối bằng `unique_id` và nhận `CommentEvent`, đồng thời ghi rõ là thư
viện không chính thức/chưa phải API production. Đây là căn cứ cho hướng
thử, không phải bằng chứng đã kết nối thành công trên máy Toản.

Khi kế hoạch cũ thu hẹp đích thành mô phỏng hoặc loại KG/RAG khỏi mục
tiêu chính, yêu cầu người dùng ghi tại đây được ưu tiên; tài liệu cũ cần
được cập nhật khi chốt thiết kế và kế hoạch thực hiện mới.
