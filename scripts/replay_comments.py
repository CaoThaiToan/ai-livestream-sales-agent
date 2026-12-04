#!/usr/bin/env python3
"""Replay mock or canonical simulated/replay fixtures through POST /api/comments.

An active avatar session is required for a real replay. Dry runs validate the
entire fixture without opening a connection. Replay preserves each original
comment ID (including duplicates), never retries, and stops on the first
failure. The result report contains only identities and response metadata.
"""

from __future__ import annotations

import argparse
import http.client
import json
import math
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from server.comment_events import (
    FIXTURE_FIELDS, MAX_IDENTIFIER_LENGTH, normalize_fixture_event, normalize_replay_event,
)


DEFAULT_INPUT = PROJECT_ROOT / "data/mock_comments.json"
RESPONSE_LIMIT = 65536
SUCCESS_STATUSES = frozenset({"accepted", "duplicate"})
API_STATUSES = SUCCESS_STATUSES | {"invalid", "full", "busy", "unavailable", "unsupported", "paused"}


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the optional bearer credential to another location.
        return None


def _base_url(value: str) -> str:
    try:
        if any(char.isspace() or ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError
        parsed = urllib.parse.urlsplit(value)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or "?" in value or "#" in value):
            raise ValueError
        parsed.port  # Force validation of malformed or out-of-range ports.
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            "base URL must be http(s) without credentials, query, or fragment"
        ) from exc
    return value.rstrip("/")


def _interval(value: str) -> float:
    try:
        interval = float(value)
        if not math.isfinite(interval) or interval < 0:
            raise ValueError
    except ValueError as exc:
        raise argparse.ArgumentTypeError("interval must be finite and nonnegative") from exc
    return interval


def _session_id(value: str) -> str:
    value = value.strip()
    if not value or len(value) > MAX_IDENTIFIER_LENGTH:
        raise argparse.ArgumentTypeError("session ID must contain 1-128 characters")
    return value


def _token_env_name(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise argparse.ArgumentTypeError("token-env must name an environment variable")
    return value


def _load_fixture(path: Path, sessionid: str) -> list[dict[str, str]]:
    try:
        events = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise ValueError("unable to read input as UTF-8 JSON") from exc
    if not isinstance(events, list) or not events:
        raise ValueError("input must be a nonempty JSON array of fixture events")
    payloads = []
    for index, event in enumerate(events, start=1):
        try:
            normalizer = (normalize_fixture_event
                          if isinstance(event, dict) and set(event) == FIXTURE_FIELDS
                          else normalize_replay_event)
            payloads.append(normalizer(event, sessionid))
        except ValueError as exc:
            raise ValueError(f"event {index}: {exc}") from exc
    return payloads


def _response_metadata(response: Any, http_status: int) -> tuple[str, str | None]:
    try:
        raw = response.read(RESPONSE_LIMIT + 1)
        if len(raw) > RESPONSE_LIMIT:
            raise ValueError
        body = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, ValueError, http.client.HTTPException):
        return "invalid_response", None
    if not isinstance(body, dict):
        return "invalid_response", None
    data = body.get("data")
    if not isinstance(data, dict):
        return ("http_error" if http_status >= 300 else "invalid_response"), None
    status = data.get("status")
    if not isinstance(status, str) or status not in API_STATUSES:
        return "invalid_response", None
    request_id = data.get("request_id")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 128:
        request_id = None
    if status in SUCCESS_STATUSES and request_id is None:
        return "invalid_response", None
    return status, request_id


def _post_event(opener: Any, url: str, payload: dict[str, str], token: str) -> dict[str, Any]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST",
    )
    result = {
        "comment_id": payload["comment_id"], "live_id": payload["live_id"],
        "http_status": None, "status": "transport_error", "request_id": None,
    }
    try:
        with opener.open(request, timeout=10) as response:
            result["http_status"] = response.status
            result["status"], result["request_id"] = _response_metadata(response, response.status)
    except urllib.error.HTTPError as exc:
        with exc:
            result["http_status"] = exc.code
            result["status"], result["request_id"] = _response_metadata(exc, exc.code)
    except (OSError, ValueError, http.client.HTTPException):
        # Error strings and raw response bodies can contain credentials.
        pass
    return result


def _redact(value: Any, token: str) -> Any:
    if not token:
        return value
    if isinstance(value, str):
        return value.replace(token, "[REDACTED]")
    if isinstance(value, dict):
        return {key: _redact(item, token) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact(item, token) for item in value]
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", type=_base_url, default="http://127.0.0.1:8010")
    parser.add_argument("--session-id", type=_session_id, required=True)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT,
                        help="fixture JSON (default: project data/mock_comments.json)")
    parser.add_argument("--interval", type=_interval, default=0,
                        help="seconds between sends; finite and nonnegative (default: 0)")
    parser.add_argument("--dry-run", action="store_true", help="validate and report without network")
    parser.add_argument("--output", type=Path, help="also write the JSON result report to this file")
    parser.add_argument("--token-env", type=_token_env_name, default="COMMENT_API_TOKEN",
                        help="optional bearer-token environment variable (default: COMMENT_API_TOKEN)")
    args = parser.parse_args(argv)
    token = os.environ.get(args.token_env, "")
    if token and any(ord(char) < 33 or ord(char) > 126 for char in token):
        parser.error("bearer token must contain printable ASCII without whitespace")
    if args.output and args.output.resolve() == args.input.resolve():
        parser.error("output must differ from the input fixture")
    try:
        payloads = _load_fixture(args.input, args.session_id)
    except ValueError as exc:
        parser.error(str(exc))

    report = {
        "dry_run": args.dry_run, "sessionid": args.session_id,
        "input_count": len(payloads), "success": True, "results": [],
    }
    opener = None if args.dry_run else urllib.request.build_opener(_NoRedirects())
    for index, payload in enumerate(payloads):
        if args.dry_run:
            result = {"comment_id": payload["comment_id"], "live_id": payload["live_id"],
                      "http_status": None, "status": "dry_run", "request_id": None}
        else:
            result = _post_event(opener, args.base_url + "/api/comments", payload, token)
        report["results"].append(result)
        if not args.dry_run and not (
                result["http_status"] is not None and 200 <= result["http_status"] < 300
                and result["status"] in SUCCESS_STATUSES):
            report["success"] = False
            break
        if not args.dry_run and args.interval and index < len(payloads) - 1:
            time.sleep(args.interval)

    rendered = json.dumps(_redact(report, token), ensure_ascii=False, indent=2) + "\n"
    if args.output:
        try:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(rendered, encoding="utf-8")
        except (OSError, ValueError):
            print(rendered, end="")
            print("unable to write output report", file=sys.stderr)
            return 1
    print(rendered, end="")
    return 0 if report["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
