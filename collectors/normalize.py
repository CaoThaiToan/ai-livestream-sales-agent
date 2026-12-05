"""Pure TikTok capture projection and bounded, per-run conflict observation.

No submission/network side effects. Keep CaptureEvent as private raw evidence;
canonicalize, observe and persist the observation before submitting. A conflict
must never be submitted. Registry exhaustion must stop the run, not evict keys.
"""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
import re
import threading
from typing import Literal
import unicodedata

from collectors.contracts import CaptureEvent


def _text(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid_text")
    result = unicodedata.normalize("NFC", value).strip()
    if not 1 <= len(result) <= 500:
        raise ValueError("invalid_text")
    try:
        result.encode("utf-8")
    except UnicodeError:
        raise ValueError("invalid_text") from None
    return result


def _native_id(value: str, kind: str) -> str:
    # Native IDs are opaque. Never trim or NFC-normalize distinct identities.
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("invalid_native_identity")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("invalid_native_identity") from None
    prefix = "tiktok:v1:sha256:"
    if len(value) <= 128 and not value.startswith(prefix):
        return value
    encoded = json.dumps(["tiktok", "v1", kind, value], ensure_ascii=False,
                         separators=(",", ":")).encode("utf-8")
    return prefix + kind + ":" + hashlib.sha256(encoded).hexdigest()


def _timestamp(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid_timestamp")
    value = value.strip()
    if not 1 <= len(value) <= 64 or not re.match(r"^\d{4}-\d{2}-\d{2}T", value):
        raise ValueError("invalid_timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
    except ValueError:
        raise ValueError("invalid_timestamp") from None
    return value


def canonicalize(capture: CaptureEvent, sessionid: str) -> dict[str, str]:
    """Return exactly the six queue fields; do not modify raw capture.

    Native room/comment identity survives reconnect, capture/version/SID changes.
    Native IDs <=128 chars remain opaque; overlength or reserved-prefix IDs use
    SHA256 of compact UTF-8 JSON ["tiktok","v1",kind,native_id]. Only text and
    operator SID receive NFC/trim. No provider time means explicit received_at.
    """
    if not isinstance(capture, CaptureEvent) or capture.platform != "tiktok":
        raise ValueError("unsupported_capture")
    if not isinstance(sessionid, str):
        raise ValueError("invalid_sessionid")
    sessionid = unicodedata.normalize("NFC", sessionid).strip()
    if not 1 <= len(sessionid) <= 128:
        raise ValueError("invalid_sessionid")
    try:
        sessionid.encode("utf-8")
    except UnicodeError:
        raise ValueError("invalid_sessionid") from None
    received_at = _timestamp(capture.received_at)
    has_platform_time = capture.platform_created_at is not None
    basis = "platform_created_at" if has_platform_time else "received_at"
    if capture.timestamp_basis != basis:
        raise ValueError("invalid_timestamp_basis")
    created_at = _timestamp(capture.platform_created_at) if has_platform_time else received_at
    return {
        "sessionid": sessionid, "source": "tiktok",
        "live_id": _native_id(capture.native_live_id, "live"),
        "comment_id": _native_id(capture.native_comment_id, "comment"),
        "text": _text(capture.raw_text), "created_at": created_at,
    }


class IdentityRegistryFull(Exception):
    """Fail closed: preserve every observed identity and stop admitting new IDs."""


class IdentityRegistry:
    """Observe one capture run, atomically; no silent eviction or I/O.

    Fingerprint NFC/trim text per native source/room/comment, excluding fallback
    receive time and reconnect metadata. Duplicate observations retain the first
    fingerprint, including after conflicts. Outcomes are for caller-owned private
    evidence; this registry does not imply delivery or persist across runs.
    """

    def __init__(self, *, max_entries: int = 2000):
        if type(max_entries) is not int or max_entries < 1:
            raise ValueError("invalid_registry_limit")
        self._max_entries = max_entries
        self._fingerprints: dict[tuple[str, str, str], bytes] = {}
        self._lock = threading.Lock()

    def observe(self, capture: CaptureEvent) -> Literal["new", "duplicate", "conflict"]:
        """Validate/remember identity; raise on capacity before admitting a new ID."""
        payload = canonicalize(capture, "identity-registry")
        key = (payload["source"], payload["live_id"], payload["comment_id"])
        fingerprint = hashlib.sha256(payload["text"].encode("utf-8")).digest()
        with self._lock:
            previous = self._fingerprints.get(key)
            if previous is not None:
                return "duplicate" if previous == fingerprint else "conflict"
            if len(self._fingerprints) >= self._max_entries:
                raise IdentityRegistryFull("identity_registry_full")
            self._fingerprints[key] = fingerprint
            return "new"
