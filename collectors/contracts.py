"""Private capture contract, separate from the six-field submission API."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CaptureEvent:
    capture_id: str
    platform: str
    native_live_id: str
    native_comment_id: str
    raw_text: str
    received_at: str
    platform_created_at: str | None
    collector_version: str
    timestamp_basis: str = "received_at"
    platform_timestamp_raw: int | None = None
