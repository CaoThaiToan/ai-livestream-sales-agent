#!/usr/bin/env python3
"""Measure a controlled loopback WebRTC comment run against a real running app.

This diagnostic invokes the configured external agent/TTS once per unique
comment. It never retries a failed case and stops the run on the first failure.
Only counters and lifecycle metadata are saved, never audio/video or secrets.
It does not establish browser audibility, a second-device demo, or social input.
"""

from __future__ import annotations

import argparse
import asyncio
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
import time

import aiohttp
import aiortc
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server.comment_events import normalize_fixture_event


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def load_demo_payloads(sessionid):
    """Select ten unique acceptance cases and one original fixture duplicate."""
    fixture = json.loads((ROOT / "tests/fixtures/comments_week7_10.json").read_text(encoding="utf-8"))
    if not isinstance(fixture, list) or len(fixture) != 10:
        raise ValueError("the controlled acceptance fixture must contain ten events")
    payloads = [normalize_fixture_event(event, sessionid) for event in fixture]
    identities = {(item["source"], item["live_id"], item["comment_id"]) for item in payloads}
    if len(identities) != 10:
        raise ValueError("the controlled acceptance fixture must contain ten unique identities")
    original = json.loads((ROOT / "data/mock_comments.json").read_text(encoding="utf-8"))
    duplicate = normalize_fixture_event(original[-1], sessionid)
    if (duplicate["source"], duplicate["live_id"], duplicate["comment_id"]) not in identities:
        raise ValueError("the original duplicate must match a selected acceptance case")
    return [*payloads, duplicate]


async def run(args):
    started = time.monotonic()
    report = {
        "probe": "headless_loopback_webrtc_comment_runtime",
        "started_at": utc_now(),
        "base_url": args.base_url,
        "intended_duration_seconds": args.duration,
        "intended_case_count": 10,
        "intended_unique_case_count": 10,
        "intended_raw_submission_count": 11,
        "case_fixture": "tests/fixtures/comments_week7_10.json",
        "duplicate_fixture": "data/mock_comments.json: final original event",
        "configured_interval_seconds": args.duration / 10,
        "source": "controlled simulated comments, including original Quynh fixture IDs",
        "versions": {"python": sys.version.split()[0], "aiortc": aiortc.__version__, "aiohttp": aiohttp.__version__},
        "limits": {
            "human_heard_audio": False,
            "browser_playback_verified": False,
            "second_device_verified": False,
            "social_collector_connected": False,
            "live_queue_overload_stress_performed": False,
            "media_saved": False,
        },
        "connection_states": [], "invalid_bounds_probes": [], "cases": [],
        "media": {
            "audio_frames": 0, "audio_sample_values": 0, "audio_nonzero_sample_values": 0,
            "audio_frames_peak_above_128": 0, "audio_peak_abs": 0,
            "video_frames": 0, "video_nonzero_frames": 0,
        },
        "outcome": "running",
    }
    metrics = report["media"]
    pc = RTCPeerConnection(configuration=RTCConfiguration(iceServers=[]))
    consumers = []

    def save():
        report["elapsed_seconds"] = round(time.monotonic() - started, 3)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    async def consume(track):
        try:
            while True:
                frame = await track.recv()
                if track.kind == "audio":
                    values = frame.to_ndarray().astype(np.int32)
                    peak = int(np.abs(values).max(initial=0))
                    metrics["audio_frames"] += 1
                    metrics["audio_sample_values"] += int(values.size)
                    metrics["audio_nonzero_sample_values"] += int(np.count_nonzero(values))
                    metrics["audio_frames_peak_above_128"] += int(peak > 128)
                    metrics["audio_peak_abs"] = max(metrics["audio_peak_abs"], peak)
                    metrics["audio_sample_rate"] = frame.sample_rate
                else:
                    values = frame.to_ndarray(format="rgb24")
                    metrics["video_frames"] += 1
                    metrics["video_nonzero_frames"] += int(bool(values.any()))
                    metrics["video_width"], metrics["video_height"] = frame.width, frame.height
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            report.setdefault("media_stream_end_types", []).append({"kind": track.kind, "type": type(exc).__name__})

    @pc.on("track")
    def on_track(track):
        consumers.append(asyncio.create_task(consume(track)))

    @pc.on("connectionstatechange")
    def on_state():
        report["connection_states"].append({"state": pc.connectionState, "elapsed_seconds": round(time.monotonic() - started, 3)})

    timeout = aiohttp.ClientTimeout(total=65)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as client:
            async def post(payload=None, raw=None):
                options = {"json": payload} if raw is None else {"data": raw, "headers": {"Content-Type": "application/json"}}
                async with client.post(args.base_url + "/api/comments", **options) as response:
                    return response.status, await response.json()

            pc.addTransceiver("audio", direction="recvonly")
            pc.addTransceiver("video", direction="recvonly")
            await pc.setLocalDescription(await pc.createOffer())
            async with client.post(args.base_url + "/offer", json={"sdp": pc.localDescription.sdp, "type": pc.localDescription.type}) as response:
                answer = await response.json()
                report["offer_http_status"] = response.status
            if not isinstance(answer.get("sessionid"), str):
                report["outcome"] = "offer_failed"
                return report
            sessionid = answer["sessionid"]
            report["sessionid"] = sessionid
            await pc.setRemoteDescription(RTCSessionDescription(sdp=answer["sdp"], type=answer["type"]))
            connect_deadline = time.monotonic() + 45
            while not (metrics["audio_frames"] > 0 and metrics["video_frames"] > 0):
                if time.monotonic() > connect_deadline or pc.connectionState in {"closed", "failed"}:
                    report["outcome"] = "initial_media_failed"
                    return report
                await asyncio.sleep(0.1)
            report["initial_media_ready_at"] = utc_now()

            canonical = load_demo_payloads(sessionid)
            baseline_payload = canonical[0]
            probes = [
                ("text_501_rejected", {**baseline_payload, "text": "x" * 501}, None, 400),
                ("naive_timestamp_rejected", {**baseline_payload, "created_at": "2026-12-01T09:00:00"}, None, 400),
                ("comment_id_129_rejected", {**baseline_payload, "comment_id": "x" * 129}, None, 400),
                ("unexpected_field_rejected", {**baseline_payload, "extra": "no"}, None, 400),
                ("unsupported_live_source_rejected", {**baseline_payload, "source": "facebook"}, None, 400),
                ("body_8193_rejected", None, b"x" * 8193, 413),
                ("text_500_passes_validation_unknown_session", {**baseline_payload, "sessionid": "probe-nonexistent-session", "text": "x" * 500}, None, 404),
                ("identifier_128_passes_validation_unknown_session", {**baseline_payload, "sessionid": "probe-nonexistent-session", "comment_id": "x" * 128}, None, 404),
            ]
            for name, payload, raw, expected in probes:
                status, _ = await post(payload=payload, raw=raw)
                report["invalid_bounds_probes"].append({"case": name, "http_status": status, "expected_http_status": expected, "passed": status == expected})
            if not all(item["passed"] for item in report["invalid_bounds_probes"]):
                report["outcome"] = "invalid_bounds_probe_failed"
                return report

            demo_started = time.monotonic()
            report["demo_started_at"] = utc_now()
            seen = {}
            for index, payload in enumerate(canonical):
                # The separate duplicate follows case ten without consuming an
                # eleventh minute or triggering another agent/TTS answer.
                target = demo_started + min(index, 9) * args.duration / 10
                while time.monotonic() < target:
                    await asyncio.sleep(min(1, target - time.monotonic()))
                before = dict(metrics)
                case = {"index": index + 1, "comment_id": payload["comment_id"], "live_id": payload["live_id"],
                        "source": payload["source"], "text_length": len(payload["text"]), "submitted_at": utc_now(),
                        "demo_offset_seconds": round(time.monotonic() - demo_started, 3), "status_history": []}
                report["cases"].append(case)
                case_started = time.monotonic()
                status, body = await post(payload=payload)
                data = body.get("data", {})
                case["http_status"] = status
                case["submit_status"] = data.get("status")
                case["request_id"] = data.get("request_id")
                key = (payload["source"], payload["live_id"], payload["comment_id"])
                expected = "duplicate" if key in seen else "accepted"
                case["expected_submit_status"] = expected
                if case["submit_status"] != expected or status != (200 if expected == "duplicate" else 202):
                    case["outcome"] = "submit_failed"
                elif expected == "duplicate" and case["request_id"] != seen[key]:
                    case["outcome"] = "duplicate_identity_failed"
                else:
                    seen[key] = case["request_id"]
                    deadline = time.monotonic() + 125
                    while True:
                        async with client.get(args.base_url + "/api/comments/" + case["request_id"], params={"sessionid": sessionid}) as response:
                            status_body = await response.json()
                            status_data = status_body.get("data", {})
                        lifecycle = status_data.get("status", "missing")
                        if not case["status_history"] or case["status_history"][-1]["status"] != lifecycle:
                            case["status_history"].append({"status": lifecycle, "seconds_after_submit": round(time.monotonic() - case_started, 3)})
                        if lifecycle in {"completed", "failed", "cancelled", "missing"}:
                            case["terminal_status"] = lifecycle
                            if status_data.get("error"):
                                case["error"] = status_data["error"]
                            break
                        if time.monotonic() >= deadline:
                            case["terminal_status"] = "probe_poll_timeout"
                            break
                        await asyncio.sleep(0.4)
                    await asyncio.sleep(0.5)
                    case["received_media_delta"] = {name: metrics[name] - before[name] for name in (
                        "audio_frames", "audio_nonzero_sample_values", "audio_frames_peak_above_128", "video_frames", "video_nonzero_frames"
                    )}
                    case["elapsed_seconds"] = round(time.monotonic() - case_started, 3)
                    speech_received = (case["received_media_delta"]["audio_frames_peak_above_128"] > 0 and
                                       case["received_media_delta"]["video_nonzero_frames"] > 0)
                    case["outcome"] = "passed" if (case["terminal_status"] == "completed" and (expected == "duplicate" or speech_received)) else "failed"
                save()
                print(json.dumps({"event": "runtime_case", "index": index + 1, "outcome": case["outcome"],
                                  "submit_status": case["submit_status"], "terminal_status": case.get("terminal_status"),
                                  "request_id": case["request_id"], "media_delta": case.get("received_media_delta")}), flush=True)
                if case["outcome"] != "passed":
                    report["outcome"] = "stopped_on_first_case_failure"
                    return report
            while time.monotonic() < demo_started + args.duration:
                await asyncio.sleep(min(1, demo_started + args.duration - time.monotonic()))
            report["demo_elapsed_seconds"] = round(time.monotonic() - demo_started, 3)
            report["unique_accepted_request_count"] = len(seen)
            report["outcome"] = "passed"
    except Exception as exc:
        report["outcome"] = "probe_exception"
        report["exception_type"] = type(exc).__name__
    finally:
        for task in consumers:
            task.cancel()
        await asyncio.gather(*consumers, return_exceptions=True)
        await pc.close()
        report["finished_at"] = utc_now()
        save()
        print(json.dumps({"event": "runtime_probe_finished", "outcome": report["outcome"],
                          "elapsed_seconds": report["elapsed_seconds"], "output": str(args.output)}), flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:8011", choices=["http://127.0.0.1:8011"])
    parser.add_argument("--duration", type=float, default=600)
    parser.add_argument("--output", type=Path, default=ROOT / "reports/week7/runtime-probe.json")
    parser.add_argument("--dry-run", action="store_true", help="validate fixture selection without network or output writes")
    args = parser.parse_args()
    if not math.isfinite(args.duration) or args.duration < 600:
        parser.error("the controlled demo requires at least 600 seconds")
    try:
        selected = load_demo_payloads("dry-run-session")
    except (OSError, ValueError, IndexError) as exc:
        parser.error(str(exc))
    if args.dry_run:
        print(json.dumps({"dry_run": True, "unique_case_count": 10, "raw_submission_count": len(selected),
                          "fixture": "tests/fixtures/comments_week7_10.json", "duplicate_comment_id": selected[-1]["comment_id"],
                          "selected_comment_ids": [item["comment_id"] for item in selected]}, ensure_ascii=False, indent=2))
        return 0
    if args.output.exists():
        parser.error("output already exists; choose a new report path to preserve prior evidence")
    report = asyncio.run(run(args))
    return 0 if report["outcome"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
