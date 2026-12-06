# Tuần 9 của Toản — bắt đầu từ đâu

> Cập nhật kỹ thuật 06/12/2026: nhánh hiện tại `feature/week9-live-graph`,
> mã đã kiểm `20093d3`. Collector/normalizer, graph/retriever, trace/receipt,
> dispatcher và evaluator đã triển khai. Đọc [bàn giao hiện tại](week10_handoff.md),
> [graph contract thực tế](week9_graph_contract.md) và [runbook](week9_operator_guide.md).
> Đây là checkpoint kỹ thuật; Task8/whole-branch review còn PENDING, không phải
> nghiệm thu LIVE/audio. G1/G4, dữ liệu đã rà/K9/L9/chấm và xác nhận Quỳnh vẫn chờ.
> Nội dung kế hoạch/baseline bên dưới được giữ như lịch sử, không thay trạng thái hiện tại.

Ngày06/12/2026. Đây là kế hoạch trước triển khai; chưa chạy collector hoặc
xây KG/RAG trong lần soạn. Nền tuần7–8 đã push `f0bcc8e` trên
`feature/week8-operator`; mã validation cuối `edb7807`.

1. Đọc [thiết kế đề xuất](superpowers/specs/2026-12-06-week9-real-live-graph-rag.md).
2. Thực hiện theo [kế hoạch chi tiết](superpowers/plans/2026-12-06-week9-toan-completion.md)
   sau bước xem kế hoạch, không nhảy sang sửa app/GPU trước khi thử nguồn.
3. Đối chiếu [phần Quỳnh](week9_quynh_guide.md) ở từng ngày/bàn giao dữ liệu.

Bản Word để đọc/gửi:
[kế hoạch Toản](handouts/Ke_hoach_chi_tiet_tuan_9_Toan_hoan_thien_KOL_AI_2026-12-06.docx)
và [hướng dẫn Quỳnh cập nhật](handouts/Tuan_9_Quynh_Huong_dan_cap_nhat_2026-12-06.docx).

| Ngày | Đích của Toản |
|---|---|
| D1 | Giữ baseline, probe TikTok chỉ nhận; xác nhận ID/text thật hoặc ghi blocker |
| D2 | Chốt event/schema, native IDs; build graph dữ liệu Quỳnh có nguồn |
| D3 | Retriever graph thật, context/evidence, trace đúng request; TikTok→queue |
| D4 | Cùng một bình luận LIVE đi qua graph/Gemini/Lê Yến tới avatar nghe đủ |
| D5 | Hồi quy30ca + K9/L9, sửa lỗi/so baseline và candidate |
| D6 | Hai phiên20–30phút trên bản sau sửa cuối; đo/ghi tiếng thật |
| D7 | Quay lui bản mới,2diễn tập, video/runbook/manifest và gói tuần10 |

Ước lượng37–40giờ cho Toản, khoảng24giờ Quỳnh. Phụ thuộc nền tảng có thể
làm trễ; kiểm nguồn ngay D1 và báo trong buổi. Không dùng mô phỏng thay
cho tiêu chí bình luận thật, không đổi tên JSON lookup thành GraphRAG.

Phương án kỹ thuật nhỏ: sidecar riêng môi trường, graph cục bộ có node/
edge/fact/provenance và traversal thật; giữ nguyên avatar, giọng và pipeline
queue đã ổn. Facebook chỉ ghi hỗ trợ khi có adapter/quyền và đã thử riêng;
chưa cần deploy Internet hoặc thêm chiều phát media lên nền tảng.

Trước tuần10 phải có sản phẩm kỹ thuật/bằng chứng thực, để viết báo cáo
từ số liệu đã kiểm. Giới hạn nghiệm thu nền tuần7–8 xem
[biên bản cuối](../reports/week8/final-review-20261206/user-confirmation.md).
