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

## KOL Studio tuần 10

Ứng dụng nhận bình luận TikTok hoặc bình luận mô phỏng, điều phối lượt tư vấn, tra cứu đồ thị trong `data/week9/` và phát nhân vật qua WebRTC. Minh Anh V11 có cử chỉ tay và chuyển động đầu. Thu Hà và Hoàng Nam sử dụng video chân dung có đồng bộ khẩu hình. Có sáu giọng Viettel. Khi mở dự phòng, văn bản trả lời có thể được gửi tới Microsoft Edge rồi đọc bằng eSpeak NG tại máy nếu hai dịch vụ trực tuyến gặp lỗi.

Bộ thu chỉ đọc bình luận. Để đưa hình và tiếng tới người xem, cần cấu hình đầu ra OBS riêng và có quyền phát trên nền tảng. Ghi hình tại máy chưa xác nhận phát công khai.

### Cài trên Ubuntu

1. Dùng Python 3.12 trong môi trường riêng. Cài PyTorch phù hợp với GPU theo [hướng dẫn LiveTalking](README.md), sau đó chạy các lệnh sau từ thư mục gốc của dự án.

```bash
python -m pip install -r requirements.txt -r requirements-agent.txt
python -m venv .venv-collector
.venv-collector/bin/python -m pip install -r requirements-collector.txt
```

2. Lấy tài nguyên từ [mục 2.1 của LiveTalking](README.md#21-下载模型) theo điều kiện sử dụng của tác giả. Đặt `wav2lip256.pth` thành `models/wav2lip.pth`, giải nén bộ `wav2lip256_avatar1` vào `data/avatars/wav2lip256_avatar1/` sao cho có `coords.pkl`, `face_imgs/` và `full_imgs/`. Hai tài nguyên này nằm ngoài Git. Ảnh tham chiếu trong tests chỉ dùng kiểm thử.
3. Chuẩn bị Chrome, Zenity cho giao diện Desktop và espeak-ng nếu dùng giọng máy. Khai báo GEMINI_API_KEY và VIETTEL_TTS_TOKEN trong môi trường hoặc tệp .env cục bộ. Có thể nhập khi khởi động. Không chia sẻ khóa, thư mục .week9-private hoặc nhật ký phiên thật.
4. Chạy `python scripts/launch_studio.py studio` để mở Studio ở cổng 8010. Nếu muốn thêm mục ứng dụng Ubuntu, chạy `python -m scripts.install_studio_shortcut` bằng Python của môi trường máy chủ. Chạy lại sau khi di chuyển thư mục.
5. Chọn người dẫn, nghe thử rồi bắt đầu phiên. Dùng “M220 giá bao nhiêu?” để đối chiếu mức giá mô phỏng 299.000 đồng. Dịch vụ thật có thể tính phí.

### Kiểm thử ngoại tuyến

```bash
python -m unittest discover -s tests -v
.venv-collector/bin/python -m unittest tests.test_live_normalization tests.test_tiktok_probe
python tests/week7/check_data.py
node tests/comment_ui_test.js
python scripts/replay_comments.py --session-id validation-only --input tests/week7/comments_week7.json --dry-run
```

Hai ca cần TikTokLive có thể được bỏ qua trong môi trường chính và chạy riêng ở lệnh thứ hai. Các bộ có ca trùng nhau. Kiểm thử ngoại tuyến chưa xác nhận phiên TikTok, chất lượng nghe hoặc hoạt động liên tục trên máy mới.

- [Vận hành, giới hạn nhật ký và xử lý lỗi](docs/week9_operator_guide.md)
- [Kiểm tra chuyển động V11](docs/week9_gestures_vi.md)
- [Đối chiếu dữ liệu và đồ thị](docs/week9_graph_contract.md)
- [Hồ sơ tích hợp trước đây](docs/week78_integration_status.md)
