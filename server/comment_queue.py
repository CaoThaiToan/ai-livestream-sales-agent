"""Bounded external-comment queue for the existing LiveTalking pipeline."""

from __future__ import annotations

from collections import deque
from itertools import islice
from dataclasses import dataclass, field
from datetime import datetime
import threading
import time
import uuid
from typing import Any, Callable, Optional

from collectors.sales_policy import Decision, classify
from llm import llm_response
from utils.logger import logger
from utils.request_timing import log_timing


MAX_COMMENT_LENGTH = 500
MAX_IDENTIFIER_LENGTH = 128
QUEUE_SIZE = 10
GROUP_WINDOW_SECONDS = 15
MAX_OVERTAKES = 5
TERMINAL_STATUSES = {"completed", "failed", "cancelled", "grouped", "filtered"}
# TikTok has a tested native adapter; the source label alone proves no live run.
ALLOWED_SOURCES = {"simulated", "replay", "tiktok"}


@dataclass
class CommentRecord:
    request_id: str
    sessionid: str
    source: str
    live_id: str
    comment_id: str
    text: str
    created_at: str
    priority: int = 0
    group_key: Optional[tuple[str, str]] = None
    grouped_into: Optional[str] = None
    group_size: int = 1
    skip_reason: Optional[str] = None
    overtaken: int = 0
    received_at: float = field(default_factory=lambda: time.monotonic(), repr=False)
    status: str = "waiting"
    error: str = ""
    voice_issue: str = ""
    voice_backup: str = ""
    answer: Optional[str] = None
    product_ids: list[str] = field(default_factory=list)
    agent_status: Optional[str] = None
    started_at: float = field(default_factory=time.perf_counter, repr=False)
    cancel_event: threading.Event = field(default_factory=threading.Event, repr=False)
    done: threading.Event = field(default_factory=threading.Event, repr=False)

    @property
    def key(self) -> tuple[str, str, str]:
        return self.source, self.live_id, self.comment_id

    def public_record(self) -> dict[str, Any]:
        item = {
            "request_id": self.request_id,
            "source": self.source,
            "live_id": self.live_id,
            "comment_id": self.comment_id,
            "text": self.text,
            "status": self.status,
            "priority": self.priority,
            "group_size": self.group_size,
            **({"skip_reason": self.skip_reason} if self.skip_reason else {}),
            **({"grouped_into": self.grouped_into} if self.grouped_into else {}),
            **({"error": self.error} if self.error else {}),
        }
        if self.voice_issue:
            item.update(voice_issue=self.voice_issue, voice_backup=self.voice_backup)
        if self.agent_status is not None:
            item.update(
                answer=self.answer or "",
                product_ids=list(self.product_ids),
                agent_status=self.agent_status,
            )
        return item

    def to_dict(self) -> dict[str, Any]:
        return {**self.public_record(), "sessionid": self.sessionid, "created_at": self.created_at}


@dataclass
class _SessionQueue:
    avatar: Any
    items: deque[CommentRecord]
    records: dict[tuple[str, str, str], CommentRecord] = field(default_factory=dict)
    stop: threading.Event = field(default_factory=threading.Event)
    worker: Optional[threading.Thread] = None
    active: Optional[CommentRecord] = None
    blocked: bool = False
    intake_paused: bool = False
    processing_paused: bool = False
    cleanup_error: Optional[str] = None
    stats: dict[str, int] = field(default_factory=lambda: dict.fromkeys(
        ("received", "accepted", "completed", "failed", "cancelled", "grouped", "filtered",
         "spam", "off_topic"), 0
    ))

    def finish(self, record: CommentRecord, status: str, error: str = "") -> None:
        """Record each terminal state once, even after the history entry is pruned."""
        if record.status in TERMINAL_STATUSES:
            return
        record.status = status
        record.error = error
        self.stats[status] += 1
        record.done.set()

    def group_leader(self, record: CommentRecord) -> Optional[CommentRecord]:
        if record.group_key is None:
            return None
        for leader in (self.active, *self.items):
            if (leader is not None and leader.status in {"waiting", "processing", "enqueued"}
                    and leader.live_id == record.live_id and leader.group_key == record.group_key
                    and record.received_at - leader.received_at <= GROUP_WINDOW_SECONDS):
                return leader
        return None

    def enqueue(self, record: CommentRecord) -> None:
        # FIFO within a priority. Do not keep delaying an older question in a busy live.
        index = len(self.items)
        for pending in reversed(self.items):
            if pending.priority >= record.priority or pending.overtaken >= MAX_OVERTAKES:
                break
            pending.overtaken += 1
            index -= 1
        self.items.insert(index, record)
        self.stats["accepted"] += 1


class CommentQueueManager:
    """Serialize comments and deduplicate against up to 2,000 terminal records.

    Active/waiting records are retained separately from the bounded history.
    Once a terminal record is pruned its external comment key may be reused;
    completion events must therefore also match the unique request ID.
    """

    def __init__(
        self,
        processor: Optional[Callable[[str, Any, dict[str, Any]], None]] = None,
        queue_size: int = QUEUE_SIZE,
        audio_timeout: float = 120.0,
        history_size: int = 2000,
    ) -> None:
        self.processor = processor or llm_response
        self.queue_size = min(QUEUE_SIZE, max(0, queue_size))
        self.audio_timeout = audio_timeout
        self.history_size = max(0, history_size)
        self._sessions: dict[str, _SessionQueue] = {}
        self._closed = False
        self._condition = threading.Condition(threading.RLock())
        # Keep existing lock users synchronized with the worker's condition.
        self._lock = self._condition

    def register_session(self, sessionid: str, avatar: Any, start_worker: bool = True) -> bool:
        with self._lock:
            if self._closed or getattr(avatar, "_comment_queue_retired", False):
                return False
            current = self._sessions.get(sessionid)
            if current is not None:
                return current.avatar is avatar
            state = _SessionQueue(avatar=avatar, items=deque())
            self._sessions[sessionid] = state
            setattr(avatar, "_comment_queue_manager", self)
            if start_worker:
                state.worker = threading.Thread(
                    target=self._worker,
                    args=(sessionid, state),
                    name=f"comment-queue-{sessionid}",
                    daemon=True,
                )
                state.worker.start()
            return True

    def submit(self, payload: dict[str, Any]) -> dict[str, Any]:
        valid, parsed, error = self.validate_payload(payload)
        if not valid:
            return {"status": "invalid", "error": error}

        sessionid = parsed["sessionid"]
        decision = classify(parsed["text"]) if parsed["source"] == "tiktok" else Decision()
        with self._lock:
            state = self._sessions.get(sessionid)
            if self._closed or state is None:
                return {"status": "invalid", "error": "session not found"}
            key = (parsed["source"], parsed["live_id"], parsed["comment_id"])
            existing = state.records.get(key)
            if existing is not None:
                return {
                    "status": "duplicate",
                    "request_id": existing.request_id,
                    "record": existing.to_dict(),
                }
            if state.intake_paused:
                return {"status": "paused", "error": "intake is paused"}
            if state.blocked:
                return {"status": "full", "error": "comment processor is still stopping",
                        "retryable": state.cleanup_error is None}
            if state.stop.is_set():
                return {"status": "invalid", "error": "session not found"}
            record = CommentRecord(
                request_id=uuid.uuid4().hex,
                sessionid=sessionid,
                source=parsed["source"],
                live_id=parsed["live_id"],
                comment_id=parsed["comment_id"],
                text=parsed["text"],
                created_at=parsed["created_at"],
                priority=decision.priority,
                group_key=decision.group_key,
                skip_reason=decision.skip_reason,
            )
            leader = state.group_leader(record)
            if record.skip_reason:
                state.stats[record.skip_reason] += 1
                state.finish(record, "filtered")
            elif leader is not None:
                leader.group_size += 1
                record.grouped_into = leader.request_id
                state.finish(record, "grouped")
            elif len(state.items) >= self.queue_size:
                return {"status": "full", "error": "comment queue is full"}
            else:
                state.enqueue(record)
                self._condition.notify_all()
            state.stats["received"] += 1
            state.records[record.key] = record
            self._prune_history(state)
            log_timing(
                {"_timing": {"request_id": record.request_id, "started_at": record.started_at}},
                "comment_received",
            )
            status = "accepted" if record.status == "waiting" else record.status
            return {"status": status, "request_id": record.request_id, "record": record.to_dict()}

    def apply_control(
        self, sessionid: str, action: str, request_id: Optional[str] = None
    ) -> dict[str, Any]:
        """Apply an operator control while holding the queue lifecycle lock."""
        with self._condition:
            state = self._sessions.get(sessionid)
            if state is None or state.stop.is_set():
                return {"status": "error", "error": "session_not_found"}
            if action == "pause_intake":
                state.intake_paused = True
                return {"status": "paused", "action": action}
            if action == "resume_intake":
                state.intake_paused = False
                self._condition.notify_all()
                return {"status": "resumed", "action": action}
            if action == "pause_processing":
                state.processing_paused = True
                self._condition.notify_all()
                return {"status": "paused", "action": action}
            if action == "resume_processing":
                state.processing_paused = False
                self._condition.notify_all()
                return {"status": "resumed", "action": action}
            if action == "stop_speaking":
                if not request_id:
                    return {"status": "error", "error": "request_id_required"}
                record = next(
                    (item for item in state.records.values() if item.request_id == request_id),
                    None,
                )
                if record is None:
                    return {"status": "error", "error": "request_not_found"}
                if record is state.active and record.status == "stopping":
                    return {"status": "stopping", "request_id": request_id}
                if (
                    record is not state.active
                    or record.status not in {"processing", "enqueued"}
                ):
                    return {"status": "error", "error": "request_not_active"}
                record.cancel_event.set()
                record.done.set()
                record.status = "stopping"
                state.blocked = True
                state.cleanup_error = None
                self._condition.notify_all()
                return {"status": "stopping", "request_id": request_id}
            if action == "cancel_waiting":
                if not request_id:
                    return {"status": "error", "error": "request_id_required"}
                record = next(
                    (item for item in state.records.values() if item.request_id == request_id),
                    None,
                )
                if record is None:
                    return {"status": "error", "error": "request_not_found"}
                if record.status == "cancelled" and record.error == "cancelled by operator":
                    return {"status": "cancelled", "request_id": request_id}
                if record.status != "waiting":
                    return {"status": "error", "error": "request_not_waiting"}
                try:
                    state.items.remove(record)
                except ValueError:
                    return {"status": "error", "error": "request_not_waiting"}
                record.cancel_event.set()
                state.finish(record, "cancelled", "cancelled by operator")
                self._prune_history(state)
                self._condition.notify_all()
                return {"status": "cancelled", "request_id": request_id}
            return {"status": "error", "error": "invalid_action"}

    def get(self, sessionid: str, source: str, live_id: str, comment_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            state = self._sessions.get(sessionid)
            record = state.records.get((source, live_id, comment_id)) if state else None
            return record.to_dict() if record else None

    def get_by_request_id(self, sessionid: str, request_id: str) -> Optional[dict[str, Any]]:
        with self._lock:
            state = self._sessions.get(sessionid)
            if state is None:
                return None
            for record in state.records.values():
                if record.request_id == request_id:
                    return record.to_dict()
            return None

    def snapshot(self, sessionid: str, limit: int = 20) -> Optional[dict[str, Any]]:
        """Return only bounded, public queue state for a registered session."""
        try:
            recent_limit = max(0, min(20, int(limit)))
        except (TypeError, ValueError):
            recent_limit = 0

        with self._condition:
            state = self._sessions.get(sessionid)
            if state is None:
                return None
            # Snapshot only the visible tail, even during a long broadcast.
            records = list(islice(reversed(state.records.values()), recent_limit))
            recent = [record.public_record() for record in reversed(records)]
            return {
                "sessionid": sessionid,
                "intake_paused": state.intake_paused,
                "processing_paused": state.processing_paused,
                "blocked": state.blocked,
                "cleanup_error": state.cleanup_error,
                "active": state.active.public_record() if state.active is not None else None,
                "waiting": [record.public_record() for record in state.items],
                "stats": dict(state.stats),
                "recent": recent,
                "queue_limit": self.queue_size,
            }

    def has_pending(self, sessionid: str) -> bool:
        """Whether queued speech or its cancellation cleanup still owns the avatar."""
        with self._lock:
            state = self._sessions.get(sessionid)
            return bool(state and (
                state.blocked or state.active is not None or any(
                    record.status in {"waiting", "processing", "enqueued"}
                    for record in state.records.values()
                )
            ))

    def mark_audio_end(
        self, sessionid: str, source: str, live_id: str, comment_id: str, request_id: str
    ) -> bool:
        with self._lock:
            state = self._sessions.get(sessionid)
            record = state.records.get((source, live_id, comment_id)) if state else None
            if record is None or record.request_id != request_id:
                return False
            if record.status in {"processing", "enqueued"}:
                state.finish(record, "completed")
                self._prune_history(state)
                return True
            return record.status == "completed"

    def close(self) -> None:
        with self._lock:
            self._closed = True
            states = [
                self._detach_session(sessionid, "server shutting down")
                for sessionid in list(self._sessions)
            ]
        for state in states:
            self._join_worker(state)

    def unregister_session(self, sessionid: str, reason: str = "avatar session closed") -> None:
        with self._lock:
            state = self._detach_session(sessionid, reason)
        self._join_worker(state)

    def _detach_session(self, sessionid: str, reason: str) -> Optional[_SessionQueue]:
        """Cancel and retire a session while the manager lock is held."""
        state = self._sessions.pop(sessionid, None)
        if state is not None:
            # WHEP clients may reuse a session ID after reconnecting. Retire the
            # old avatar generation, without retaining avatars or IDs forever.
            setattr(state.avatar, "_comment_queue_retired", True)
            state.stop.set()
            if state.active is not None:
                state.active.cancel_event.set()
                state.active.done.set()
            for record in state.records.values():
                if record.status not in {"waiting", "processing", "enqueued"}:
                    continue
                record.cancel_event.set()
                state.finish(record, "cancelled" if record.status == "waiting" else "failed",
                             "server shutting down" if reason == "server shutting down" else "avatar session closed")
            state.items.clear()
            if getattr(state.avatar, "_comment_queue_manager", None) is self:
                try:
                    delattr(state.avatar, "_comment_queue_manager")
                except AttributeError:
                    pass
            self._condition.notify_all()
        return state

    @staticmethod
    def _join_worker(state: Optional[_SessionQueue]) -> None:
        if state is not None and state.worker is not None and state.worker is not threading.current_thread():
            state.worker.join(timeout=0.2)

    def _worker(self, sessionid: str, state: _SessionQueue) -> None:
        while True:
            with self._condition:
                while not state.stop.is_set() and (
                    state.processing_paused or not state.items
                ):
                    self._condition.wait()
                if state.stop.is_set():
                    return
                record = state.items.popleft()
                if record.status != "waiting":
                    continue
                record.status = "processing"
                state.active = record
            try:
                self._process_record(sessionid, state, record)
            finally:
                with self._condition:
                    state.active = None
                    self._condition.notify_all()

    def _fail_record(self, state: _SessionQueue, record: CommentRecord, error: str) -> None:
        with self._lock:
            if record.status not in {"processing", "enqueued"}:
                return
            # Cancellation must be visible to every speech stage before completion
            # wakes the worker and before any old audio is flushed.
            record.cancel_event.set()
            state.blocked = True
            state.finish(record, "failed", error)
            self._prune_history(state)

    def _process_record(self, sessionid: str, state: _SessionQueue, record: CommentRecord) -> None:
        deadline = time.monotonic() + self.audio_timeout
        processor_done = threading.Event()

        def voice_issue(code, fallback):
            with self._condition:
                if state.active is record and not record.cancel_event.is_set():
                    record.voice_issue = code
                    record.voice_backup = fallback

        def speech_failed(reason: str) -> None:
            # Provider exception text is never exposed through status records.
            self._fail_record(state, record, "speech processing failed")

        def capture_agent_response(answer: str, product_ids: list[str], agent_status: str) -> None:
            if not isinstance(answer, str) or not isinstance(agent_status, str):
                return
            if not isinstance(product_ids, (list, tuple)):
                product_ids = []
            safe_product_ids = [
                item[:128] for item in product_ids
                if isinstance(item, str) and item
            ][:20]
            with self._condition:
                if (
                    state.stop.is_set()
                    or state.active is not record
                    or record.cancel_event.is_set()
                    or record.status not in {"processing", "enqueued"}
                ):
                    return
                record.answer = answer[:2000]
                record.product_ids = safe_product_ids
                record.agent_status = agent_status[:32]

        datainfo = {
            "_timing": {"request_id": record.request_id, "started_at": record.started_at},
            "_comment_id": record.comment_id,
            "_comment_source": record.source,
            "_comment_live_id": record.live_id,
            "_comment_request_id": record.request_id,
            "_on_agent_response": capture_agent_response,
            "_cancel_event": record.cancel_event,
            "_on_speech_error": speech_failed,
            "_on_voice_issue": voice_issue,
        }

        def process() -> None:
            try:
                if not record.cancel_event.is_set():
                    log_timing(datainfo, "comment_worker_start", time.perf_counter() - record.started_at)
                    self.processor(record.text, state.avatar, datainfo)
            except Exception:
                logger.exception("comment queue processing failed request_id=%s", record.request_id)
                self._fail_record(state, record, "comment processing failed")
            finally:
                with self._lock:
                    if record.status == "processing":
                        record.status = "enqueued"
                processor_done.set()

        # One supervised daemon per active session. A timed-out processor must
        # return before this worker can start another, preventing thread buildup.
        processor = threading.Thread(target=process, name=f"comment-processor-{sessionid}", daemon=True)
        with self._lock:
            if state.stop.is_set():
                return
            processor.start()

        if not record.done.wait(max(0.0, deadline - time.monotonic())):
            self._fail_record(state, record, "audio end timeout")

        flushed = False
        while True:
            if record.cancel_event.is_set() and not flushed:
                if not self._flush(state):
                    with self._condition:
                        if record.status in {"processing", "enqueued", "stopping"}:
                            state.finish(record, "failed", "audio cleanup failed")
                            self._prune_history(state)
                    return
                flushed = True
            if state.stop.is_set():
                return
            if processor_done.is_set():
                with self._condition:
                    if record.status == "stopping":
                        state.finish(record, "cancelled", "stopped by operator")
                        self._prune_history(state)
                    state.blocked = False
                    state.cleanup_error = None
                return
            if time.monotonic() >= deadline:
                with self._lock:
                    record.cancel_event.set()
                    state.blocked = True
                self._fail_record(state, record, "audio end timeout")
            processor_done.wait(0.02)

    def _flush(self, state: _SessionQueue) -> bool:
        flush = getattr(state.avatar, "flush_talk", None)
        if flush is not None:
            try:
                flush()
            except Exception:
                logger.exception("comment queue audio flush failed")
                # Starting the next comment after a failed flush could mix audio.
                with self._condition:
                    state.stop.set()
                    state.blocked = True
                    state.cleanup_error = "audio cleanup failed"
                    for record in state.records.values():
                        if record.status == "waiting":
                            record.cancel_event.set()
                            state.finish(record, "cancelled", "audio cleanup failed")
                    state.items.clear()
                    self._prune_history(state)
                return False
        return True

    def _prune_history(self, state: _SessionQueue) -> None:
        terminal = [
            key for key, record in state.records.items()
            if record.status in TERMINAL_STATUSES
        ]
        for key in terminal[:max(0, len(terminal) - self.history_size)]:
            del state.records[key]

    @staticmethod
    def validate_payload(payload: Any) -> tuple[bool, dict[str, str], str]:
        if not isinstance(payload, dict):
            return False, {}, "JSON object required"
        required = ("sessionid", "source", "live_id", "comment_id", "text", "created_at")
        if set(payload) != set(required):
            return False, {}, "payload must contain only the documented fields"
        if any(not isinstance(payload.get(key), str) for key in required):
            return False, {}, "required fields must be strings"
        parsed = {key: payload[key].strip() for key in required}
        if not all(parsed[key] for key in required):
            return False, {}, "required fields cannot be empty"
        if any(
            len(parsed[key]) > MAX_IDENTIFIER_LENGTH
            for key in ("sessionid", "live_id", "comment_id")
        ):
            return False, {}, f"sessionid, live_id, and comment_id must be at most {MAX_IDENTIFIER_LENGTH} characters"
        if len(parsed["created_at"]) > 64:
            return False, {}, "created_at must be at most 64 characters"
        if parsed["source"] not in ALLOWED_SOURCES:
            return False, {}, "unsupported source"
        if not 1 <= len(parsed["text"]) <= MAX_COMMENT_LENGTH:
            return False, {}, f"text must contain 1-{MAX_COMMENT_LENGTH} characters"
        try:
            timestamp = datetime.fromisoformat(parsed["created_at"].replace("Z", "+00:00"))
            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError("timezone required")
        except ValueError:
            return False, {}, "created_at must be a timezone-aware ISO-8601 timestamp"
        return True, parsed, ""
