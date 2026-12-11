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

> **Lưu ý về `data/store_policy.md`:** Bộ dựng `agent/knowledge_graph.py` v1 chỉ đọc nguồn JSON có cấu trúc; do đó `policies.json` ánh xạ nguyên trạng điều kiện tại mục 2 (phí giao hàng) và mục 3 (đổi trả) của `data/store_policy.md` (`LF SHA256: 1c86bc23bf91b1474379b835225b0154dd5b5661c0c9b858eba042df0c6a4656`) thành 5 `PolicyClause` có thể kiểm chứng bằng máy.

---

## 2. Định nghĩa loại thực thể (`entity_type`)

| `entity_type` | Quy tắc `entity_id` | Số lượng | Nguồn đối chiếu (`source_selector`) |
|---|---|---|---|
| `Product` | Giữ nguyên `SP001`–`SP015` | 15 | `{"field":"name","kind":"product_field","product_id":"SPxxx"}` |
| `Category` | `category:<16 hex sha256(label)>` | 5 | `{"field":"category","kind":"product_field","product_id":"SPxxx"}` |
| `Feature` | `feature:<16 hex sha256(label)>` | 60 | `{"field":"features","index":i,"kind":"product_field","product_id":"SPxxx"}` |
| `UseCase` | `usecase:<16 hex sha256(label)>` | 44 | `{"field":"suitable_for","index":i,"kind":"product_field","product_id":"SPxxx"}` |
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
| `policy_rule` | `PolicyClause` → JSON rule | `json` | *(trống)* | 5 | Ràng buộc đầy đủ điều kiện & loại trừ |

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
  - `raw_sha256` (LF) & `lf_sha256`: ghi chính xác trong `data/week9/knowledge_sources.csv` và `reports/week9/data_validation.md`.
- `graph_version` (khi build bằng `scripts/build_week9_graph.py --pack data/week9 --profile current_catalog`):
  - `4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`
