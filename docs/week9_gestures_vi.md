# Kiểm tra cử chỉ trong KOL Studio V11

Đóng cửa sổ Studio cũ sau khi kết thúc phiên. Mở lại **KOL Studio** từ Desktop. Để trống tên kênh và chọn **Bắt đầu phiên** để thử bình luận mô phỏng. Thử trong Studio vẫn có thể gọi dịch vụ AI và giọng nói đã cấu hình.

- [So sánh V10 và V11 khi cầm bìa, giơ ngón cái và vẫy tay](../.week9-build/kol-gestures-v11.mp4). Bản này không có âm thanh.
- [Xem 14 tình huống có nhãn](../.week9-build/kol-gestures-v11-actions.mp4). Mỗi mục dài 4 giây. Bản thử dùng tư thế cầm bìa, đủ 13 cử chỉ tay và 12 chuyển động đầu.
- [Nghe sáu lượt trả lời qua hàng chờ, Wav2Lip và WebRTC](../.week9-build/kol-studio-v11.mp4). Video dùng lời thoại và âm thanh mẫu cục bộ.
- [Xem riêng chuyển động đầu V6](../.week9-build/kol-gestures-v6-actions.mp4) để đối chiếu.

## Xem toàn khung

Studio mở lần đầu ở **1×**. Bấm **1×** để xem gần hơn, bấm **1,25×** để trở lại khung rộng. Trình duyệt lưu lựa chọn nếu cho phép lưu cục bộ. Luồng WebRTC vẫn giữ 576 × 768 ở cả hai chế độ. Khi mở phiên, avatar giữ bìa bằng hai tay. Chọn **1×** để quan sát cả hai khuỷu tay và mép bìa.

## Kiểm tra cổ và vai trong V11

V11 nâng vai và phần giữa vòng cổ cùng lúc 5 pixel ở khung 576 × 768. Mức dịch chuyển giảm dần về phía cằm và thân. Ánh sáng dưới cằm được hiệu chỉnh trên từng khung gốc trước chuyển động đầu. Hai bàn tay giữ bìa, bàn tay giơ ngón cái và tay chống hông dùng chi tiết từ các đoạn cận cảnh do LTX tạo trên máy. Trong video so sánh, xem giây 2 và giây 6. Khi chào, các khớp ngón tay co duỗi lệch nhịp và cổ tay đổi hướng hai lần qua mỗi bên.

Trong video có nhãn, so sánh lúc cầm bìa ở giây 14 với lúc giơ ngón trỏ ở giây 18. Quan sát đường tóc tiếp giáp cổ và hai đầu vòng cổ khi bìa đi xuống rồi trở lại. Vùng này lấy từ khung hình đang nói trong mọi tư thế. Vai vẫn chuyển động khi giơ tay.

Xem chậm các đoạn 0–4 và 8–12 giây khi vẫy tay, 28–32 giây khi giơ hai ngón và 36–40 giây khi giơ ngón cái. Kiểm tra cả chiều giơ và hạ tay, nhất là lúc ngón tay đi qua tóc hoặc sát vai. Đoạn 4–8 giây cho thấy bàn tay đặt lên ngực.

## Thử từng lượt

Mở phiên mới và gửi “Tư vấn cho mình” để xem avatar điều chỉnh bìa. Đợi avatar nói xong, lặp lại hai lần để kiểm tra việc luân phiên. Sau đó thử gửi câu tiếp theo trong lúc avatar đang nói để kiểm tra hàng chờ. Cử chỉ được chọn khi phát âm thanh, ưu tiên động tác lâu chưa dùng trong phiên.

| Bình luận | Dấu hiệu cần quan sát |
| --- | --- |
| Tư vấn cho mình | Hai tay giữ bìa trước bụng và thay đổi nhẹ góc cầm. Đầu nghiêng lắng nghe. |
| Xin chào shop | Avatar chào lại, hạ bìa, vẫy một tay hai nhịp rồi cầm bìa lại. Gửi lần nữa để xem tay kia. |
| ok rồi shop | Cảm ơn khách và mời nhắn thêm khi cần. Không hỏi mã sản phẩm hay xác nhận đơn. |
| Mình mua rồi | Cúi đầu hoặc gật nhẹ, có thể đặt tay lên ngực. Không chắp tay trước cổ. |
| Bên bạn có các sản phẩm nào? | Đưa tay về phía trước, xoay hoặc nghiêng đầu khi giới thiệu. |
| So sánh M220 và M618 | Có thể giơ hai ngón khi so sánh hai lựa chọn. |
| M220 giá bao nhiêu? | Có thể giơ ngón trỏ hoặc đưa tay về eo. Quan sát cằm và khẩu hình. |
| M220 còn hàng không? | Chỉ giơ ngón cái nếu câu trả lời xác nhận còn hàng. |
| M618 Mini còn hàng không? | Khi hết hàng hoặc chưa rõ, không giơ ngón cái xác nhận. |
| mini hoặc Dùng ổn không bác | Vẫn giữ bìa trong khi hỏi rõ. Kiểm tra độ nét của váy ở hai bên eo. |

Mỗi lượt có tối đa một cử chỉ tay. Câu dưới 1,68 giây giữ tư thế cầm bìa. Riêng lời chào từ 1,28 giây đã có động tác vẫy. Với câu dài hơn 9 giây, chuyển động đầu có thể đổi theo chỗ ngắt mà không lặp lại động tác tay. Khi kiểm tra ngón tay, xem cả lúc bắt đầu, giữ tư thế và hạ xuống. Một số ngón có thể bị che do góc nhìn hoặc do hai bàn tay chồng lên nhau. Ghi mốc thời gian nếu có hiện tượng nhòe, dính ngón hoặc nhảy hình.

## Dữ liệu và kiểm thử

V11 bổ sung `v11/folder.mp4`, `v11/thumb.mp4` và `v11/body.npz`. Chạy `python -m scripts.pack_studio_detail` từ gốc dự án để đóng gói lại khi đã có các video cận cảnh LTX trong `.week9-build/v11/`. Gói phát chỉ cần các tệp trong `data/gestures` và avatar gốc. Nếu tệp V11 bị thiếu hoặc sai mã kiểm tra, Studio giữ lại các video V10.

Studio dùng tệp `data/gestures/wav2lip256_avatar1/v6/head.json` cho đầu và bộ video đã phục hồi trong `v7/` cho tay. Bộ V10 trong `v10/` bổ sung video thân người cầm bìa và hai đoạn vẫy cổ tay. Mỗi đoạn chỉ lưu vùng dùng để ghép. Khi thiếu tệp V10 hoặc sai mã kiểm tra, Studio dùng lại bộ V7. Để xem đủ người, mở video có nhãn ở trên. Tệp thiếu hoặc sai mã SHA-256 sẽ được bỏ qua khi nạp. Nếu mất cả bộ tay, đầu và khẩu hình vẫn hoạt động. Các gói cũ vẫn còn trên máy.

Từ gốc dự án, chạy các kiểm tra cục bộ sau.

```bash
PY=/home/thaitoan/miniconda3/envs/livetalking/bin/python
"$PY" -m unittest discover -s tests -p 'test_studio_*.py'
"$PY" -m scripts.audit_studio_motion
"$PY" -m scripts.audit_studio_hands
```

Kiểm tra đầu dùng cả 550 khung nguồn. Kiểm tra tay đối chiếu từng khung với đầu V6, vùng cổ, điểm trở về tư thế nghỉ và vùng chuyển động không pha khung. Những phép đo này không xác minh được hình dạng từng ngón. Cần xem lại bản có nhãn và hình thực tế sau nén.

## Dựng lại ngoài giờ live

Máy này đã có các đoạn LTX được chọn trong `.week9-build/v3` đến `v7`. Dùng Restormer với tệp `.week9-build/v7/motion_deblurring.pth` và các gói trong `.week9-build/v7/deps` để phục hồi từng khung trên GPU. Studio không nạp mô hình này khi phát. Hai lệnh sau xuất sang thư mục riêng để rà soát.

```bash
PYTHONPATH=.week9-build/v7/deps PYTORCH_ALLOC_CONF=expandable_segments:True \
  "$PY" -m scripts.restore_ltx_hands --output .week9-build/v7/check-restored
"$PY" -m scripts.pack_studio_hands --input .week9-build/v7/check-restored --output .week9-build/v7/check-pack
```

Riêng phần chuyển động đầu V6, dùng môi trường ngoại tuyến đã có mô hình ở `.week9-build/ltx` và các gói MediaPipe, Matplotlib trong thư mục build. Hai lệnh đầu có thể bỏ qua nếu đã có đủ 12 video tham chiếu. Lệnh cuối xuất ra thư mục riêng để duyệt trước khi thay dữ liệu đang dùng.

```bash
export PYTORCH_ALLOC_CONF=expandable_segments:True
export PYTHONPATH=.week9-build/ltx/local-packages
"$PY" -m scripts.generate_ltx_studio --encode
"$PY" -m scripts.generate_ltx_studio
PYTHONPATH=.week9-build/v3/packages:.week9-build/v6/build_deps \
  "$PY" -m scripts.pack_ltx_studio --output .week9-build/v6/review
```

Xem [phiếu kiểm tra Studio](week9_studio_test_vi.html) và [hướng dẫn vận hành](week9_operator_guide.md).

## Dựng lại bộ cầm bìa và vẫy tay

Trong bản V10, cảnh nhấc bìa dùng các khung gốc của đoạn LTX `fetch.mp4`. Từ khung 16, khi hai tay đã giữ bìa, chương trình ước lượng chuyển động hai chiều giữa các khung liền nhau và bổ sung ba khung trung gian. Trước khi nội suy, chương trình căn riêng hai vai theo khung gốc và giảm dần độ dịch chuyển đến hàng 499. Từ hàng 500 trở xuống, vị trí tay và bìa giữ nguyên. Khẩu hình vẫn lấy từ Wav2Lip. Hai động tác chào dùng mốc khớp ở khung 26 của mỗi lần giơ tay trong V7.

Bản phát có sẵn trong `data/gestures/wav2lip256_avatar1/v10/`. Chỉ dùng lệnh sau khi cần dựng lại để so sánh. Lệnh đọc video LTX đã chọn cùng mốc khớp bàn tay trong `.week9-build/v8/` và dùng Restormer từ V7. Video mới nằm trong thư mục kiểm tra riêng.

```bash
PYTHONPATH=.week9-build/v7/deps PYTORCH_ALLOC_CONF=expandable_segments:True \
  "$PY" -m scripts.pack_studio_folio --output .week9-build/v10/check-pack
```
