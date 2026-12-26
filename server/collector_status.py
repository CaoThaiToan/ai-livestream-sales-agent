"""Per-avatar collector health for the operator dashboard."""

import re
import time


STALE_SECONDS = 10
_LIMITS = {
    "received": 2**31 - 1,
    "not_sent": 2**31 - 1,
    "unknown_delivery": 2**31 - 1,
    "buffered": 50,
}
_TIMERS = {"remaining_seconds": 3600, "elapsed_seconds": 2**31 - 1}
_FIELDS = {"sessionid", "run_id", "state", "stop_reason", *_LIMITS}
_STOP_REASONS = {
    "operator_stop", "duration", "disconnected", "reconnected", "room_changed",
    "provider_ended", "provider_error", "cancelled", "evidence_cap", "evidence_failure",
    "not_live", "target_not_found", "version_mismatch",
    "evidence_row_too_large", "identity_registry_full", "http_rejection", "invalid_response",
    "transport_incomplete", "attempt_cancelled", "response_too_large", "invalid_encoding",
    "invalid_framing", "invalid_payload",
}


def record_status(avatar, payload) -> bool:
    """Validate the heartbeat and replace one snapshot on the owning avatar."""
    if not isinstance(payload, dict):
        return False
    timers = payload.keys() & _TIMERS.keys()
    if not timers or payload.keys() != _FIELDS | timers:
        return False
    sid, run_id = payload["sessionid"], payload["run_id"]
    if not isinstance(sid, str) or not 1 <= len(sid) <= 128 or sid != sid.strip():
        return False
    if not isinstance(run_id, str) or not re.fullmatch(r"[a-f0-9]{32}", run_id):
        return False
    state, reason = payload["state"], payload["stop_reason"]
    if state == "stopped":
        if not isinstance(reason, str) or reason not in _STOP_REASONS:
            return False
    elif state not in ("connected", "backpressure") or reason is not None:
        return False
    limits = _LIMITS | {name: _TIMERS[name] for name in timers}
    for field, limit in limits.items():
        if type(payload[field]) is not int or not 0 <= payload[field] <= limit:
            return False

    previous = getattr(avatar, "_collector_status", None)
    if previous is not None:
        old_id, _, old_data = previous
        # A delayed shutdown from a previous process must not end a new live.
        if old_id != run_id and state == "stopped":
            return False
        if old_id == run_id and old_data["state"] == "stopped" and state != "stopped":
            return False
    public = {key: payload[key] for key in limits}
    public.update(state=state, stop_reason=reason)
    avatar._collector_status = run_id, time.monotonic(), public
    return True


def read_status(avatar) -> dict | None:
    """Show signal loss separately from an explicit collector shutdown."""
    snapshot = getattr(avatar, "_collector_status", None)
    if snapshot is None:
        return None
    _, timestamp, saved = snapshot
    public = saved.copy()
    if public["state"] == "stopped":
        if "remaining_seconds" in public:
            public["remaining_seconds"] = 0
    else:
        elapsed = time.monotonic() - timestamp
        if "remaining_seconds" in public:
            public["remaining_seconds"] = max(0, public["remaining_seconds"] - int(elapsed))
        if "elapsed_seconds" in public:
            public["elapsed_seconds"] += int(min(elapsed, STALE_SECONDS))
        if elapsed > STALE_SECONDS:
            public["state"] = "stale"
    return public
