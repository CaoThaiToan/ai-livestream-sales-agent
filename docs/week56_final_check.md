# Kiểm thử cuối để chốt tuần 5–6

Mã và dữ liệu được tích hợp trên `feature/week6-integration`. Phần tuần 7 lưu ở nhánh `wip/week7-before-week56-20261130`, chưa áp dụng vào đợt kiểm tra này.

## 1. Kiểm tra mã cục bộ

```bash
cd ~/projects/ai-livestream-sales-agent
source ~/miniconda3/etc/profile.d/conda.sh
conda activate livetalking
python -m unittest discover -s tests -p 'test_*.py' -v
python tests/run_tests.py --mock --output reports/week5/mock-results-rerun.csv
git diff --check
```

Các lệnh này dùng API giả lập; mock đạt không đồng nghĩa Gemini hoặc tiếng avatar đạt. File `mock-results-integrated.csv` lưu lượt kiểm tra tích hợp ngày 30/11; dùng tên mới khi chạy lại để giữ lịch sử.

## 2. Chạy Gemini thật độc lập khi bắt đầu nghiệm thu

Giữ file `.env` hiện có, không gửi/commit khóa API. Chạy:

```bash
python tests/run_tests.py --output reports/week5/gemini-results-final.csv
```

Lệnh sẽ gọi dịch vụ thật cho 20 câu hỏi. Xem từng dòng CSV, kể cả khi tất cả đạt theo từ khóa; giữ cả ca lỗi và không đổi thành `mock`. Kết quả này chưa chứng minh TTS hoặc avatar đã phát được tiếng. Nếu chạy lại dùng tên file mới.

## 3. Thử đường âm thanh trên trình duyệt

Khởi động lại server theo [hướng dẫn timing](week6_timing_guide.md). Trong terminal đang chạy server, nhấn Ctrl+C rồi chạy:

```bash
python app.py --transport webrtc --model wav2lip --avatar_id wav2lip256_avatar1 --tts edgetts --REF_FILE vi-VN-HoaiMyNeural
```

Mở `http://localhost:8010`, kết nối avatar. Mở terminal thứ hai:

```bash
tail -n 0 -f livetalking.log | rg --line-buffered 'latency request_id=|Sales agent status='
```

Mở [final-acceptance.csv](../reports/week6/final-acceptance.csv) bằng Excel/LibreOffice. Phiếu có 29 ca: 1 Echo, 20 câu của Quỳnh, 5 ca biên tuần 5 và 3 ca chính sách. Gửi từng câu ở đúng mode, chờ nói xong mới gửi câu kế tiếp.

Với mỗi lượt, ghi `request_id` từ phản hồi `/human` (DevTools → Network), lời thực tế nghe được, đúng/sai nội dung, nghe đủ hay ngắt, lỗi và số giây từ bấm Send tới tiếng đầu tiên. Nếu chỉ chép văn bản phản hồi mà chưa nghe, giữ `tts_audio_verified=not_observed`. Lượt thất bại phải giữ trong phiếu.

Đọc log cùng request_id để lấy các mốc agent/TTS/audio và ghi thêm vào [latency.csv](../reports/week6/latency.csv) bằng dòng mới. Không lấy `server_audio_start` thay cho tiếng đầu tiên trên trình duyệt. Phiếu không chứa sẵn số đo giả định hoặc bản chép lời từ mock.

## 4. Điều kiện chốt

- Đúng giá, nhóm hàng, tồn kho, điều kiện ngân sách và thông tin được hỏi; không nhận đơn hàng hết kho, không bịa màu/gram/IPX.
- So sánh đủ hai mẫu, dữ kiện gắn đúng từng mẫu. Chính sách miễn phí áp dụng giao tiêu chuẩn từ 300.000 đồng; hỏa tốc có phí riêng.
- Gemini thật trả schema hợp lệ; avatar phát tiếng đầy đủ; từng ca có kết quả và lỗi thực tế.
- Ghi độ trễ quan sát được, chưa có ngưỡng đạt đã chứng minh. Giữ giới hạn nền tảng: Facebook/TikTok thật, collector và chống trùng chưa được nghiệm thu trong tuần 5–6.

Sau khi có phiếu đã điền, đối chiếu các ca trượt trước khi chốt kết quả chung và chuyển sang tuần 7. Không cần khởi động hàng đợi tuần 7 để thử tuần 5–6.
