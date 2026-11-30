# Hợp Đồng Tích Hợp Mô-đun AI Agent (Integration Contract)

**Đồ án:** AI Agent Livestream Bán Hàng
**Thành viên thực hiện:** Quỳnh (AI Sales Agent) & Toản (LiveTalking / Avatar & Hạ tầng)
**Cập nhật:** Tuần 6
**Trạng thái:** Đã khóa giao diện agent; schema bình luận là bàn giao chuẩn bị tuần 7

---

## 1. Mục Đích & Nguyên Tắc Tích Hợp
- **Mục đích:** Xác lập giao diện lập trình (API/Chữ ký hàm) và định dạng dữ liệu chuẩn giữa mô-đun tư vấn sản phẩm (`agent/`) của Quỳnh và hệ thống trình chiếu Avatar LiveTalking của Toản.
- **Tính độc lập:** Mô-đun `agent/` hoạt động hoàn toàn độc lập, **tuyệt đối không import các thư viện nặng** của LiveTalking (như `torch`, `torchvision`, `cuda`, `cv2`, `webrtc`). Toản có thể gọi trực tiếp qua hàm Python nội bộ hoặc bọc thành REST API / WebSocket service.
- **Tính tương thích âm thanh (TTS-friendly):** Trường dữ liệu văn bản trả về (`answer`) được định dạng để bộ chuyển đổi giọng nói (Text-To-Speech) đọc tự nhiên, tránh ký tự lạ, bảng biểu phức tạp hoặc markdown khó đọc.

---

## 2. Giao Diện Lập Trình (Function Signature)

```python
def answer_question(session_id: str, question: str) -> dict:
    """
    Tiếp nhận câu hỏi từ khán giả livestream và trả về phản hồi tư vấn chuẩn hóa.
    
    Tham số:
        session_id (str): Mã định danh phiên livestream hoặc người dùng (VD: "live-session-01", "user-102").
        question (str): Chuỗi nội dung câu hỏi hoặc bình luận của khách xem livestream.
        
    Trả về:
        dict: Cấu trúc từ điển JSON chuẩn hóa chứa nội dung câu trả lời, danh sách mã sản phẩm và mã trạng thái.
    """
```

---

## 3. Quy Chuẩn Dữ Liệu (Data Schema)

### 3.1. Dữ liệu đầu vào (Input)
| Trường | Kiểu dữ liệu | Bắt buộc | Mô tả | Ví dụ |
|:---|:---|:---:|:---|:---|
| `session_id` | `str` | Có | Định danh phiên/người xem để phân biệt ngữ cảnh | `"demo-01"` |
| `question` | `str` | Có | Nội dung bình luận tiếng Việt của khách | `"Tôi cần chuột không dây dưới 300 nghìn"` |

```json
{
  "session_id": "demo-01",
  "question": "Tôi cần chuột không dây dưới 300 nghìn"
}
```

### 3.2. Dữ liệu đầu ra (Output)
| Trường | Kiểu dữ liệu | Bắt buộc | Mô tả |
|:---|:---|:---:|:---|
| `answer` | `str` | Có | Câu trả lời tiếng Việt tự nhiên, ngắn gọn, dùng để truyền trực tiếp vào TTS đọc thành tiếng. |
| `product_ids` | `list[str]` | Có | Danh sách các mã sản phẩm được đề cập (trích xuất từ `products.json`). Nếu không có sản phẩm cụ thể, trả về mảng rỗng `[]`. |
| `status` | `str` | Có | Trạng thái xử lý của Agent, gồm 4 giá trị quy ước: `"ok"`, `"need_clarification"`, `"no_data"`, `"error"`. |

```json
{
  "answer": "Dạ bên em có chuột không dây Silent Logitech M220 giá chỉ 299 nghìn, bấm êm không gây tiếng ồn, rất hợp với ngân sách của bạn ạ!",
  "product_ids": ["SP001"],
  "status": "ok"
}
```

---

## 4. Bảng Quy Ước Giá Trị `status`

| Giá trị `status` | Ý nghĩa | Tình huống kích hoạt | Hành động của Avatar / Hệ thống Toản |
|:---|:---|:---|:---|
| `"ok"` | Xử lý thành công | Tìm thấy sản phẩm, giải đáp đầy đủ thông số, giá bán, tồn kho hoặc chính sách. | TTS đọc câu thoại `answer`, có thể hiển thị popup card sản phẩm lên livestream dựa vào `product_ids`. |
| `"need_clarification"` | Cần làm rõ nhu cầu | Nhu cầu của khách mơ hồ (chưa rõ ngân sách, thiết bị sử dụng, làm việc hay chơi game). | TTS đọc câu hỏi gợi ý thêm, chờ khán giả bình luận tiếp. |
| `"no_data"` | Không có thông tin | Thông số bị thiếu trong DB, sản phẩm shop không bán, hoặc câu hỏi ngoài phạm vi cửa hàng. | TTS đọc lời giải thích / từ chối lịch sự theo quy tắc trung thực của shop. |
| `"error"` | Lỗi hệ thống | Mất mạng, timeout API LLM, hết quota hoặc phản hồi bị lỗi định dạng. | TTS đọc câu thông báo dự phòng lịch sự (không để lộ lỗi stack trace hay code). |

---

## 5. Ví Dụ Các Kịch Bản Phản Hồi

### Kịch bản 1: Tư vấn thành công theo ngân sách (`status: ok`)
* **Input:** `{"session_id": "s1", "question": "Có tai nghe gaming nào dưới 500k mic đàm thoại rõ không?"}`
* **Output:**
```json
{
  "answer": "Dạ shop có mẫu tai nghe chụp tai gaming Havit H2002D giá 490 nghìn, micro đàm thoại khử ồn cực tốt và màng loa 53mm âm bass chắc khỏe bạn nhé!",
  "product_ids": ["SP007"],
  "status": "ok"
}
```

### Kịch bản 2: Sản phẩm hết hàng (`status: ok`)
* **Input:** `{"session_id": "s1", "question": "Chuột Delux M618 Mini bên mình còn hàng không shop?"}`
* **Output:**
```json
{
  "answer": "Dạ chuột công thái học Delux M618 Mini giá 550 nghìn hiện bên em đang tạm hết hàng, shop chưa nhận đơn mẫu này ạ.",
  "product_ids": ["SP003"],
  "status": "ok"
}
```

### Kịch bản 3: Thiếu dữ liệu thông số trong hệ thống (`status: no_data`)
* **Input:** `{"session_id": "s1", "question": "Chuột Logitech M220 bên bạn có màu hồng không?"}`
* **Output:**
```json
{
  "answer": "Dạ hiện tại hệ thống của em chưa cập nhật thông tin về màu sắc này, em xin phép ghi nhận để nhân viên kiểm tra kho và phản hồi lại bạn sau nha!",
  "product_ids": ["SP001"],
  "status": "no_data"
}
```

### Kịch bản 4: Câu hỏi ngoài phạm vi cửa hàng (`status: no_data`)
* **Input:** `{"session_id": "s1", "question": "Shop có bán điện thoại iPhone 15 Pro Max không?"}`
* **Output:**
```json
{
  "answer": "Dạ shop em chuyên về phụ kiện máy tính và thiết bị công nghệ bàn làm việc nên hiện chưa kinh doanh điện thoại bạn nhé!",
  "product_ids": [],
  "status": "no_data"
}
```

### Kịch bản 5: Lỗi kỹ thuật / API Timeout (`status: error`)
* **Input:** `{"session_id": "s1", "question": "Tư vấn cho mình chuột máy tính"}`
* **Output:**
```json
{
  "answer": "Dạ đường truyền kết nối của em vừa bị gián đoạn đôi chút, bạn chờ em một giây hoặc để lại bình luận để em tư vấn ngay nhé!",
  "product_ids": [],
  "status": "error"
}
```

---

## 6. Phương Án Tích Hợp Vào LiveTalking (Phía Toản)

Toản tích hợp mô-đun tư vấn của Quỳnh vào pipeline Avatar LiveTalking theo các phương thức chuẩn sau:

1. **Gọi trực tiếp trong mã nguồn Python (Luồng chính thức trong `llm.py`):**
   ```python
   from agent.service import answer_question
   
   # Khi nhận được comment từ livestream:
   result = answer_question(session_id=session_id, question=user_comment)
   
   # Trích xuất trường answer và gửi trực tiếp vào luồng Avatar LiveTalking:
   tts_text = result.get("answer", "")
   if tts_text:
       avatar_session.put_msg_txt(tts_text, datainfo)

   # Trường hợp status == 'error': dùng câu dự phòng và không văng stack trace:
   # if result.get("status") == "error": ...
   ```

2. **Chế độ chạy thử không tốn API (Mock mode):**
   Toản có thể chạy lệnh CLI với cờ `--mock` để nhận dữ liệu giả lập ngay lập tức mà không cần cấu hình API key:
   ```powershell
   python -m agent.cli --mock "Tôi cần chuột dưới 300 nghìn"
   ```

---

## 7. Định Dạng Sự Kiện Bình Luận Livestream (Comment Event Schema)

Giữ schema do Quỳnh bàn giao để chuẩn bị nguồn bình luận tuần 7. `source: mock` xác định dữ liệu giả lập; `platform: facebook` trong fixture chỉ là nhãn kịch bản, không chứng minh đã lấy bình luận Facebook thật. Tuần 6 chưa có collector hoặc hàng đợi đang chạy trên nhánh tích hợp.

### 7.1. Cấu trúc JSON sự kiện bình luận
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

### 7.2. Đặc tả các trường dữ liệu
| Trường | Kiểu dữ liệu | Bắt buộc | Mô tả | Ví dụ |
|:---|:---|:---:|:---|:---|
| `source` | `str` | Có | Nguồn phát sinh sự kiện (`"mock"` hoặc `"facebook"`) | `"mock"`, `"facebook"` |
| `platform` | `str` | Có | Nền tảng livestream (`"facebook"`, `"tiktok"`, `"youtube"`) | `"facebook"` |
| `live_video_id` | `str` | Có | ID của phiên/video livestream đang phát | `"mock-live-01"` |
| `comment_id` | `str` | Có | Định danh duy nhất của bình luận (dùng để chống xử lý lặp) | `"mock-comment-001"`, `"fb_cmt_10203040"` |
| `message` | `str` | Có | Nội dung văn bản bình luận của khán giả | `"Chuột Delux M618 Mini còn hàng không?"` |
| `created_at` | `str` | Có | Dấu thời gian theo chuẩn ISO-8601 UTC | `"2026-11-27T10:00:00Z"` |

---

## 8. Cơ Chế Chống Xử Lý Trùng Lặp (Deduplication)

- **Yêu cầu tuần 7:** Chống trùng theo bộ `(source, platform, live_video_id, comment_id)` trong một phiên hoạt động. Không chống trùng theo nội dung; hai bình luận khác ID vẫn có thể có cùng câu hỏi.
- **Trạng thái tuần 6:** Chưa triển khai cơ chế này trên nhánh tích hợp. Fixture có 7 sự kiện, 6 khóa duy nhất. Chưa có bằng chứng bảo đảm mỗi khóa chỉ phát tiếng một lần; cần kiểm thử hàng đợi ở tuần 7 và ghi rõ phạm vi lưu lịch sử chống trùng.
- **Bảo mật thông tin:** Tuyệt đối không lưu trữ Access Token, App Secret, tên thật hay thông tin định danh cá nhân nhạy cảm của người xem vào fixture hay repository.

---

## 9. Khảo sát nguồn bình luận và tình trạng nền tảng

Theo các lượt kiểm tra tài khoản của Toản: Facebook đang chặn điều kiện phát live và đăng ký Meta Developer. Chưa có quyền API, collector hoặc lượt đọc bình luận thật được xác nhận. Phần dưới là bản phác thảo Quỳnh bàn giao, cần xác minh lại endpoint/quyền trên tài khoản hợp lệ trước khi triển khai. Không coi danh sách quyền là đã được cấp hoặc API đã thử thành công.

Luồng ưu tiên trong kế hoạch 3 tuần cuối là nguồn bình luận giả lập từ máy khác → collector/điểm nhận → hàng đợi → agent → TTS/avatar. Thử nguồn thật khi có điều kiện; không ghi kết quả giả lập thành kết nối social thật.

Nhằm chuẩn bị cho giai đoạn kết nối livestream Facebook thật vào Tuần 8, Quỳnh và Toản phân định ranh giới trách nhiệm và đặc tả luồng dữ liệu như sau:

### 9.1. Phân định trách nhiệm thành viên
- **Toản (Hạ tầng, Quyền & Tài khoản Meta):**
  - Quản trị Fanpage Facebook thử nghiệm của nhóm.
  - Tạo Meta Developer App và xin các quyền cần thiết: `pages_read_engagement`, `pages_manage_posts`, `pages_read_user_content`.
  - Cấu hình phát luồng livestream (RTMP/Stream Key) và cấp quyền truy cập Page Access Token (lưu trữ trong `.env` của Toản, không commit lên Git).
- **Quỳnh (Mô-đun Phân tích, Hợp đồng & Chuẩn hóa dữ liệu):**
  - Xây dựng schema chuyển đổi dữ liệu từ Facebook Graph API sang cấu trúc sự kiện nội bộ.
  - Chuẩn bị fixture mock ([data/mock_comments.json](../data/mock_comments.json)) để Toản kiểm thử hàng đợi trước khi có luồng phát thật.
  - Xử lý làm sạch văn bản bình luận tiếng Việt trước khi gửi vào LLM Agent.

### 9.2. Đặc tả kỹ thuật Facebook Graph API
- **Endpoint đọc bình luận thời gian thực:**
  ```http
  GET /{live-video-id}/comments?order=reverse_chronological&fields=id,message,created_time,from&access_token={PAGE_ACCESS_TOKEN}
  ```
- **Bảng ánh xạ (Field Mapping) từ Facebook sang Schema nội bộ:**
  | Trường Facebook Graph API | Trường Schema Nội Bộ | Quy tắc chuyển đổi |
  |:---|:---|:---|
  | `id` | `comment_id` | Sử dụng ID duy nhất từ Meta để chống trùng lặp |
  | `message` | `message` | Trích xuất chuỗi bình luận của khách, làm sạch khoảng trắng |
  | `created_time` | `created_at` | Giữ nguyên định dạng ISO-8601 UTC từ Facebook |
  | `{live-video-id}` | `live_video_id` | Định danh phiên phát trực tiếp hiện hành |
  | *(Cố định)* | `platform` | Gán giá trị `"facebook"` |
  | *(Cố định)* | `source` | Gán giá trị `"facebook"` (đối với API thật) hoặc `"mock"` |

### 9.3. Tài liệu tham chiếu chính thức từ Meta:
- Facebook Live Video Comments API: [https://developers.facebook.com/docs/graph-api/reference/live-video/comments/](https://developers.facebook.com/docs/graph-api/reference/live-video/comments/)
- Page Live Videos API: [https://developers.facebook.com/docs/graph-api/reference/page/live_videos/](https://developers.facebook.com/docs/graph-api/reference/page/live_videos/)

## 10. Quy tắc sau khi tích hợp tuần 5–6 (30/11/2026)

- `agent.service` nhận `GEMINI_API_KEY` hoặc `LLM_API_KEY` khi chọn Gemini; các provider OpenAI/Groq/DashScope chỉ lấy khóa tương ứng hoặc `LLM_API_KEY` được cấu hình tường minh. Không mượn khóa provider khác. Provider ngoài OpenAI/Gemini cần cấu hình `LLM_BASE_URL` để tránh gửi khóa sang endpoint OpenAI mặc định. Giữ cấu hình model đang dùng trên máy, kiểm tra bằng lượt API thật khi nghiệm thu.
- Phản hồi sai kiểu, thiếu/rỗng `answer`, `product_ids` sai kiểu hoặc chứa mã không tồn tại, `status` ngoài bốn giá trị đều trả câu dự phòng với `status: error`. Không tự chuyển lỗi schema thành `ok`.
- Mã trả về phải nằm trong kết quả tra cứu của câu hỏi. Để bảo đảm đồng nhất, không nhắc mẫu thay thế ngoài tập tra cứu; nếu nhắc thêm mẫu thì cần có dữ liệu và mã tương ứng.
- Agent hiện tra cứu JSON và chính sách có cấu trúc, chưa triển khai Knowledge Graph/GraphRAG.
- Phần tuần 7 làm dở được lưu riêng ở nhánh `wip/week7-before-week56-20261130`. Schema HTTP của bản nháp đó dùng `sessionid/source/live_id/comment_id/text/created_at`; khi tiếp tục phải viết và kiểm thử adapter từ fixture ở mục 7, gắn phiên avatar bằng `sessionid` và giữ nền tảng trong khóa phiên. Chưa gửi trực tiếp fixture Quỳnh vào API của bản nháp.
- Mốc `server_audio_start` chỉ là frame tại server, không phải lúc người dùng nghe tiếng. Kết quả mock và kiểm tra callback không xác nhận âm thanh trên trình duyệt.
