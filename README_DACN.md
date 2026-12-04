# AI Livestream Sales Agent

Đồ án: Nghiên cứu, xây dựng và phát triển AI Agents hỗ trợ
tự động hóa trong hoạt động Marketing.

## Thành viên
- Toản: quản lý project, Git, avatar và tích hợp hệ thống.
- Quỳnh: dữ liệu sản phẩm, agent tư vấn và đánh giá.

## Nền tảng
Dự án phát triển dựa trên LiveTalking:
https://github.com/lipku/LiveTalking

Giữ nguyên lịch sử mã nguồn và giấy phép gốc.
Các phần nhóm phát triển sẽ được ghi nhận theo từng phiên bản.

## Tiến độ
- Đã tích hợp agent tư vấn danh mục 15 sản phẩm/chính sách, Gemini, TTS/avatar,
  API bình luận, hàng đợi và trang vận hành LAN tuần 7–8.
- Đã gộp hai nhánh tuần 7–8 của Quỳnh; có bộ 10 câu và 30 ca nghiệm thu.
- Nghiệm thu đầy đủ hai thiết bị/âm thanh, chạy dài và khóa N14 vẫn cần
  kết quả thực; kiểm thử offline không thay thế các bước này.
- [Trạng thái tích hợp Toản/Quỳnh](docs/week78_integration_status.md).
- [Hướng dẫn chạy và test tuần 7–8](docs/week8_operator_guide.md).
- [Mục tiêu cuối đã làm rõ: bình luận thật và Knowledge Graph/RAG](docs/output_requirements_clarification.md).

## Dữ liệu và cấu hình
- data/products.json và data/store_policy.md: danh mục và chính sách đang được agent sử dụng.
- models/ và data/avatars/: tải riêng theo hướng dẫn LiveTalking.
- Không đưa API key hoặc file .env thật lên Git.
