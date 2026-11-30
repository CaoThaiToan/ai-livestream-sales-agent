# Request Timing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this single task.

**Goal:** Trace each Echo/Chat request through the existing server pipeline.

**Architecture:** Carry server-owned monotonic timing metadata through existing
queues. Log boundaries without changing generated speech or remote calls.

**Tech Stack:** Python, unittest, aiohttp, existing Edge TTS and aiortc.

**Spec:** `docs/superpowers/specs/2026-11-29-request-timing-design.md`.

## Global Constraints

- Stay on `feature/week6-integration`; preserve current measurement files.
- No new dependencies, remote API calls, server restart, commit or push.
- Keep `answer_question()` and old metadata behavior intact.
- Never label server frame events as browser audible output.

## Review Focus

- Concurrent requests get distinct IDs, preserve timing context through threads.
- Echo skips agent; legacy direct calls without trace still work.
- TTS failure/empty audio never reports successful first audio enqueue.
- Internal monotonic metadata is removed from client notifications.
- Timing logs contain IDs/stages/numbers only, not user text or credentials.

### Task 1: Trace the existing request pipeline

**Files:** Create `utils/request_timing.py`, `tests/test_request_timing.py`,
`docs/week6_timing_guide.md`. Modify `server/routes.py`, `llm.py`,
`tts/base_tts.py`, `tts/edge.py`, `server/webrtc.py`, `avatars/base_avatar.py`.

**Interfaces:**
- `new_timing() -> dict`: server-generated request ID and monotonic start.
- `log_timing(metadata: dict, stage: str, duration: float | None = None)`:
  no-op for callers without timing context; logs elapsed from receipt.
- Metadata private key `_timing`; public notification key `request_id`.
- `/human` returns `data.request_id` for accepted Echo/Chat requests.

- [x] Write failing boundary tests for unique IDs, Echo/Chat metadata,
  stage durations, missing context, audio success/failure, and notifications.
- [x] Run `python -m unittest discover -s tests -p test_request_timing.py -v`;
  confirm failures describe missing timing behavior.
- [x] Add minimal shared timing helper and instrument existing boundaries.
- [x] Run new tests then `python -m unittest discover -s tests -p 'test_*.py' -v`.
  Expected: all tests pass without calling external APIs.
- [x] Request read-only review of the full working diff; address material issues.
- [x] Write concise Vietnamese restart/one-Echo/one-Chat instructions and log
  meanings; run `git diff --check`; leave changes reviewable and uncommitted.

## Kết quả thực hiện

- Đã quan sát 5 test mới thất bại trước khi thêm instrumentation; sau đó đạt.
- Review độc lập phát hiện `status=error` bị ghi agent_done và luồng TTS
  lỗi sau khi nhận dữ liệu một phần bị ghi tts_done. Hai test hồi quy mới
  thất bại trước sửa và đạt sau sửa nhãn. Giữ hành vi phát audio hiện tại.
- Chạy toàn bộ `python -m unittest discover -s tests -p 'test_*.py' -v`
  bằng Python môi trường livetalking: 19/19 đạt, exit code 0.
- `git diff --check`: đạt. Không gọi API thật hoặc restart server.
- Ruling: giữ đóng event loop trong finally tại EdgeTTS vì test phát hiện
  ResourceWarning từ event loop cũ không được đóng sau mỗi lượt.
- Chưa commit/push. Đang chờ Toản khởi động lại và thử một Echo/một Chat
  để kiểm tra trên đường phát âm thanh thật; chưa kết luận giảm độ trễ.
