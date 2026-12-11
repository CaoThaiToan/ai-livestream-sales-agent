# Từ điển dữ liệu Knowledge Graph / RAG Tuần 9 (`data/week9/`)

- **Phiên bản gói dữ liệu:** `quynh-week9-catalog-policy-v1` (`schema_version: week9-kg-v1`)
- **Phân loại nguồn:** `data_type = simulated` (dữ liệu mô phỏng 15 sản phẩm và chính sách bán hàng; bình luận LIVE thật không biến catalog mô phỏng thành cửa hàng thật)
- **Trạng thái rà soát nguồn:** `review_status = reviewed`, `reviewed_by = Quynh`, `reviewed_at = 2026-12-11T19:30:00+07:00`
- **Tương thích trình dựng đồ thị:** Tuân thủ đầy đủ `docs/week9_graph_contract.md` (`agent/knowledge_graph.py`, `scripts/build_week9_graph.py`, `profile=current_catalog`)

---

## 1. Danh mục tệp trong gói `data/week9/`

| Tệp | Vai trò | Cột / Cấu trúc bắt buộc |
|---|---|---|
| `data/week9/pack.json` | Khai báo siêu dữ liệu gói | `schema_version`, `pack_kind` (`reviewed_handoff`), `pack_id` |
| `data/week9/products.json` | Bản sao chuẩn hóa LF của `data/products.json` (15 sản phẩm `SP001`–`SP015`) | 10 trường bắt buộc mỗi sản phẩm; giữ nguyên `SP003`, `SP012` có `stock = 0` |
| `data/week9/policies.json` | Chuẩn hóa có cấu trúc 5 điều khoản vận chuyển & đổi trả từ `data/store_policy.md` mục 2–3 | Mỗi bản ghi gồm `id`, `label`, `rule` (`kind`, `scope`, `when.all`, `then`) |
| `data/week9/knowledge_sources.csv` | Hồ sơ nguồn và hash raw/LF SHA256 | `source_id,path,snapshot,raw_sha256,lf_sha256,data_type,review_status,reviewed_by,reviewed_at` |
| `data/week9/entities.csv` | Danh sách 129 thực thể chuẩn hóa (cùng 2 nút `SourceDocument` dẫn xuất khi nạp) | `entity_id,entity_type,label,source_id,source_selector` |
| `data/week9/facts.csv` | Danh sách 200 sự kiện (thuộc tính định kiểu + quan hệ + luật chính sách) | `fact_id,subject_id,predicate,object_id,literal_value,value_type,unit,source_id,source_selector` |
| `data/week9/aliases.csv` | Danh sách 51 ánh xạ tên gọi/viết tắt (kèm đánh dấu `ALIAS_AMBIGUOUS`) | `alias,entity_id,source_id,source_selector,notes` |

> **Lưu ý về `data/store_policy.md`:** Bộ dựng `agent/knowledge_graph.py` v1 chỉ đọc nguồn JSON có cấu trúc; do đó `policies.json` biểu diễn phạm vi 5 luật v1 hỗ trợ tại mục 2 (phí giao hàng) và một phần mục 3 (đổi trả) của `data/store_policy.md` (`LF SHA256: 1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`) thành 5 `PolicyClause` có thể kiểm chứng bằng máy.

---

## 2. Định nghĩa loại thực thể (`entity_type`)

| `entity_type` | Quy tắc `entity_id` | Số lượng | Nguồn đối chiếu (`source_selector`) |
|---|---|---|---|
| `Product` | Giữ nguyên `SP001`–`SP015` | 15 | `{"field":"name","kind":"product_field","product_id":"SPxxx"}` |
| `Category` | `category:<16 hex sha256(label)>` | 6 | `{"field":"category","kind":"product_field","product_id":"SPxxx"}` |
| `Feature` | `feature:<16 hex sha256(label)>` | 60 | `{"field":"features","index":i,"kind":"product_field","product_id":"SPxxx"}` |
| `UseCase` | `usecase:<16 hex sha256(label)>` | 43 | `{"field":"suitable_for","index":i,"kind":"product_field","product_id":"SPxxx"}` |
| `PolicyClause` | `POLICY-FREE-SHIPPING`, `POLICY-STANDARD-INNER`, `POLICY-STANDARD-OTHER`, `POLICY-EXPRESS-INNER`, `POLICY-MANUFACTURER-RETURN` | 5 | `{"field":"label","kind":"policy_record","policy_id":"POLICY-..."}` |
| `SourceDocument` *(dẫn xuất khi nạp)* | `source:catalog`, `source:policy` | 2 | Tự động suy ra từ `knowledge_sources.csv` |

---

## 3. Định nghĩa thuộc tính và quan hệ (`predicate`)

| `predicate` | Chủ thể → Đích | Kiểu (`value_type`) | Đơn vị (`unit`) | Số fact | Ghi chú |
|---|---|---|---|---|---|
| `name` | `Product` → literal | `string` | *(trống)* | 15 | Tên gốc chuẩn NFC |
| `description` | `Product` → literal | `string` | *(trống)* | 15 | Mô tả gốc |
| `price_vnd` | `Product` → literal | `integer` | `VND` | 15 | Số nguyên không âm |
| `stock` | `Product` → literal | `integer` | `piece` | 15 | Số nguyên không âm (`SP003=0`, `SP012=0`) |
| `warranty_months` | `Product` → literal | `integer` | `month` | 15 | Số nguyên không âm |
| `IN_CATEGORY` | `Product` → `Category` | `entity` | *(trống)* | 15 | Phân tách rõ `Chuột máy tính` và `Lót chuột` (`Giá đỡ & Phụ kiện bàn làm việc`) |
| `HAS_FEATURE` | `Product` → `Feature` | `entity` | *(trống)* | 60 | Giữ nguyên chỉ số mảng nguồn `features[index]` |
| `SUITABLE_FOR` | `Product` → `UseCase` | `entity` | *(trống)* | 45 | Giữ nguyên chỉ số mảng nguồn `suitable_for[index]` |
| `policy_rule` | `PolicyClause` → JSON rule | `json` | *(trống)* | 5 | Đủ điều kiện định kiểu của 5 luật v1; không bao phủ toàn bộ Markdown |

---

## 4. Quy tắc điều kiện chính sách, alias và dữ liệu thiếu

1. **Điều kiện so sánh ngân sách:**
   - “dưới X” dùng toán tử `<` (`lt`). Ví dụ: chuột `< 299.000` không có mẫu nào (`SP001 = 299.000`).
   - “tối đa X” dùng toán tử `<=` (`lte`). Ví dụ: chuột `<= 299.000` còn hàng trả về `SP001`.
   - Gợi ý mua hàng luôn kèm điều kiện `stock > 0` (`gt 0`), loại `SP003` và `SP012`; truy vấn trực tiếp theo tên/mã `SP003`/`SP012` vẫn trả về được để báo hết hàng.
2. **Điều kiện vận chuyển (`policies.json`):**
   - `POLICY-FREE-SHIPPING`: chỉ áp dụng khi `delivery_type == "standard"` **và** `order_total_vnd >= 300000` → phí `0`. Không gộp với giao hỏa tốc.
   - `POLICY-STANDARD-INNER`: `delivery_type == "standard"`, `order_total_vnd < 300000`, `destination_zone == "inner_hn_hcm"` → phí `20000`.
   - `POLICY-STANDARD-OTHER`: `delivery_type == "standard"`, `order_total_vnd < 300000`, `destination_zone == "outer_or_other"` → phí `30000`.
   - `POLICY-EXPRESS-INNER`: `delivery_type == "express"`, `destination_zone == "inner_hn_hcm"` → phí `40000` (áp dụng cả khi đơn `>= 300.000`).
3. **Điều kiện đổi trả (`POLICY-MANUFACTURER-RETURN`):**
   - Bắt buộc đồng thời: `0 <= days_since_receipt <= 7`, `manufacturer_fault == true`, `box_present == true`, `accessories_complete == true`, `manual_present == true`, `gift_state in ["not_supplied", "all_supplied_present"]`, `has_excluded_damage == false` → `1_to_1`. Không rút gọn thành “đổi trong 7 ngày”.
4. **Quy tắc dữ liệu thiếu & alias nhập nhằng:**
   - Các thuộc tính chưa có trong `products.json` (như màu sắc, trọng lượng ngoài các mẫu có ghi, hoặc thuộc tính phủ định chưa định nghĩa) **không** được sinh cạnh `false` hoặc thuộc tính suy đoán; hệ thống phải trả thiếu dữ liệu (`missing_facts` / `no_data`).
   - Toàn bộ alias phải là chuỗi con theo ranh giới từ của trường `name` chuẩn NFC (theo ràng buộc của `agent/knowledge_graph.py`).
   - Các alias nhập nhằng (`Logitech` → `SP001, SP005`; `Baseus` → `SP008, SP013, SP015`) được đánh dấu `ALIAS_AMBIGUOUS` trong cột `notes` của `aliases.csv`; bộ truy xuất giữ tập ứng viên để hỏi làm rõ (`need_clarification`), không tự chọn một sản phẩm.

---

## 5. Phiên bản và kiểm chứng Hash

- `products.json` (`data/week9/products.json` khớp byte LF với `data/products.json`):
  - `raw_sha256` (LF): `2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f`
  - `lf_sha256`: `2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f`
  - Lưu ý Windows CRLF: bản `data/products.json` trên checkout Windows có CRLF raw SHA256 `e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6` (LF SHA256 không đổi).
- `policies.json` (`data/week9/policies.json`, trích có cấu trúc từ `data/store_policy.md` mục 2–3):
  - `raw_sha256` (LF) & `lf_sha256`: ghi chính xác trong `data/week9/knowledge_sources.csv` và [kiểm chứng tích hợp 12/12](../reports/week9/integration-20261212/README.md); báo cáo `data_validation.md` được tác giả dẫn nhưng không có trong handoff.
- `graph_version` (khi build bằng `scripts/build_week9_graph.py --pack data/week9 --profile current_catalog`):
  - `4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`


## 6. Giới hạn coverage và ánh xạ loại trừ — bổ sung tích hợp 12/12/2026

Khai báo `reviewed_by=Quynh` là metadata do gói nguồn cung cấp, không phải xác nhận
độc lập về danh tính/nghiệm thu. Strict build/load kiểm provenance; kết quả vẫn là
`provenance_validated_human_review_unverified`. Không suy toàn bộ ngữ nghĩa Markdown
được giữ chỉ từ hash JSON hợp lệ.

Ánh xạ sau là **diễn giải của đợt tích hợp, đang chờ Quỳnh xác nhận**, không phải
mapping mới đã được Quỳnh rà. Nguồn gốc: `data/store_policy.md` mục 3, dòng 34 tại
commit `8f019d54ef2811e7de356df9cea493480cdce910` (cũng không đổi từ `115c04e`),
raw/LF SHA256 `1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`.
`has_excluded_damage=true` nếu có bất kỳ dấu hiệu **va đập, móp méo, rơi vỡ,
biến dạng cơ học, vào nước**. `false` đòi hỏi xác nhận rõ tất cả nhóm đó đều vắng;
chưa biết giữ thiếu/`None`, không mặc định `false`. Retriever không suy boolean này
hay các điều kiện đổi trả khác từ prose. Fixture typed context chỉ kiểm bộ đánh
giá luật; không đóng POLICY-MAPPING hoặc K9-09 ngôn ngữ tự nhiên.

| Nội dung Markdown gốc | Coverage graph v1 |
|---|---|
| Mục 1: địa bàn, hỏa tốc 2–4 giờ, tiêu chuẩn nội thành 24 giờ, vùng khác 2–4 ngày làm việc trừ CN/lễ | Không có facts tương ứng |
| Mục 2: tiêu chuẩn >=300000 miễn phí; dưới ngưỡng nội thành 20000/ngoại thành 30000; hỏa tốc nội thành 40000 | Có 4 luật; cần đủ typed context; không có luật hỏa tốc ngoại thành |
| Mục 3: đổi 1–1, 0–7 ngày, lỗi NSX, hộp/phụ kiện/hướng dẫn/quà, không có hư hỏng loại trừ | Có luật điều kiện; các dấu hiệu loại trừ chỉ là flag, không có prose evidence tương ứng |
| Mục 3: bên chịu phí hai chiều cho lỗi NSX hoặc đổi do sở thích | Không biểu diễn |
| Mục 4: số tháng bảo hành từng sản phẩm | Có literal catalog; phương thức, thời gian xử lý và điều kiện loại trừ bảo hành không có facts |
| Mục 5: không bịa, làm rõ, chuyển người phụ trách | Không biểu diễn toàn bộ quy trình vận hành trong graph |

Câu hỏi ngoài coverage cần làm rõ/chuyển người phụ trách theo nguồn gốc, không
sáng tác đáp án. Thêm coverage cần thay đổi nguồn/schema có phiên bản và review
riêng. [Kết quả kiểm và rubric còn mở](../reports/week9/integration-20261212/handoff_review.md).
