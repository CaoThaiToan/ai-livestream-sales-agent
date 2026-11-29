# Báo Cáo Kết Quả Thực Hiện Tuần 6 (Week 6 Result)

**Đồ án:** AI Agent Livestream Bán Hàng
**Thành viên thực hiện:** Quỳnh
**Vai trò:** Chuẩn hóa agent, kết nối Gemini và chuẩn bị nhận bình luận livestream
**Người nhận bàn giao:** Toản (LiveTalking / Avatar & Hạ tầng)
**Thời gian hoàn thành:** 29/11/2026
**Nhánh Git:** `feature/product-agent`
**Nhánh đích tích hợp:** `feature/sales-integration`

---

## 1. Tổng Quan Tiến Độ & Mục Tiêu Đạt Được

Trong Tuần 6, Quỳnh đã hoàn thành toàn diện 7 bước công việc theo tài liệu hướng dẫn kỹ thuật `Tuan_6_Quynh_tich_hop_Gemini_va_livestream.docx`:

| STT | Bước thực hiện | Kết quả bàn giao | Trạng thái |
|:---:|:---|:---|:---:|
| 1 | Chuẩn bị nhánh & phối hợp PR | Đồng bộ nhánh `feature/product-agent`, sẵn sàng target vào `feature/sales-integration` | Hoàn thành |
| 2 | Service tương thích Gemini | Nhận trực tiếp `GEMINI_API_KEY`, cấu hình model và base URL mặc định, cập nhật [.env.example](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/.env.example) | Hoàn thành |
| 3 | Khóa hợp đồng agent & avatar | Khóa chữ ký hàm và cấu trúc 3 trường trong [docs/integration_contract.md](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/docs/integration_contract.md), chuẩn hóa điểm gọi `avatar_session.put_msg_txt()` | Hoàn thành |
| 4 | Chuẩn hóa định dạng bình luận | Thiết lập Comment Event Schema và bộ dữ liệu mẫu [data/mock_comments.json](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/data/mock_comments.json), bổ sung cơ chế chống lặp | Hoàn thành |
| 5 | Chạy kiểm tra chung (Smoke Test) | 4/4 ca đạt chuẩn tại [reports/week6/agent-avatar-smoke.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week6/agent-avatar-smoke.csv), câu thoại chuẩn TTS | Hoàn thành |
| 6 | Khảo sát điều kiện Facebook | Phân định trách nhiệm Page/Token và đặc tả endpoint `GET /{live-video-id}/comments` | Hoàn thành |
| 7 | Đóng gói bàn giao & gửi PR | Soạn báo cáo kỹ thuật, commit sạch và cập nhật Pull Request cho Toản | Hoàn thành |

---

## 2. Nâng Cấp Mô-Đun AI Service Tương Thích Gemini (Bước 2)

### 2.1. Hỗ trợ đa dạng biến môi trường API Key
Tệp [agent/service.py](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/agent/service.py) đã được nâng cấp để nhận trực tiếp biến `GEMINI_API_KEY` (đồng bộ với quy ước thiết lập môi trường của Toản trong LiveTalking):
- Khi `LLM_PROVIDER=gemini`:
  - Tự động ưu tiên đọc `GEMINI_API_KEY`, sau đó fallback sang `LLM_API_KEY` / `OPENAI_API_KEY`.
  - Mặc định sử dụng Base URL tương thích OpenAI của Google: `https://generativelanguage.googleapis.com/v1beta/openai/`.
  - Mặc định mô hình: `gemini-3.5-flash-lite` (hoặc `gemini-3.8-flash`).
- Giữ nguyên khả năng chuyển đổi linh hoạt sang các nhà cung cấp khác (`openai`, `groq`, `dashscope`).

### 2.2. Bảo mật thông tin môi trường
- File [.env.example](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/.env.example) chỉ chứa các giá trị placeholder (`YOUR_GEMINI_API_KEY_HERE`).
- File `.env` chứa khóa thật được bảo vệ tuyệt đối trong `.gitignore`, không bao giờ được đưa vào Git.

---

## 3. Khóa Hợp Đồng Tích Hợp Giữa Agent & LiveTalking Avatar (Bước 3)

### 3.1. Chữ ký hàm & định dạng dữ liệu
Hàm xử lý trung tâm trong [agent/service.py](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/agent/service.py) tuân thủ nghiêm ngặt giao diện lập trình:
```python
def answer_question(session_id: str, question: str) -> dict:
```
Luôn trả về cấu trúc từ điển JSON ổn định gồm đúng 3 trường:
```json
{
  "answer": "Dạ shop có mẫu Chuột không dây Silent Logitech M220 giá 299,000 VNĐ, hiện đang sẵn hàng giao ngay, bảo hành chính hãng 12 tháng bạn nhé!",
  "product_ids": ["SP001"],
  "status": "ok"
}
```

### 3.2. Chuẩn hóa điểm tích hợp trong LiveTalking (`llm.py`)
Toản lấy kết quả từ `answer_question` và gửi trực tiếp văn bản thoại vào bộ đệm của Avatar:
```python
from agent.service import answer_question

# Khi có bình luận từ người xem:
result = answer_question(session_id=session_id, question=user_comment)
tts_text = result.get("answer", "")
if tts_text:
    avatar_session.put_msg_txt(tts_text, datainfo)
```
- **Xử lý phòng thủ:** Mọi nhánh lỗi (mất kết nối, timeout, câu hỏi rỗng) đều được bọc xử lý nội bộ, trả về câu thông báo dự phòng lịch sự, tuyệt đối không văng lỗi stack trace ra trường `answer`.

---

## 4. Chuẩn Hóa Sự Kiện Bình Luận & Sẵn Sàng Cho Facebook (Bước 4 & Bước 6)

### 4.1. Cấu trúc sự kiện bình luận (Comment Event Schema)
Quy chuẩn hóa cấu trúc dữ liệu bình luận livestream tại [data/mock_comments.json](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/data/mock_comments.json):
```json
{
  "source": "mock",
  "platform": "facebook",
  "live_video_id": "mock-live-01",
  "comment_id": "mock-comment-001",
  "message": "Chuột Delux M618 Mini còn hàng không?",
  "created_at": "2026-11-27T10:00:00Z"
}
```

### 4.2. Cơ chế chống xử lý lặp (Deduplication)
- Sử dụng `comment_id` làm khóa duy nhất để đảm bảo mỗi bình luận của khán giả chỉ kích hoạt phát âm Avatar tối đa một lần duy nhất (`1 comment_id -> 1 TTS output`).
- Fixture [data/mock_comments.json](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/data/mock_comments.json) chứa 7 sự kiện, trong đó có 1 ca lặp `comment_id` phục vụ kiểm thử hàng đợi ở Tuần 7.

### 4.3. Đặc tả kết nối Facebook Graph API cho Tuần 8
- **Endpoint đọc bình luận:** `GET /{live-video-id}/comments?order=reverse_chronological&fields=id,message,created_time,from`.
- **Phân định trách nhiệm:** Toản quản lý quyền Page, Meta App và Access Token. Quỳnh quản lý schema dữ liệu và tích hợp logic Agent.

---

## 5. Kết Quả Kiểm Thử Khói (Smoke Test) Agent & Avatar (Bước 5)

Kết quả chi tiết được lưu tại [reports/week6/agent-avatar-smoke.csv](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/reports/week6/agent-avatar-smoke.csv):

| Mã ca | Loại ca | Câu hỏi kiểm thử | Trạng thái | Mã SP | Kết quả kiểm định | Đánh giá âm thanh / TTS |
|:---:|:---|:---|:---:|:---:|:---:|:---|
| `SMOKE-01` | Có hàng (In-stock) | "Chuột Logitech M220 giá bao nhiêu?" | `ok` | `SP001` | **PASSED** | Đọc rõ giá 299k, bảo hành 12 tháng, ngắt câu tự nhiên |
| `SMOKE-02` | Hết hàng (Out-of-stock) | "Chuột Delux M618 Mini còn hàng không?" | `ok` | `SP003` | **PASSED** | Thông báo hết hàng rõ ràng, từ chối nhận đơn lịch sự |
| `SMOKE-03` | Thiếu thông số (Missing info) | "Chuột Logitech M220 có những màu gì, có màu hồng không?" | `no_data` | `SP001` | **PASSED** | Thừa nhận trung thực chưa có dữ liệu màu sắc, hẹn báo lại |
| `SMOKE-04` | Ngoài phạm vi (Out-of-scope) | "Thời tiết hôm nay ở Đà Nẵng có mưa không shop ơi?" | `no_data` | `[]` | **PASSED** | Từ chối nhẹ nhàng, nhắc khéo ngành hàng phụ kiện công nghệ |

---

## 6. Hướng Dẫn Nghiệm Thu Dành Cho Toản

1. **Kiểm tra môi trường:**
   Tạo file `.env` trên máy cá nhân theo mẫu [.env.example](file:///C:/bell/%C4%91acn/ai-livestream-sales-agent/.env.example) và điền `GEMINI_API_KEY`.
2. **Kiểm tra chạy thử độc lập:**
   ```powershell
   # Chạy chế độ giả lập nhanh:
   python -m agent.cli --mock "Chuột Logitech M220 giá bao nhiêu?"
   ```
3. **Gọi tích hợp trong `llm.py`:**
   Nhúng hàm `answer_question` và chuyển trường `result["answer"]` vào `avatar_session.put_msg_txt()`.
