# Kết quả hoàn thiện tuần 7 — 01/12/2026

> Đây là báo cáo lịch sử 01/12. Bản tích hợp Toản/Quỳnh ngày 04/12 có backend
> và UI tuần 8, plugin Lê Yến và bộ ca Quỳnh. Xem [trạng thái mới](week78_integration_status.md)
> và [xác nhận nghe của Toản ngày 03/12](week8_review_gate.md); các phiếu chưa
> nghe riêng vẫn giữ pending, không tự đổi kết quả lịch sử.

**Phần mã tuần 7 đã hoàn thiện trên nền tuần 5–6 đã xuất bản. Nghiệm thu người nghe/LAN và quyết định giọng cuối vẫn chờ xác nhận.** Nhánh `feature/week7-comments`, commit mã `7e498d5`, thư mục `~/projects/ai-livestream-sales-agent-week7`. Nhánh tuần 5–6 tại thư mục cũ vẫn giữ `8815e61`.

## Đã thực hiện

- Ghép adapter dữ liệu Quỳnh, CLI replay và POST/GET bình luận lên đúng nền mới; không dùng bản agent cũ trong nhánh WIP.
- FIFO tối đa 10 mục chờ mỗi phiên; chống trùng theo nguồn/phiên/comment; request ID riêng, lịch sử hữu hạn.
- End chỉ kết thúc đúng lượt đang chạy. Agent/TTS lỗi hoặc timeout bật cờ hủy trước khi dọn audio; không tăng worker vô hạn khi processor treo.
- Chặn tranh avatar giữa bình luận và Chat/Echo/upload từ lúc tiếp nhận tới end/error. Kết nối lại bằng avatar mới được phép; callback cũ không ảnh hưởng lượt mới.
- Kiểm tra schema, body chunked 8192 byte, timestamp có múi giờ, session, token/LAN; chỉ nhận các transport WebRTC đã hỗ trợ lọc audio hủy.
- Giữ tiếng ngắn/đuôi PCM, callback kết thúc và metadata công khai an toàn. Tách môi trường tuần 7, ghim Edge 7.4.2; không đổi môi trường dùng cho tuần 5–6.
- Chuẩn bị 10 ca với đáp án/phiếu nghe và hướng dẫn gửi từ thiết bị thứ hai.

## Bằng chứng đã chạy

| Lần kiểm tra | Kết quả |
|---|---|
| Unit/integration trên bản tuần 7 | 157/157 đạt; gồm 48 test nền và kiểm tra HTTP thật với dịch vụ phát tiếng giả |
| Benchmark strict mock | 20/20; không gọi dịch vụ thật |
| Dry-run fixture Quỳnh | 7 sự kiện, 6 ID duy nhất; không dùng mạng |
| Dry-run 10 ca tuần 7 | 10 ID duy nhất; phiếu nghe còn pending |
| Review độc lập | Không còn phát hiện chặn trong phạm vi mã đã rà; chưa thay nghiệm thu thiết bị |
| Runtime Hoài My ban đầu | Gemini trả ok/SP003; Edge NoAudioReceived; chỉ nhận PCM im lặng; dừng ở câu đầu |
| Runtime thay thế Emma Multilingual | Outcome `passed`; 10 lượt riêng completed và 1 duplicate; phần demo 600,001 giây, tổng 600,964 giây |

Lượt thay thế dùng **giọng cấu hình riêng `en-US-EmmaMultilingualNeural`**, Edge 7.4.2, Gemini thật, Wav2Lip/GPU và aiortc loopback nhận audio/video. Đây không phải người nghe trên trình duyệt hoặc thiết bị thứ hai. Không tự đổi giọng trong `config.yaml`, không tự fallback giọng cho comment. Lỗi Hoài My và các đối chứng Nam Minh vẫn được giữ trong báo cáo; cập nhật thư viện giúp nhận biết kết nối đóng sớm/retry hữu hạn, chưa chữa được sự cố giọng dài trong các lượt đã thử.

Trạng thái kỹ thuật của lượt thay thế: **đạt bài chạy được mô tả trong báo cáo**. Nguồn đầu vào là mô phỏng, dù fixture có nhãn Facebook. Text gửi sang TTS lưu ở CSV metadata server; không gọi đó là bản chép lại lời đã nghe.

## Còn phải chốt để nghiệm thu tuần 7 đầy đủ

1. Quỳnh nghe tiếng Việt, phát âm, đủ câu và hình miệng/avatar trên trình duyệt; đối chiếu đủ 10 ca. Chốt có chấp nhận giọng thay thế không hoặc thử lại Hoài My khi dịch vụ sẵn sàng.
2. Gửi từ máy/điện thoại thứ hai trong LAN tới SID trên máy Toản, có token riêng và video/phiếu nghe.
3. Gửi 5 bình luận liên tiếp và duplicate trên luồng phát tiếng thật; ghi thứ tự, không chồng, không phát lại. Test FIFO/duplicate tự động đã đạt nhưng không thay quan sát này.
4. Giữ các mục chưa quan sát là `pending_manual`; không đánh dấu tuần 7 nghiệm thu toàn bộ chỉ vì unit xanh hoặc HTTP202.

## File bàn giao

- [Hướng dẫn từng bước và lệnh chạy](huong_dan_test_tuan_7.md).
- [Hợp đồng bình luận và giới hạn](week7_comment_contract.md).
- [Tóm tắt máy đọc được](../reports/week7/verification-summary.json), [unit log](../reports/week7/unittest.txt), [mock CSV](../reports/week7/mock-results.csv).
- [Runtime gốc thất bại](../reports/week7/runtime-probe.json), [runtime giọng thay thế](../reports/week7/runtime-probe-alternative-voice.json), [cấu hình/hash lúc khởi động](../reports/week7/runtime-probe-alternative-startup.json).
- [Chẩn đoán TTS](../reports/week7/tts-diagnosis.md), [text đầu vào TTS từ metadata](../reports/week7/runtime-tts-text.csv), [đối chiếu dữ kiện ở text server](../reports/week7/runtime-content-review.csv), [phiếu 10 ca chưa nghiệm thu](../reports/week7/manual-acceptance.csv).
- [Kế hoạch chi tiết tuần 8 N8–N14](ke_hoach_chi_tiet_tuan_8.md). File Word: `Ke_hoach_chi_tiet_tuan_8_KOL_AI_2026-12-01.docx` trong thư mục `Đồ án chuyên ngành`.

Tuần 8 **mới lập kế hoạch, chưa triển khai** trang vận hành, pause/cancel/stop, bộ 30 ca hay phiên chạy 20–30 phút. Lượt chạy 10 phút ở trên thuộc kiểm tra kỹ thuật tuần 7, không phải chạy dài tuần 8. Cần xem và thống nhất kế hoạch trước khi bắt đầu phần triển khai đó.
