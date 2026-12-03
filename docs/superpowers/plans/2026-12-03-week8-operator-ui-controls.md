# Week 8 Operator UI and Queue Controls Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete N8–N10 by adding a secure LAN comment sender, bounded queue monitor, and explicit pause/cancel/stop operations.

**Architecture:** Add serialized state transitions to `CommentQueueManager`; protect queue snapshot/control routes with existing comment API auth; expose them through a static, same-origin mobile page that never persists its bearer token. Preserve old API and per-request audio cleanup.

**Tech Stack:** Python 3.12, aiohttp, existing queue/runtime, plain HTML/CSS/JavaScript, unittest.

**Spec:** `docs/superpowers/specs/2026-12-03-week8-operator-ui-controls.md`

## Global Constraints

- Preserve `POST /api/comments`, `GET /api/comments/{request_id}`, six-field schema, 8192-byte request cap, and source allowlist.
- Reuse `_comment_access_error`; authenticate before reading a request body or resolving controls; do not treat CORS or SID as authentication.
- Keep `COMMENT_API_TOKEN` out of URLs, reports, logs, localStorage, and sessionStorage; the phone page holds it in memory only.
- Keep no more than 10 waiting items per avatar and one supervised processor; do not start a successor until cancelled speech cleanup completes.
- `stop_speaking` targets one active request; late audio from cancelled work must not leak into a later request.
- Render comments, answers, and errors as text, not HTML. Mark traffic simulated and distinguish server status from listener evidence.
- Do not alter `.env`, avatar/model/audio/TTS/default voice, agent answer schema, or user test reports; no live synthesis during automated tests.

## Review Focus

- A paused intake request with a duplicate ID must return the existing duplicate without enqueuing another item.
- Cancelling a waiting item at capacity must immediately release one slot and preserve FIFO for other waiting records.
- Processing pause racing with worker dequeue must not start another item after the pause acknowledgement.
- Stopping the active request with late frames or failed flush must block the next item until cleanup is verified.
- Wrong/missing bearer, wrong SID/request ID, stale session, malicious markup, and token-bearing error text must not expose/control another request.

### Task 1: Queue lifecycle state and safe bounded snapshot

**Files:** Modify `server/comment_queue.py`; create `tests/test_comment_controls.py`.

**Interfaces:**
- `CommentQueueManager.snapshot(sessionid: str, limit: int = 20) -> dict | None` returns a capped public status with pause flags, blocked/cleanup state, active, FIFO waiting, and recent records. Excludes Event, avatar, callbacks, timestamps used internally, and raw provider exceptions.
- `CommentQueueManager.apply_control(sessionid: str, action: str, request_id: str | None = None) -> dict` owns all per-session state mutation and returns stable `status`/error codes.
- Use one shared condition/lock for the deque, active transition, and pause flags; cancellation removes the exact waiting request and immediately frees capacity.
- Before each implementation substep: add focused test, observe expected failure, then minimal implementation. Cover intake pause/duplicate/idempotent resume, FIFO + max waiting, cancel waiting/capacity recovery, processing pause/dequeue race, active stop, stale request, session detach, failed flush and late callbacks.
- Verify focused tests and all current unittest tests.

### Task 2: Authenticated snapshot/control API and answer evidence

**Files:** Modify `server/routes.py`, `llm.py`, `server/comment_queue.py`; update `tests/test_comment_http.py`; create/extend `tests/test_comment_controls.py`.

**Interfaces:**
- `GET /api/comment-queue?sessionid=...` returns only a bounded snapshot for a live session.
- `POST /api/comment-controls` body is either exactly `{sessionid, action}` or `{sessionid, action, request_id}`. Action allowlist is the six actions in the spec; body cap is 8192 bytes.
- Reuse existing auth and explicit HTTP status behavior; no admin session route or arbitrary queue internals.
- Add an internal callback/metadata path so `llm_response` records answer, product IDs, and agent status for the matching request. Do not change `answer_question()` schema. On cancel/close/error, no late answer can update a successor request.
- Tests exercise bearer/loopback, auth-before-body, unknown/closed SID, malformed/extra body fields, wrong/stale request, duplicate/active cancel, stop lifecycle, snapshot cap, no internal values/leaks, and answer-to-request correlation.
- Run focused HTTP/queue suites and full unittest suite.

### Task 3: Mobile LAN sender, queue dashboard, and guide

**Files:** Create `web/comments.html`, `web/comments.js`, `tests/test_comment_ui.py`, `docs/week8_operator_contract.md`, `docs/week8_operator_guide.md`; update `docs/huong_dan_test_tuan_7.md` if needed.

**Interfaces:** Static same-origin page at `/comments.html`. User enters active SID, optional `COMMENT_API_TOKEN` in a password field, Vietnamese comment up to 500 characters; generated canonical payload has `source=simulated`, unique request ID inputs, and timezone-aware timestamp. Display response, request status, bounded queue, target answer/products, and controls. Poll at a bounded 2-second interval only while page visible. Clear token on pagehide and use it only as an in-memory Bearer header. Do not auto-resubmit after network loss.

- Test invalid SID/token/API errors and server-side contract; test DOM sink policy/unsafe markup through browser if Playwright is already available, otherwise provide a manual browser checklist and keep API security coverage automated.
- Page must work on a narrow phone viewport and label source `MÔ PHỎNG`; status `completed` says server audio completed, not that a listener heard it.
- Guide covers two devices, trusted LAN, token entry/cleanup, SID selection, one-comment smoke test, 5-comment manual test, FIFO/duplicate, pause/cancel/stop, and evidence recording. Do not claim human hearing from UI/API status.
- Run full tests/mock suite and conduct local UI smoke test without real Gemini/TTS calls if the environment permits.

### Task 4: N8–N10 evidence boundary and handoff

- Record G0 authorization from Toản's 03/12 instruction; leave Quỳnh workload/content/manual acceptance confirmations pending until actually received.
- Write `docs/week8_progress.md` with code-level tests complete, N8–N10 manual tasks pending, and N11–N14 still not run.
- Keep phone/LAN/audio, 5-comment listener, and fault-recovery results in per-run reports; preserve `not_run`, `not_observed`, `silent`, `cut`, and failure cases.
- No claim of entire week 8 completion before 30-case manual review, two 20–30 minute soak sessions, and rollback exercise.

The direct caller instruction “tiếp tục công việc tuần 8” on 03/12/2026 authorizes implementation of the already shared N8–N14 plan. The current work is scoped to N8–N10; user-visible manual confirmations and later N11–N14 remain separate tasks. Do not push, publish, merge, or alter the week 7 checkout from this worktree.
