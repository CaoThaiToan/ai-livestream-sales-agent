# Khóa nền tuần 8 — cập nhật 06/12/2026

**Quyết định:** chấp nhận nền theo test mã và Toản xác nhận toàn bộ hướng
dẫn đạt; [biên bản/giới hạn](../reports/week8/final-review-20261206/user-confirmation.md).
Mã sau guard validation `edb7807`; không đổi UI/audio hợp lệ, chỉ từ chối
request_id dư trên pause/resume. Fresh 220/220 tests. Archive đo từng lượt
chưa đủ; chưa có xác nhận riêng Quỳnh. E01/E02 là biến thể cấu hình.

Phần dưới giữ diễn biến checkpoint trước xác nhận cuối:

Mã ứng viên sau gộp và hoàn thiện UI/tooling: `5f3dbad` trên nhánh
`feature/week8-operator`. Đây là checkpoint kiểm thử, chưa phải bản nghiệm thu.

- Hash dữ liệu/cấu hình, dependency và kết quả offline:
  `reports/week8/integration-20261204/candidate-manifest.json`,
  `python-packages.json`, `unit-tests.txt`.
- Khôi phục offline bằng clone Git riêng, checkout đúng commit và chạy lại
  suite; xem `rollback-git-checkout-summary.json`. Không đụng worktree cũ.
- Lần thử archive không có `.git` cũng được giữ ở `rollback-offline-summary.json`;
  công cụ chuẩn bị hồ sơ yêu cầu Git metadata, nên không coi lần đó là đạt.
- Cập nhật 05/12: Toản đã xác nhận LAN/âm thanh và các nhóm kiểm tra trong
  `manual-confirmations-20261205.md`, phủ tiêu chí 14/30 ca theo hội thoại.
  Khi đó chưa đủ kết quả 30 ca có phiếu/log, hai phiên chạy dài và quay lui
  có tiếng; checkpoint ấy chưa chốt. Trạng thái hiện tại xem biên bản
  06/12; không sửa manifest preparation lịch sử thành đã quan sát.
- Sau khi thực hiện các bước thủ công, lưu commit ứng viên mới nếu sửa mã,
  chạy lại các ca liên quan và ghi hash/version/bằng chứng của đúng bản đó.

Theo [hướng dẫn vận hành](week8_operator_guide.md) và
[trạng thái tích hợp](week78_integration_status.md) để thực hiện phần còn lại.
