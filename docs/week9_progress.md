# Tuần 9 — tiến độ tích hợp 12/12/2026

Mã đã kiểm `8ba7ea3d42411b6a242c616d7489ccabcf0abe83`, nhánh `feature/week9-live-graph`.
Task1 spec/quality và scoped fix rereview approved. **Task2/final whole-branch
integration review pending; chưa push mốc này; chưa final LIVE freeze.**

| Mảng | Kết quả và giới hạn hiện tại |
|---|---|
| Quỳnh handoff `8f019d5` | 12 tệp: pack 7, dictionary, K9/L9 CSV, summary, handoff addition. Pack hợp lệ; suite definitions được nhận cho tooling, rubric conflicts còn mở; independent completion chỉ xác minh một phần |
| Reviewed graph | `4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e`; 131 nodes/200 facts/51 aliases; strict build/load exact pins main + clone, simulated và human review unverified |
| Engineering | Main retained Task1 421run/419pass/2skip +47 focused; native25/mock20/data15/UI/dryrun10. Clone mới đúng commit:421run/419pass/2skip, data15/UI/dryrun10/build/pins; thêm 10 reviewed-pack tests main |
| Evaluation | 50 planned (30 Week8 +12 K9 +8 L9),0 attempted/50 not_run; content planned21/10,combined31; rates null, không cải thiện giả tạo |
| Dec7 user confirmation | Cả7 bước manual đạt theo người dùng, nghe native cùng request; graph cũ `efa50620…`/115c04e. Safe receipt1 TikTok SP001 +2 simulated; không chuyển sang graph mới |
| Còn thiếu | 10 đường dẫn evidence tác giả không có trong handoff, mapping/excluded terms chờ Quỳnh, K9-05/09 và L9-08/L9-01 rubric revision, scoring/signoff; timing/soak/video chưa giao số liệu. Graph mới cần cùng-request real/audio retest |

[Milestone và exact commands](../reports/week9/integration-20261212/README.md),
[audit](../reports/week9/integration-20261212/handoff_review.md),
[historical user/receipt evidence](../reports/week9/integration-20261212/historical_runtime.md),
[operator sequence](week9_operator_guide.md), [Week10 handoff](week10_handoff.md).
Không đọc khóa/copy .env, cài dependency, gọi paid/network provider, capture mới
hay chạy media/server trong tích hợp offline này. Clone dùng interpreter đã có.

Mốc cũ được giữ nguyên ở [D0](../reports/week9/d0-baseline-20261206/unit-tests.txt),
[D1 capture](../reports/week9/d1-source-20261206-01/README.md),
[Task8](../reports/week9/task8-checkpoint-20261206/README.md),
[post-review396](../reports/week9/post-review-20261206/README.md) và
[review resolution e7d7066](../reports/week9/review_resolution_20261206.md).
Các trạng thái pending/not_run trong snapshot cũ là lịch sử, không ghi đè xác nhận
Dec7. Không có số đo agent mới về latency, soak, playback hoặc GPU inference.
