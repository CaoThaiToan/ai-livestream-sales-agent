# Kiểm tra mức sẵn sàng tuần 7 — 01/12/2026

> Đây là ảnh chụp **trước** đợt hoàn thiện tuần 7 trên nền `8815e61`. Tình trạng và bằng chứng bàn giao mới nằm trong [kết quả tuần 7](week7_result.md); cách chạy nằm trong [hướng dẫn nghiệm thu](huong_dan_test_tuan_7.md). Giữ phần dưới để truy nguyên các vấn đề ban đầu.

**Kết luận: tuần 7 đã có mã nháp, chưa hoàn thành và chưa tích hợp.**

## Bằng chứng kiểm tra

- Bản nền tuần 5–6: `feature/week6-integration`, commit `7754274`, đã chứa hai commit Quỳnh `3eda6c9` và `84b3218`. Fetch GitHub ngày 01/12 chưa thấy nhánh tích hợp này trên remote.
- Tuần 7: `wip/week7-before-week56-20261130`, commit `92a9b87`, tách từ `24cafcd`, trước đợt ghép/sửa tuần 5–6. Chưa có các sửa agent, mock, bộ chấm và fixture mới trên bản nền.
- Xuất bản nháp sang thư mục tạm và chạy kiểm thử bằng môi trường livetalking với khóa giả, không gọi dịch vụ thật: **32/32 test đạt**, trong đó có các test hàng đợi. [Log](../reports/retest-20261201/week7-draft-unit-tests.txt).
- Kết quả test của nhánh cũ không chứng minh hàng đợi đã hoạt động trên bản nền mới hoặc có tiếng trên trình duyệt.

## Mã đã có trên nhánh nháp

POST nhận bình luận và GET trạng thái; kiểm tra trường/độ dài; chống trùng; hàng đợi FIFO hữu hạn; worker gọi agent; callback kết thúc audio; dọn hàng đợi khi phiên avatar đóng. Chỉ có nhãn `simulated`/`replay`, chưa có collector TikTok thật.

## Những việc còn thiếu hoặc cần sửa

1. **Ghép đúng bản nền.** Đưa phần tuần 7 lên nền `7754274`, giữ các sửa tuần 5–6. Không chuyển sang nhánh nháp cũ rồi coi đó là bản tích hợp hiện tại.
2. **Adapter bình luận.** Fixture Quỳnh dùng `source=mock`, `platform`, `live_video_id`, `message`; endpoint nháp chỉ nhận đúng `sessionid`, `source=simulated|replay`, `live_id`, `comment_id`, `text`, `created_at`. Gửi fixture hiện tại vào validator bị từ chối. Cần ánh xạ và kiểm thử, giữ định danh phiên/nền tảng trong khóa chống trùng.
3. **Xử lý timeout.** Trong `server/comment_queue.py` của nhánh nháp, timeout đánh dấu thất bại nhưng chưa bật cờ hủy cho audio cũ trước khi xử lý mục tiếp. Tái hiện cục bộ xác nhận cờ vẫn chưa bật. Cần dừng/loại đầu ra cũ và quy định phục hồi; chưa chứng minh đã nói chồng bằng thử thực tế.
4. **Trạng thái hoàn tất.** Callback audio-end có thể chuyển mục còn `waiting` sang `completed` dù chưa chạy processor. Đã tái hiện cục bộ; chỉ cho hoàn tất mục đang phát/xử lý phù hợp và xác thực đúng lượt.
5. **Nghiệm thu thật.** Chưa có video/log một bình luận từ thiết bị khác tự tới avatar, 5 bình luận liên tiếp, chống trùng khi phát tiếng, và demo khoảng 10 phút.

Các vị trí trên thuộc nhánh WIP, không phải file đang chạy trên nhánh tuần 5–6. Bản rà soát này chưa sửa mã tuần 7.

## Trình tự test tuần 7 sau khi hoàn thiện các điểm trên

| Thứ tự | Ca thử | Kỳ vọng và bằng chứng |
|---|---|---|
| 1 | Chạy lại test tuần 5–6 và test queue trên cùng bản tích hợp | Đạt cả phần cũ và mới; ghi commit và log |
| 2 | Thiết bị khác cùng LAN gửi một bình luận | HTTP 202, request_id; avatar tự nói đúng, không nhập lại Chat LLM; ghi video |
| 3 | Gửi lại cùng khóa bình luận | duplicate, cùng request_id; không thêm lượt phát tiếng |
| 4 | Giữ nội dung, đổi comment_id | Nhận và xử lý lượt mới |
| 5 | Gửi 5 bình luận liên tiếp | Đúng thứ tự, mỗi lượt một lần, chờ kết thúc; nghe không chồng/ngắt |
| 6 | Text rỗng, thiếu trường, 501 ký tự, timestamp sai | Từ chối rõ ràng; không gọi agent/TTS |
| 7 | Lấp đầy hàng đợi | Từ chối mục vượt giới hạn đã công bố; không bỏ âm thầm; xác định số mục đang xử lý so với đang chờ |
| 8 | LLM/TTS lỗi hoặc timeout | Trạng thái đúng, không phát audio cũ muộn; mục sau phục hồi đúng quy tắc |
| 9 | Ngắt/kết nối lại avatar | Dọn worker và mục cũ; không rò luồng hoặc phát lời của phiên trước |
| 10 | Demo liên tục khoảng 10 phút | Đối chiếu ít nhất 10 ca có đáp án; lưu nguồn, mã, nội dung, tiếng, thời gian và lỗi |

`completed` chỉ chứng minh đã nhận tín hiệu kết thúc audio ở server. Kết quả nghe được phải ghi riêng. Muốn công bố nguồn TikTok thật cần thêm bằng chứng collector nhận comment thật; mô phỏng phải giữ nhãn mô phỏng.

Không gọi `/api/comments` trên bản tuần 5–6 để nghiệm thu tuần 7: route này hiện chưa có trên nhánh đó. Lệnh thử HTTP cụ thể sẽ phụ thuộc schema được chốt sau khi ghép adapter.
