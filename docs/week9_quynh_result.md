# Tổng kết công việc Tuần 9 — Quỳnh

- **Nhánh bàn giao:** `feature/quynh-week9-validation` (cập nhật từ `origin/feature/week9-live-graph` commit `115c04eb268a9bc75b4dab25feb0627b626e7b4b`)
- **Ngày cập nhật:** `2026-12-11`
- **Mức kết luận tách bạch (Mục 12.1):**
  - **Phần độc lập của Quỳnh (dữ liệu tri thức, từ điển, đối chiếu nợ tuần 7–8, khóa bộ ca K9/L9, kiểm định retrieval/chuẩn hóa offline, biểu mẫu nghiệm thu & bàn giao tuần 10):** **HOÀN THÀNH**.
  - **Đầu ra tích hợp toàn hệ thống (TikTok LIVE thật `G1/G4` → `KG/RAG` → `Gemini` → `Viettel Lê Yến` → avatar nói trên máy Toản, 2 phiên 25 phút, quay lui có tiếng, 2 lượt diễn tập có video):** **CHƯA ĐẠT / BLOCKED** (phụ thuộc phiên TikTok LIVE phối hợp, server GPU/WebRTC đang mở từ Toản và một số điểm tích hợp kỹ thuật ở mục 3).

---

## 1. Danh mục tệp Quỳnh đã hoàn thành và kiểm chứng

| Hạng mục | Đường dẫn | Trạng thái & kết quả kiểm chứng |
|---|---|---|
| Kiểm tra cục bộ 5.2 | `tests/week7/check_data.py`, `scripts/replay_comments.py` | Đạt: `15` sản phẩm (`SP003/SP012` hết hàng), `10/10` dry-run |
| Đối chiếu nợ tuần 7–8 (5.3) | [week78_reconciliation.md](../reports/week9/week78_reconciliation.md) | Đối chiếu đủ `6` ca đầu vào, `10` ca nghe tuần 7, `30` ca tuần 8; giữ nguyên hồ sơ lịch sử |
| Gói dữ liệu KG/RAG (6.2) | `data/week9/` (`pack.json`, `products.json`, `policies.json`, `knowledge_sources.csv`, `entities.csv`, `facts.csv`, `aliases.csv`) | Build & load đạt `strict` trên `scripts/build_week9_graph.py`: `graph_version = 4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`, `131` nút tải (`129` khai báo + `2` `SourceDocument`), `200` facts, `51` aliases |
| Từ điển dữ liệu | [week9_data_dictionary.md](week9_data_dictionary.md) | Định nghĩa đầy đủ schema, kiểu, đơn vị, 5 chính sách và `ALIAS_AMBIGUOUS` |
| Báo cáo kiểm định dữ liệu | [data_validation.md](../reports/week9/data_validation.md) | Kèm hash raw/LF SHA256 và kiểm định âm tính `K9-12` (từ chối sai ánh xạ) |
| Bộ ca K9 & L9 đã khóa | [knowledge_cases.csv](../tests/week9/knowledge_cases.csv), [live_cases.csv](../tests/week9/live_cases.csv) | Đủ `K9-01`..`K9-12` (gắn `fact_id` thực) và `L9-01`..`L9-08` |
| Kiểm định retrieval & nguồn | [knowledge_validation.md](../reports/week9/knowledge_validation.md), [live_source_validation.md](../reports/week9/live_source_validation.md) | Đối chiếu offline `json_baseline` vs `graph` cho `21` ca W8 + `12` ca K9; kiểm tra `L9-02/04/05/08` qua `collectors/normalize.py` |
| Biểu mẫu chạy thật & soak | [quynh-prep-20261211/results.csv](../reports/week9/runs/quynh-prep-20261211/results.csv), `latency.csv`, `soak-01.md`, `soak-02.md` | Khung `50` ca + `12` mẫu độ trễ + `2` phiên `25` phút ở trạng thái `not_run` |
| Nhật ký lỗi, khả năng chạy lại & chỉ mục | [issues.md](../reports/week9/issues.md), [reproducibility.md](../reports/week9/reproducibility.md), [evidence_index.csv](../reports/week9/evidence_index.csv), [freeze_manifest.md](../reports/week9/freeze_manifest.md) | Ghi nhận đầy đủ các giới hạn thực tế, không giấu lỗi |
| Bàn giao tuần 10 | [week10_handoff.md](week10_handoff.md) | Cập nhật kiến trúc thực, số liệu gói dữ liệu và các cổng nghiệm thu còn chờ |

---

## 2. Tổng hợp số liệu trung thực (tính đến `2026-12-11`)

- **Dữ liệu đồ thị (`data/week9/`):** `15` sản phẩm (`SP003`, `SP012` hết hàng), `5` chính sách v1, `129` thực thể khai báo (`131` nút khi nạp), `200` facts, `51` aliases (`2` nhóm alias nhập nhằng: `Logitech`, `Baseus`).
- **Tầng truy xuất offline (`agent/retrieval.py` + `data/week9/`):** `31/31` lượt truy vấn nội dung (`21` tuần 8 + `10` K9-01..K9-10) và `2/2` kiểm định kỹ thuật (`K9-11`, `K9-12`) chạy thành công và đối chiếu được `evidence_id`; cho thấy graph tách được 2 ngưỡng `<` vs `<=` (`K9-04`), phân tách `missing_facts` (`K9-07`, `M02`) và lọc đúng `PolicyClause` (`K9-06`, `I02–I04`).
- **Nghiệm thu dịch vụ thật (`Gemini` + `Viettel Lê Yến` + `Avatar` + `TikTok LIVE`):**
  - `n_planned = 50` (`30` W8 + `12` K9 + `8` L9), `n_attempted = 0`, `n_not_run = 50`, `n_audio_full = 0`, `n_audio_not_observed = 50`, mẫu độ trễ `n = 0`.
  - Hai phiên chạy dài 25 phút: `0/2` (`not_run`).
  - Quay lui có tiếng & 2 lượt diễn tập demo: `0/2` (`not_run`).

---

## 3. Phần cần Toản xử lý / phối hợp tiếp

1. **Tích hợp schema `tests/week9/knowledge_cases.csv` và `tests/week9/live_cases.csv` vào `scripts/evaluate_week9.py`** (`W9-BUG-003`) và cập nhật `tests/test_week9_evaluation.py` (hiện `evaluate_week9.py` chặn mặc định khi phát hiện 2 tệp CSV mới này).
2. **Kiểm tra khả năng chạy `agent/trace.py` trên Windows** (`W9-BUG-002`): nếu cần chạy trace JSONL trên máy Windows, cần thay thế `fcntl`/`os.O_NOFOLLOW`/`os.getuid()`; nếu chạy toàn bộ server trên Linux/WSL của Toản thì ghi rõ điều kiện môi trường.
3. **Cấu hình `AGENT_GRAPH_*` trỏ về `data/week9/` (`graph_version = 4fd24de8...`)** trên máy GPU/server của Toản và xác nhận nhận đủ gói dữ liệu.
4. **Mở phiên TikTok LIVE phối hợp + server LiveTalking (`wav2lip256_avatar1`, `hn-leyen`)** để Quỳnh và Toản cùng chạy và ghi nhận:
   - `G1-HUMAN` (đối chiếu >= 5 bình luận TikTok thật),
   - `G4` xuyên suốt tới nghe tiếng avatar,
   - `50` ca nghiệm thu trong `quynh-prep-20261211`, `12` mẫu độ trễ, `2` phiên 25 phút, lỗi/phục hồi `E01–E04`, quay lui có tiếng và `2` video diễn tập 5–7 phút.
