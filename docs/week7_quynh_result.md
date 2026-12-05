# Báo Cáo Kết Quả Tuần 7 — Quỳnh (Dữ liệu, Bình luận mẫu & Kiểm thử luồng nói)

> Cập nhật 06/12: phần dưới là hồ sơ lịch sử. Công việc đã gộp và chốt nền
> theo test mã + xác nhận Toản; [kết luận cuối](../reports/week8/final-review-20261206/user-confirmation.md).
> Không tự bổ sung chữ ký riêng Quỳnh hoặc số đo chưa có vào hồ sơ cũ.

> Cập nhật tích hợp 04/12/2026: hồ sơ này đã gộp cùng backend và trang vận hành
> vào nhánh `feature/week8-operator`. Các kết quả dưới đây giữ nguyên thời điểm
> Quỳnh bàn giao; phiếu chưa chạy vẫn chưa đạt. Theo [trạng thái chung](week78_integration_status.md)
> và [hướng dẫn bản tích hợp](week8_operator_guide.md) để nghiệm thu tiếp.

- **Trạng thái bàn giao:** `partial` (đã hoàn thành toàn bộ phần chuẩn bị dữ liệu, đáp án chuẩn, fixtures và bộ khung kiểm thử phía Quỳnh; phần gửi HTTP thực tế, nghe âm thanh avatar và thử hàng đợi 10 phút đang chờ Toản ghép backend `/api/comments` và mở phiên LiveTalking).
- **Nhánh làm việc:** `feature/quynh-week7-tests` (tách từ `origin/feature/week6-integration`)
- **Commit nền kiểm chứng:** `8815e61912a018555335af98f4fe9b334ada2fc9`
- **Ngày lập báo cáo:** `2026-12-02`

---

## 1. Mục tiêu Tuần 7
- Rà soát và khóa phiên bản dữ liệu sản phẩm/chính sách (`data/products.json`, `data/store_policy.md`) kèm SHA256.
- Lập bộ 10 câu hỏi và đáp án chuẩn (`Q7-01`–`Q7-10`) có bằng chứng dữ liệu cụ thể.
- Xác nhận nguồn bình luận đầu vào ở mốc N2 và lập biên bản quyết định nguồn.
- Tạo bộ bình luận mẫu đúng schema chung (`simulated`) và bộ ca kiểm tra đầu vào (`V7-01`–`V7-06`).
- Sẵn sàng bảng ghi nhận kiểm thử 3 trục (nội dung – âm thanh – luồng), kiểm thử hàng đợi ~10 phút và nhật ký lỗi.

---

## 2. Công việc đã hoàn thành (phía Quỳnh)

1. **Chuẩn bị môi trường & nhánh (Mục 1)**:
   - Fetch `origin`, xác nhận nhánh nền mới nhất `origin/feature/week6-integration` (`8815e61`), tạo nhánh `feature/quynh-week7-tests`.
   - Kiểm tra `.venv` Python `3.12.0`, kiểm tra cú pháp `data/products.json` bằng `json.tool` và chạy thử `python -m agent.cli --mock "Logitech M220 giá bao nhiêu?"` (trả JSON hợp lệ `SP001`, `status: "ok"`).
2. **Rà dữ liệu & khóa mã băm N1 (Mục 2)**:
   - Tạo script `tests/week7/check_data.py` và chạy xuất `reports/week7/data_check.txt`:
     - Số sản phẩm: **15** (đủ trường bắt buộc, không trùng ID, `data_type: simulated`).
     - Sản phẩm hết hàng (`stock = 0`): **`SP003`**, **`SP012`**.
     - `data/products.json` SHA256: `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6`
     - `data/store_policy.md` SHA256: `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`
3. **Chốt nguồn bình luận N2 (Mục 3)**:
   - Đối chiếu `server/routes.py` và `docs/week7_readiness_review.md`: chưa có collector TikTok thật và endpoint `/api/comments` chưa được ghép lên nhánh tích hợp.
   - Đã lập `reports/week7/source_decision.md` chốt nguồn chính là **MÔ PHỎNG (`simulated`)** (giữ nguyên nhãn mô phỏng; nếu đề cương bắt buộc social thật cần hỏi giảng viên để xác nhận).
4. **Bộ 10 đáp án chuẩn & fixtures bình luận (Mục 4–5)**:
   - Tạo `tests/week7/expected_answers.csv` cho `Q7-01`–`Q7-10`.
   - Tạo `tests/week7/comments_week7.json` gồm 10 bình luận mẫu (`source: "simulated"`, `live_id: "quynh-week7-01"`, `comment_id: "Q7-01".."Q7-10"`), đã kiểm tra hợp lệ bằng `python -m json.tool`.
5. **Chuẩn bị khung kiểm thử đầu vào, âm thanh & nhật ký lỗi (Mục 6–8)**:
   - Tạo `reports/week7/input_results.csv` (6 ca `V7-01`–`V7-06`, chưa chạy HTTP nên để trống cột kết quả).
   - Tạo `reports/week7/voice_results.csv` (10 ca `Q7-01`–`Q7-10`, giữ `not_run` / `not_observed`, không điền giả số liệu).
   - Tạo `reports/week7/issues.md` ghi nhận blocker `W7-BUG-001`.

---

## 3. Số liệu kiểm thử hiện tại
- **Nguồn đã chọn:** `simulated` (MÔ PHỎNG)
- **Kiểm tra dữ liệu (`check_data.py`):** Đạt (`15/15` sản phẩm hợp lệ, `SOLD OUT: ['SP003', 'SP012']`).
- **Kiểm tra đầu vào HTTP (`V7-01`–`V7-06`):** `0 / 6` ca đã chạy (`not_run` — chờ endpoint `/api/comments` từ Toản).
- **Kiểm tra 3 trục Nội dung – Âm thanh – Luồng (`Q7-01`–`Q7-10`):** `0 / 10` ca đã chạy (`not_run` / `not_observed` — chờ phiên LiveTalking & endpoint từ Toản).
- **Phiên thử hàng đợi ~10 phút:** Chưa chạy (`not_run` — chờ backend tuần 7).

### Bảng tổng hợp 10 ca tư vấn & âm thanh (trạng thái hiện tại)

| Mã ca | Câu hỏi | Nguồn | Nội dung | Âm thanh | Luồng | Ghi chú |
|---|---|---|---|---|---|---|
| Q7-01 | Chuột dưới 299 nghìn còn hàng không? | simulated | not_run | not_observed | not_run | Ưu tiên N5 (#2); chờ backend Toản |
| Q7-02 | Chuột tối đa 299 nghìn còn hàng không? | simulated | not_run | not_observed | not_run | Ưu tiên N5 (#1); chờ backend Toản |
| Q7-03 | Logitech M220 có dưới 200 nghìn không? | simulated | not_run | not_observed | not_run | Ưu tiên N5 (#3); chờ backend Toản |
| Q7-04 | Chuột Delux M618 Mini còn hàng không? | simulated | not_run | not_observed | not_run | Ưu tiên N5 (#4); chờ backend Toản |
| Q7-05 | Hub Ugreen 70411 còn hàng không? | simulated | not_run | not_observed | not_run | Chờ backend Toản |
| Q7-06 | Chuột Logitech M220 có độ phân giải bao nhiêu DPI? | simulated | not_run | not_observed | not_run | Chờ backend Toản |
| Q7-07 | Chuột Logitech M220 bảo hành bao lâu? | simulated | not_run | not_observed | not_run | Chờ backend Toản |
| Q7-08 | SP999 còn hàng không? | simulated | not_run | not_observed | not_run | Ưu tiên N5 (#5); chờ backend Toản |
| Q7-09 | Mẫu này còn không? | simulated | not_run | not_observed | not_run | Chờ backend Toản |
| Q7-10 | Đơn đúng 300 nghìn có miễn phí giao tiêu chuẩn không? | simulated | not_run | not_observed | not_run | Chờ backend Toản |

---

## 4. Lỗi / vướng mắc còn lại
- **`W7-BUG-001` (Chặn demo):** Nhánh tích hợp `origin/feature/week6-integration` (`8815e61`) chưa có route `/api/comments` và hàng đợi tuần 7 (mã nháp đang ở nhánh `wip/week7-before-week56-20261130` phía Toản và cần hoàn thiện adapter schema, timeout hủy audio cũ, callback `audio-end` theo `docs/week7_readiness_review.md`).

---

## 5. Đường dẫn minh chứng & bàn giao
- `tests/week7/check_data.py` — Script rà dữ liệu catalog & chính sách
- `tests/week7/expected_answers.csv` — Bộ 10 câu hỏi và đáp án chuẩn có bằng chứng
- `tests/week7/comments_week7.json` — Bộ 10 bình luận mẫu chuẩn schema `simulated`
- `reports/week7/data_check.txt` — Kết quả rà dữ liệu, SHA256 và commit `8815e61912a018555335af98f4fe9b334ada2fc9`
- `reports/week7/source_decision.md` — Biên bản chốt nguồn bình luận cuối N2
- `reports/week7/input_results.csv` — Bảng kết quả 6 ca kiểm tra đầu vào `V7-01`–`V7-06` (đang để trống phần chưa chạy)
- `reports/week7/voice_results.csv` — Bảng chấm 3 trục 10 ca `Q7-01`–`Q7-10` (trạng thái `not_run` / `not_observed`)
- `reports/week7/issues.md` — Nhật ký lỗi (`W7-BUG-001`)
- Video/ảnh phiên thử 10 phút: *Chưa có (sẽ bổ sung đường dẫn sau khi chạy tích hợp với máy LiveTalking của Toản).*

---

## 6. Việc cần làm tiếp (bổ sung N3–N7 & Tuần 8)
1. Nhận từ Toản nhánh tích hợp tuần 7 đã ghép xong, URL endpoint `/api/comments`, ánh xạ `live_id` ↔ `sessionid`, tên trạng thái và giới hạn ký tự/hàng đợi.
2. Chạy gửi thực tế 6 ca `V7-01`–`V7-06` và cập nhật `reports/week7/input_results.csv`.
3. Mở phiên LiveTalking cùng Toản, nghe tiếng trực tiếp cho 10 ca `Q7-01`–`Q7-10` (ưu tiên `Q7-02, Q7-01, Q7-03, Q7-04, Q7-08`), bấm giờ `heard_first_audio_s`, ghi `reports/week7/voice_results.csv`.
4. Chạy phiên thử hàng đợi liên tục ~10 phút (5 bình luận liên tiếp + ca trùng mã + ca cùng text khác mã), quay video minh chứng và cập nhật `reports/week7/issues.md` + báo cáo này từ `partial` sang hoàn tất trước khi sang việc Tuần 8.
