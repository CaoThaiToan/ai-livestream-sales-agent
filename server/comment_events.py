"""Adapt Quynh's mock fixture records to the simulated comment queue contract.

This module deliberately has no avatar, model, network, or queue imports. A
fixture is simulated input even when its platform field names a real service;
this adapter does not implement a live platform collector.
"""

from __future__ import annotations

from datetime import datetime
import json
import re
from typing import Any


# Match the queue's public limits without importing its model dependencies.
MAX_IDENTIFIER_LENGTH = 128
MAX_COMMENT_LENGTH = 500
MAX_TIMESTAMP_LENGTH = 64
FIXTURE_FIELDS = frozenset({
    "source", "platform", "live_video_id", "comment_id", "message", "created_at"
})
FIXTURE_PLATFORMS = frozenset({"facebook", "tiktok", "youtube"})


def normalize_fixture_event(event: Any, sessionid: str) -> dict[str, str]:
    """Return the six queue fields, or raise ``ValueError`` for invalid input.

    Only the exact ``source=mock`` fixture schema is supported. The compact
    JSON-array live identity preserves both the platform and the raw video ID
    without delimiter collisions; its complete encoded form must fit the
    queue's 128-character identifier limit. Timestamps require a timezone and
    retain their original representation. The input record is never mutated.
    """
    if not isinstance(sessionid, str) or not sessionid.strip():
        raise ValueError("sessionid must be a nonempty string")
    sessionid = sessionid.strip()
    if len(sessionid) > MAX_IDENTIFIER_LENGTH:
        raise ValueError("sessionid must be at most 128 characters")
    if not isinstance(event, dict) or set(event) != FIXTURE_FIELDS:
        raise ValueError("event must contain only the six documented fixture fields")
    if any(not isinstance(event[field], str) for field in FIXTURE_FIELDS):
        raise ValueError("fixture fields must be strings")
    if any(not event[field].strip() for field in FIXTURE_FIELDS):
        raise ValueError("fixture fields must not be empty")
    if event["source"] != "mock":
        raise ValueError("fixture source must be mock; live collectors are unsupported")
    if event["platform"] not in FIXTURE_PLATFORMS:
        raise ValueError("unsupported fixture platform")
    if len(event["comment_id"]) > MAX_IDENTIFIER_LENGTH:
        raise ValueError("comment_id must be at most 128 characters")
    if len(event["message"]) > MAX_COMMENT_LENGTH:
        raise ValueError("message must contain 1-500 characters")

    live_id = json.dumps(
        [event["platform"], event["live_video_id"]],
        ensure_ascii=False, separators=(",", ":"),
    )
    if len(live_id) > MAX_IDENTIFIER_LENGTH:
        raise ValueError("encoded live_id must be at most 128 characters")

    created_at = event["created_at"]
    if len(created_at) > MAX_TIMESTAMP_LENGTH:
        raise ValueError("created_at must be at most 64 characters")
    try:
        if not re.match(r"^\d{4}-\d{2}-\d{2}T", created_at):
            raise ValueError
        parsed_time = datetime.fromisoformat(
            created_at[:-1] + "+00:00" if created_at.endswith("Z") else created_at
        )
        if parsed_time.tzinfo is None or parsed_time.utcoffset() is None:
            raise ValueError
    except ValueError as exc:
        raise ValueError("created_at must be an ISO-8601 datetime with timezone") from exc

    return {
        "sessionid": sessionid,
        "source": "simulated",
        "live_id": live_id,
        "comment_id": event["comment_id"],
        "text": event["message"],
        "created_at": created_at,
    }
