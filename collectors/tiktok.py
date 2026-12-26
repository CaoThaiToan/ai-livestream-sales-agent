"""Bounded, receive-only TikTok boundary. No application/media dependencies.

Native mapping is for TikTokLive 7.0.1 / TikTokLiveProto 0.2.2 only. Its
v7.0.1 comments example treats CommonMessageData.create_time as epoch ms.
This proves the API shape, not accessibility or accuracy of a live room.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
from urllib.parse import urlsplit
from uuid import uuid4

from collectors.contracts import CaptureEvent


COLLECTOR_VERSION = "tiktok-capture/1;TikTokLive/7.0.1"


def parse_target(target: str) -> str:
    """Extract an allowlisted handle; never fetch a user-supplied URL."""
    if not isinstance(target, str) or len(target) > 200 or target != target.strip():
        raise ValueError("invalid_target")
    if target.startswith("https://"):
        parts = urlsplit(target)
        if parts.netloc != "www.tiktok.com" or parts.query or parts.fragment:
            raise ValueError("invalid_target")
        match = re.fullmatch(r"/@([^/]+)/live/?", parts.path)
        if not match:
            raise ValueError("invalid_target")
        target = match[1]
    elif target.startswith("@"):
        target = target[1:]
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.]{0,23}", target) or target.endswith("."):
        raise ValueError("invalid_target")
    return target


@dataclass(frozen=True)
class ProviderEvent:
    kind: str
    native_live_id: str = ""
    native_comment_id: str = ""
    raw_text: str = ""
    platform_created_at: str | None = None
    platform_timestamp_raw: int | None = None


class ProviderUnavailable(Exception):
    """An allowlisted condition code, never free-form upstream diagnostics."""


class CaptureFull(Exception):
    pass


class BoundedCapture:
    """Create a private new directory; append segments without rotation/deletion.

    At most five 10-MiB segments by default. Limits may only be reduced.
    Records are encoded before writing, so one record cannot exceed a segment.
    """

    def __init__(self, directory: Path, *, max_files: int = 5, max_bytes: int = 10 * 1024 * 1024):
        if not 1 <= max_files <= 5 or not 1 <= max_bytes <= 10 * 1024 * 1024:
            raise ValueError("invalid_capture_limits")
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700)  # existing/symlink directories fail closed
        self.max_files, self.max_bytes = max_files, max_bytes
        self._file = None
        self._index, self._size = 0, 0

    def append(self, record: dict) -> None:
        encoded = (json.dumps(record, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
        if len(encoded) > self.max_bytes:
            raise CaptureFull("record_too_large")
        if self._file is None or self._size + len(encoded) > self.max_bytes:
            if self._index >= self.max_files:
                raise CaptureFull("capture_full")
            if self._file is not None:
                self._file.close()
            self._index += 1
            path = self.directory / f"capture-{self._index:03d}.jsonl"
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_APPEND, 0o600)
            self._file = os.fdopen(fd, "ab", buffering=0)
            self._size = 0
        self._file.write(encoded)
        self._size += len(encoded)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        if self._file is not None:
            self._file.close()


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def native_comment(event) -> ProviderEvent:
    """Project only identity/text/time from the installed native event schema."""
    common = event.common
    if common is None:
        return ProviderEvent(kind="comment", raw_text=event.content)
    created_at = None
    raw_time = common.create_time if common.create_time > 0 else None
    if raw_time is not None:
        try:
            created_at = datetime.fromtimestamp(raw_time / 1000, timezone.utc).isoformat()
        except (ValueError, OverflowError, OSError):
            pass  # retain raw provider time, use received_at explicitly
    return ProviderEvent(
        kind="comment", native_live_id=str(common.room_id) if common.room_id > 0 else "",
        native_comment_id=str(common.msg_id) if common.msg_id > 0 else "",
        raw_text=event.content, platform_created_at=created_at, platform_timestamp_raw=raw_time,
    )


class TikTokProvider:
    """Lazy third-party import; listener errors are surfaced to the probe.

    No reconnect loop, credentials, HTTP POST to our app, or arbitrary URL fetch.
    Upstream still uses its own TikTok/signing endpoints to establish the socket.
    """
    version = COLLECTOR_VERSION

    def __init__(self, target: str):
        target = parse_target(target)
        if importlib.metadata.version("TikTokLive") != "7.0.1":
            raise ProviderUnavailable("version_mismatch")
        from TikTokLive import TikTokLiveClient
        self.client = TikTokLiveClient(unique_id=target, web_kwargs={"httpx_kwargs": {"timeout": 15.0, "follow_redirects": False, "trust_env": False}})
        # Do not print upstream diagnostics (they can include HTTP payloads).
        self.client.logger.disabled = True
        self._active = False

    async def listen(self, emit):
        from httpx import NetworkError, TimeoutException
        from TikTokLive.events import CommentEvent, ConnectEvent, DisconnectEvent
        from TikTokLive.client.errors import UserOfflineError, UserNotFoundError
        failure = asyncio.get_running_loop().create_future()
        self._active = True

        def send(event):
            if self._active and not failure.done():
                try:
                    emit(event)
                except Exception as exc:
                    failure.set_result(exc)

        def on_comment(event):
            try:
                send(native_comment(event))
            except Exception:
                # Never serialize an unexpected object, its user profile, or exception.
                send(ProviderEvent(kind="comment"))

        self.client.add_listener(CommentEvent, on_comment)
        self.client.add_listener(ConnectEvent, lambda event: send(
            ProviderEvent(kind="connected", native_live_id=str(event.room_id))))
        self.client.add_listener(DisconnectEvent, lambda event: send(
            ProviderEvent(kind="disconnected", native_live_id=str(self.client.room_id or ""))))
        async def connect():
            # v7.0.1 connect()/close() call synchronous _clean_tasks(), which
            # attempts run_until_complete on this running event loop. Use the
            # documented async start/disconnect + web.close API instead.
            socket = await self.client.start(
                process_connect_events=False, fetch_room_info=False, fetch_gift_info=False)
            await socket

        connection = asyncio.create_task(connect())
        try:
            done, _ = await asyncio.wait((connection, failure), return_when=asyncio.FIRST_COMPLETED)
            if failure in done:
                raise failure.result()
            await connection
        except UserOfflineError:
            raise ProviderUnavailable("not_live") from None
        except UserNotFoundError:
            raise ProviderUnavailable("target_not_found") from None
        except (NetworkError, TimeoutException):
            raise ConnectionError("network_error") from None
        finally:
            self._active = False
            connection.cancel()
            await asyncio.gather(connection, return_exceptions=True)
            failure.cancel()

    async def close(self):
        self._active = False
        try:
            await self.client.disconnect(close_client=False)
        except asyncio.CancelledError:
            # disconnect awaits its socket task, which may already be cancelled.
            # Distinguish that result from cancellation of our cleanup deadline.
            if asyncio.current_task().cancelling():
                raise
        finally:
            await self.client.web.close()


async def run_probe(target: str, duration: float, output_dir: Path, *, provider=None) -> dict:
    """Run one bounded observation; human source comparison remains mandatory."""
    handle = parse_target(target)
    if not isinstance(duration, (int, float)) or not math.isfinite(duration) or not 0 < duration <= 3600:
        raise ValueError("invalid_duration")
    report = {"status": "ended", "comment_count": 0, "rejected_count": 0,
              "acceptance": "not_verified", "collector_version": COLLECTOR_VERSION,
              "started_at": _utcnow(), "duration_limit_seconds": duration}
    with BoundedCapture(output_dir) as capture:
        accepting = True

        def emit(event):
            if not accepting:
                return
            now = _utcnow()
            if event.kind == "comment":
                if not (isinstance(event.native_live_id, str) and event.native_live_id.strip()
                        and isinstance(event.native_comment_id, str) and event.native_comment_id.strip()
                        and isinstance(event.raw_text, str) and event.raw_text.strip()):
                    report["rejected_count"] += 1
                    capture.append({"type": "rejected", "status": "invalid_comment", "received_at": now})
                    return
                captured = CaptureEvent(
                    capture_id=str(uuid4()), platform="tiktok", native_live_id=event.native_live_id,
                    native_comment_id=event.native_comment_id, raw_text=event.raw_text,
                    received_at=now, platform_created_at=event.platform_created_at,
                    collector_version=provider.version,
                    timestamp_basis="platform_created_at" if event.platform_created_at else "received_at",
                    platform_timestamp_raw=event.platform_timestamp_raw)
                capture.append({"type": "comment", **asdict(captured)})
                report["comment_count"] += 1
            elif event.kind in ("connected", "disconnected"):
                capture.append({"type": event.kind, "native_live_id": event.native_live_id, "received_at": now})
                if event.kind == "disconnected":
                    report["status"] = "disconnected"

        def condition(status):
            report["status"] = status
            try:
                capture.append({"type": "condition", "status": status, "received_at": _utcnow()})
            except (CaptureFull, OSError):
                pass  # final report is a separate small fixed record; old segments stay intact

        try:
            if provider is None:
                provider = TikTokProvider(handle)
            # asyncio.timeout catches cancellation even when upstream connect() swallows it.
            async with asyncio.timeout(duration):
                await provider.listen(emit)
        except TimeoutError:
            condition("timeout")
        except ProviderUnavailable as exc:
            code = str(exc)
            condition(code if code in {"not_live", "target_not_found", "version_mismatch"} else "provider_error")
        except CaptureFull:
            condition("capture_full")
        except OSError:
            condition("storage_error")
        except asyncio.CancelledError:
            condition("cancelled")
            raise
        except Exception:
            condition("provider_error")
        finally:
            accepting = False
            if provider is not None:
                try:
                    # A separate task distinguishes a cancelled socket result
                    # from the caller's already-pending cancellation state.
                    await asyncio.wait_for(asyncio.create_task(provider.close()), timeout=2)
                except Exception:
                    report["cleanup_status"] = "failed"
            report["finished_at"] = _utcnow()
            path = Path(output_dir) / "report.json"
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(report, stream, ensure_ascii=False, allow_nan=False)
                stream.write("\n")
    return report
