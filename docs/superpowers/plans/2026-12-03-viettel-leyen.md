# Viettel Lê Yến Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cho phép thử giọng Lê Yến trên avatar bằng token Viettel do người dùng giữ kín.

**Architecture:** Một plugin BaseTTS với client HTTPS và decoder WAV dùng chung cho script thử một câu. Provider được chọn qua CLI, dữ liệu phát giữ nguyên vòng đời request của tuần 7.

**Tech Stack:** Python, aiohttp, numpy, soundfile, resampy, unittest; không thêm dependency.

**Spec:** `docs/superpowers/specs/2026-12-03-viettel-leyen.md`

## Global Constraints

- VIETTEL_TTS_TOKEN chỉ ở môi trường/getpass; không tự đọc bí mật hoặc gọi tổng hợp thật.
- Endpoint HTTPS cố định, không redirect/retry; timeout hữu hạn, tối đa 8 MiB WAV.
- Giọng hn-leyen, speed 1.0, WAV option 2, without_filter false.
- Không restart server, sửa .env dùng chung, đổi config.yaml mặc định hoặc triển khai UI tuần 8.
- Dùng lại worktree feature/week7-comments, giữ nguyên báo cáo chưa được git theo dõi.

## Review Focus

- Server trả JSON lỗi với HTTP 200: báo lỗi, không phát end giả.
- Token/response lỗi chứa bí mật: thông báo và báo cáo không lộ dữ liệu đó.
- Hủy trong lúc tải hoặc xếp frame: không đẩy âm thanh đến muộn.
- WAV cắt đuôi hoặc chỉ có header: không coi là âm thanh hoàn chỉnh.
- Câu ngắn dưới một frame: giữ mẫu và gắn end cùng request.

### Task 1: Client, decoder và plugin

**Files:** Create `tts/viettel.py`, `tests/test_viettel_tts.py`; modify `avatars/base_avatar.py`, `config.py`, `.env.example`.

**Interfaces:**
- `ViettelTTSError`, `ViettelTTSCancelled(ViettelTTSError)` có thông báo an toàn.
- `synthesize_wav(text: str, token: str, voice: str = 'hn-leyen', *, is_cancelled=None) -> bytes`.
- `decode_wav(data: bytes) -> tuple[np.ndarray, int]`: WAV hợp lệ, samples mono float32 và sample rate gốc.
- `ViettelTTS(BaseTTS).txt_to_audio((text, metadata))` giữ lifecycle và lỗi tương tự Edge.

- [ ] Viết test và xác nhận RED khi chưa có module: payload, lỗi HTTP/JSON, token thiếu, redirect, timeout, giới hạn kích thước, WAV hỏng/cắt/im lặng, resample, âm cuối ngắn, callback lỗi/hủy.
- [ ] Viết client/plugin tối thiểu, đăng ký `vietteltts`, thêm tên biến môi trường ví dụ rỗng.
- [ ] Chạy test mới GREEN và toàn bộ unittest của dự án.

### Task 2: Lệnh thử và hướng dẫn

**Files:** Create `scripts/probe_viettel_tts.py`, `tests/test_viettel_probe.py`, `docs/huong_dan_giong_le_yen.md`.

**Interfaces:** Dùng `synthesize_wav`, `decode_wav`, exceptions của Task 1. CLI một câu, `--dry-run`, `--output-dir`, `--text` tùy chọn, mặc định hn-leyen. Nhập token từ VIETTEL_TTS_TOKEN hoặc getpass, không tham số token.

- [ ] Viết test RED cho dry-run không mạng/token, báo cáo thành công bằng WAV fixture và lỗi có khử bí mật.
- [ ] Script gọi đúng một lần, lưu WAV và JSON an toàn, exit khác 0 nếu lỗi; mặc định output có thời gian riêng, không ghi đè kết quả cũ.
- [ ] Hướng dẫn nhập token kín, probe một câu rồi mới restart server do người dùng thao tác; lấy SID mới, thử một comment rồi batch, và quay lại Emma bằng CLI khi cần.

### Task 3: Rà soát và bàn giao

- [ ] Review độc lập diff và các trường hợp nguy cơ; sửa vấn đề có test tái hiện.
- [ ] Chạy toàn bộ unittest, 20 ca mock, CLI help/dry-run và diff check. Không gọi API tổng hợp thật.
- [ ] Ghi kết quả đã xác minh, giới hạn runtime còn chờ và lệnh người dùng nhập token/chạy thử.

Ruling: User đã chọn provider/giọng và cung cấp điều kiện còn thiếu (đã có token); tiếp tục phần tích hợp đã nêu, không yêu cầu duyệt lại hoặc xin quyền đọc token. Không commit/push ngoài yêu cầu hiện tại.

Ruling sau review: dùng aiohttp đã có thay cho urllib để timeout tổng 45 giây có hiệu lực cả khi máy chủ gửi nhỏ giọt. Bài tái hiện dùng HTTP server loopback offline; không gửi token thật. Probe không tạo audio/report khi dry-run, nhưng import logger hiện có của dự án có thể tạo/ghi livetalking.log trong thư mục làm việc.
