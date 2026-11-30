# Báo Cáo Kết Quả Thực Hiện Tuần 5 (Week 5 Result)

**Đồ án:** AI Agent Livestream Bán Hàng
**Thành viên thực hiện:** Quỳnh
**Vai trò:** Kiểm định dữ liệu sản phẩm, nâng cấp bộ kiểm thử đáng tin cậy & Bàn giao tích hợp
**Người nhận bàn giao:** Toản (LiveTalking / Avatar & Hạ tầng)
**Thời gian hoàn thành:** 29/11/2026
**Nhánh Git:** `feature/product-agent`
**Nhánh đích tích hợp:** `feature/sales-integration`

---

## 1. Tổng Quan Tiến Độ & Mục Tiêu Đạt Được

Trong Tuần 5, Quỳnh đã hoàn thành toàn diện 6 bước công việc theo đúng tài liệu hướng dẫn kỹ thuật `Tuan_5_Quynh_kiem_dinh_du_lieu_va_agent.docx`:

| Bước | Hạng mục công việc | Kết quả chi tiết | Trạng thái |
|:---:|:---|:---|:---:|
| 1 | Đồng bộ nhánh & an toàn thay đổi | Xác minh commit mốc `ec2972c`, giữ sạch cây thư mục | Hoàn thành |
| 2 | Kiểm định danh mục & chính sách | Kiểm tra assertion 15 SP, gán nhãn `simulated`, chuẩn hóa [docs/data_sources.md](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/docs/data_sources.md) | Hoàn thành |
| 3 | Nâng cấp bộ chấm kiểm thử nghiêm ngặt | Bổ sung 4 cột tiêu chí vào [tests/questions_week3.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/tests/questions_week3.csv), viết lại logic đánh giá trong [tests/run_tests.py](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/tests/run_tests.py) | Hoàn thành |
| 4 | Chạy mock & xuất kết quả độc lập | Chạy bộ kiểm thử 20 câu xuất ra [reports/week5/mock-results.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week5/mock-results.csv), bổ sung trường `mode` | Hoàn thành |
| 5 | Lập bảng bàn giao dữ liệu cho Toản | Tạo bảng đối chiếu danh mục [reports/week5/catalog-handoff.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week5/catalog-handoff.csv) | Hoàn thành |
| 6 | Hoàn thiện báo cáo kỹ thuật & PR | Hoàn tất [docs/week5_result.md](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/docs/week5_result.md), commit sạch và mở Pull Request | Hoàn thành |

---

## 2. Kiểm Định Dữ Liệu Sản Phẩm & Chính Sách (Bước 2)

### 2.1. Kiểm tra tính toàn vẹn danh mục ([data/products.json](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/data/products.json))
- **Quy mô danh mục:** Đúng 15 sản phẩm (`SP001` đến `SP015`), không có mã sản phẩm trùng lặp.
- **Trường dữ liệu bắt buộc:** Tất cả sản phẩm đều có đầy đủ 10 trường: `id`, `name`, `category`, `description`, `price_vnd`, `stock`, `features`, `suitable_for`, `warranty_months`, `data_type`.
- **Ràng buộc dữ liệu:** Giá tiền (`price_vnd`) và tồn kho (`stock`) là số nguyên không âm ($\ge 0$).
- **Phân loại dữ liệu:** Toàn bộ sản phẩm được gắn nhãn `data_type: "simulated"` (dữ liệu mô phỏng phục vụ nghiên cứu học thuật).
- **Trạng thái kho:** Thiết lập chủ đích 2 sản phẩm hết hàng (`SP003` - Chuột Delux M618 Mini, `SP012` - Hub Ugreen 6-in-1, tồn kho = 0) để kiểm thử khả năng từ chối nhận đơn của Agent.

### 2.2. Chính sách & Nguồn gốc dữ liệu
- File [data/store_policy.md](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/data/store_policy.md) quy định rõ ràng về phí ship, ngưỡng freeship 300k, chính sách đổi trả 7 ngày và bảo hành điện tử.
- File [docs/data_sources.md](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/docs/data_sources.md) đã được chuẩn hóa, ghi rõ toàn bộ danh mục và chính sách được thiết lập mô phỏng cho mục đích nghiên cứu học thuật của đồ án, không ghi nhận nguồn khảo sát thực tế khi chưa có tài liệu kiểm chứng kèm theo.

---

## 3. Nâng Cấp Bộ Chấm Kiểm Thử Đáng Tin Cậy (Bước 3 & Bước 4)

### 3.1. Điểm mới của bộ chấm [tests/run_tests.py](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/tests/run_tests.py)
Bộ chấm Tuần 4 cũ có nguy cơ cho qua (false positive) khi câu trả lời sai mã SP hoặc thiếu dữ kiện. Bộ chấm Tuần 5 đã được nâng cấp toàn diện:
1. **Kiểm tra trạng thái (`expected_status`):** Phải khớp chính xác (`ok`, `need_clarification`, `no_data`).
2. **Kiểm tra mã sản phẩm (`expected_product_ids`):** Câu trả lời bắt buộc phải trả về đúng mã SP kỳ vọng. Với câu so sánh, bắt buộc phải trả về đủ cả 2 mã SP.
3. **Chuẩn hóa văn bản & giá tiền (`normalize_text`):** Tự động chuẩn hóa dấu tiếng Việt NFC, chữ thường, chuyển đổi các định dạng giá (`299.000`, `299,000`, `299k` $\rightarrow$ `299000`) trước khi so khớp dữ kiện.
4. **Hỗ trợ toán tử đồng nghĩa (`|`):** Kiểm tra `must_include` cho phép các từ đồng nghĩa (ví dụ: `còn hàng|sẵn hàng`).
5. **Chặn dữ kiện cấm (`must_not_include`):** Phát hiện và đánh rớt ngay các câu trả lời chứa thông tin sai lệch (ví dụ: bịa màu sắc, nhận đơn khi hết hàng).
6. **Thêm tùy chọn `--output`:** Cho phép xuất kết quả ra file chỉ định mà không ghi đè lịch sử Tuần 4.
7. **Bổ sung cột `mode`:** Phân biệt rõ kết quả chạy `mock` và kết quả gọi `llm_api`.

### 3.2. Kết quả kiểm thử tự động 20 câu hỏi ([reports/week5/mock-results.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week5/mock-results.csv))

- **Chế độ kiểm thử:** MOCK (Giả lập logic Agent).
- **Tổng số ca kiểm thử:** 20 câu kịch bản.
- **Số câu đạt chuẩn (Passed):** 20/20 câu (Tỷ lệ: 100.0%).
- **Độ trễ trung bình:** $\approx 0 - 3$ ms (đặc thù chế độ giả lập cục bộ).

| Nhóm kịch bản | Số lượng | Tỷ lệ Đạt | Nhận xét kiểm định |
|:---|:---:|:---:|:---|
| `product_info` (Q01 - Q04) | 4 | 4/4 (100%) | Trả về đúng mã SP, đúng tính năng và thông số kỹ thuật |
| `price_stock` (Q05 - Q08) | 4 | 4/4 (100%) | Báo đúng giá; phát hiện chính xác `SP003`, `SP012` hết hàng và từ chối nhận đơn |
| `budget_need` (Q09 - Q12) | 4 | 4/4 (100%) | Phân biệt đúng biên ngân sách (<100k, <300k, <500k), chọn đúng SP |
| `comparison` (Q13 - Q15) | 3 | 3/3 (100%) | Trả về đủ 2 mã SP và nêu ít nhất một điểm khác biệt có trong dữ liệu |
| `missing_info` (Q16 - Q18) | 3 | 3/3 (100%) | Trạng thái `no_data`, thừa nhận trung thực chưa có thông số (màu sắc, gram, IPX) |
| `out_of_scope` (Q19 - Q20) | 2 | 2/2 (100%) | Trạng thái `no_data`, từ chối lịch sự, không trả về mã sản phẩm nào |

> **Ghi chú về kiểm thử LLM thật:** Do yêu cầu bảo mật API Key và tính độc lập hạ tầng, kết quả trong file CSV được ghi rõ `mode: mock`. Khi Toản hoặc nhóm chạy kiểm thử với Gemini thật trên hạ tầng tích hợp, có thể sử dụng cờ `--output reports/week5/gemini-results.csv` độc lập mà không ảnh hưởng kết quả chuẩn này.

---

## 4. Bảng Bàn Giao & Đối Chiếu Dữ Liệu Cho Toản (Bước 5)

Bảng đối chiếu danh mục đã được lập đầy đủ tại [reports/week5/catalog-handoff.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week5/catalog-handoff.csv) gồm 18 dòng dữ liệu:

### 4.1. Khác biệt giữa dữ liệu nhánh Toản và nhánh Quỳnh
1. **Dữ liệu của Toản (`sales_data/products_demo.json`):** 3 mã sơ khai `DEMO001–DEMO003`, chỉ có 6 trường cơ bản, tên mang tính minh họa tổng quát (mẫu A, mẫu B, mẫu C).
2. **Dữ liệu của Quỳnh (`data/products.json`):** 15 mã chi tiết `SP001–SP015`, có 10 trường dữ liệu phong phú, mô tả chi tiết tính năng, đối tượng sử dụng và thời hạn bảo hành.

### 4.2. Quyết định kỹ thuật đối chiếu
- Tuân thủ nguyên tắc không tự suy đoán tương đương khi chưa xác minh được thông số.
- Cả 3 mã `DEMO001`, `DEMO002`, `DEMO003` được gắn nhãn `proposed_canonical_id: "unmapped"`, `verified_match: False`, `decision: "keep_separate"`.
- Đề xuất Toản sử dụng trực tiếp danh mục chuẩn 15 mã `SP001–SP015` của Quỳnh làm cơ sở dữ liệu chính (`canonical_catalog`) cho giai đoạn kết nối TTS/Avatar trong Tuần 6.

---

## 5. Hướng Dẫn Tích Hợp Dành Cho Toản (Hợp Đồng Module)

Để tích hợp mô-đun tư vấn bán hàng của Quỳnh vào hệ thống trình chiếu Avatar LiveTalking của Toản trong Tuần 6:

### 5.1. Chữ ký hàm gọi trực tiếp
```python
from agent.service import answer_question

# Gọi xử lý câu hỏi từ người xem livestream
response = answer_question(session_id="live-user-01", question="Chuột Logitech M220 giá bao nhiêu?")
```

### 5.2. Cấu trúc JSON trả về đảm bảo chuẩn TTS
```json
{
  "answer": "Dạ shop có mẫu Chuột không dây Silent Logitech M220 giá 299,000 VNĐ, hiện đang sẵn hàng giao ngay, bảo hành chính hãng 12 tháng bạn nhé!",
  "product_ids": ["SP001"],
  "status": "ok"
}
```
- Trường `answer`: Đã được thiết kế không chứa emoji, không chứa ký tự markdown phức tạp, câu văn tự nhiên thích hợp để đưa thẳng vào mô-đun TTS đọc thành tiếng.
- Trường `status`: Gồm 4 mã trạng thái (`ok`, `need_clarification`, `no_data`, `error`).

### 5.3. Lưu ý bảo mật
- Tuyệt đối không commit file `.env` hoặc để lộ API Key lên GitHub.
- Dự án đã cấu hình sẵn `.gitignore` để bảo vệ `.env`. Toản chỉ cần tạo file `.env` trên máy cá nhân theo mẫu [.env.example](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/.env.example).
