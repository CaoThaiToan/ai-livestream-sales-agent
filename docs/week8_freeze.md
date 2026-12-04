# Ứng viên khóa tuần 8 — chưa chốt N14

Mã ứng viên sau gộp và hoàn thiện UI/tooling: `5f3dbad` trên nhánh
`feature/week8-operator`. Đây là checkpoint kiểm thử, chưa phải bản nghiệm thu.

- Hash dữ liệu/cấu hình, dependency và kết quả offline:
  `reports/week8/integration-20261204/candidate-manifest.json`,
  `python-packages.json`, `unit-tests.txt`.
- Khôi phục offline bằng clone Git riêng, checkout đúng commit và chạy lại
  suite; xem `rollback-git-checkout-summary.json`. Không đụng worktree cũ.
- Lần thử archive không có `.git` cũng được giữ ở `rollback-offline-summary.json`;
  công cụ chuẩn bị hồ sơ yêu cầu Git metadata, nên không coi lần đó là đạt.
- Chưa có hai thiết bị/âm thanh thật, kết quả 30 ca, hai phiên chạy dài và
  quay lui có tiếng; `n14_complete` vẫn false. Không biến báo cáo preparation
  của Quỳnh thành nghiệm thu.
- Sau khi thực hiện các bước thủ công, lưu commit ứng viên mới nếu sửa mã,
  chạy lại các ca liên quan và ghi hash/version/bằng chứng của đúng bản đó.

Theo [hướng dẫn vận hành](week8_operator_guide.md) và
[trạng thái tích hợp](week78_integration_status.md) để thực hiện phần còn lại.
