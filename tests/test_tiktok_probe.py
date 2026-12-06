"""Capture-only contract tests; fake events are never live acceptance evidence."""
import asyncio
import json
import math
import importlib.util
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import unittest

from collectors.tiktok import (
    BoundedCapture, CaptureFull, ProviderEvent, ProviderUnavailable,
    parse_target, run_probe, native_comment, TikTokProvider,
)


class FakeProvider:
    version = "fake-test"

    def __init__(self, events=(), error=None, stall=False):
        self.events, self.error, self.stall = events, error, stall
        self.closed = False

    async def listen(self, emit):
        for event in self.events:
            emit(event)
        if self.error:
            raise self.error
        if self.stall:
            await asyncio.Event().wait()

    async def close(self):
        self.closed = True


def comment(**kwargs):
    return ProviderEvent(kind="comment", native_live_id="726001", native_comment_id="99001",
                         raw_text="Không lấy đen, mẫu 299k còn không?", **kwargs)


class TikTokProbeTests(unittest.IsolatedAsyncioTestCase):
    def test_valid_target_is_only_a_handle_or_exact_tiktok_live_url(self):
        for value in ("@shop_vn.1", "shop_vn.1", "https://www.tiktok.com/@shop_vn.1/live",
                      "https://www.tiktok.com/@shop_vn.1/live/"):
            self.assertEqual(parse_target(value), "shop_vn.1")

    def test_untrusted_target_never_becomes_a_url_fetch(self):
        for value in ("", " ", "@", "https://evil.test/@shop/live", "http://www.tiktok.com/@shop/live",
                      "https://www.tiktok.com.evil.test/@shop/live", "https://user@www.tiktok.com/@shop/live",
                      "https://www.tiktok.com:443/@shop/live", "https://127.0.0.1/@shop/live",
                      "https://www.tiktok.com/@shop/live?token=secret", "@shop\n", "a" * 25):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_target(value)

    async def probe(self, provider, duration=.05):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        directory = Path(temporary.name) / "run"
        report = await run_probe("@shop", duration, directory, provider=provider)
        rows = [json.loads(line) for path in sorted(directory.glob("capture-*.jsonl"))
                for line in path.read_text().splitlines()]
        return report, rows, directory

    async def test_comment_preserves_native_identity_raw_text_and_missing_time(self):
        report, rows, directory = await self.probe(FakeProvider([
            ProviderEvent(kind="connected", native_live_id="726001"), comment()]))
        row = next(row for row in rows if row["type"] == "comment")
        self.assertEqual(row["native_comment_id"], "99001")
        self.assertEqual(row["native_live_id"], "726001")
        self.assertEqual(row["raw_text"], "Không lấy đen, mẫu 299k còn không?")
        self.assertIsNone(row["platform_created_at"])
        self.assertEqual(row["timestamp_basis"], "received_at")
        self.assertEqual(report["comment_count"], 1)
        self.assertEqual(report["acceptance"], "not_verified")
        self.assertEqual(json.loads((directory / "report.json").read_text()), report)
        self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(next(directory.glob('capture-*')).stat().st_mode), 0o600)
        self.assertFalse({"user", "nickname", "cookie", "token"} & row.keys())

    async def test_provider_time_retained_with_explicit_basis(self):
        _, rows, _ = await self.probe(FakeProvider([comment(platform_created_at="2026-12-06T00:00:00+00:00")]))
        self.assertEqual(rows[0]["platform_created_at"], "2026-12-06T00:00:00+00:00")
        self.assertEqual(rows[0]["timestamp_basis"], "platform_created_at")

    async def test_not_live_failure_is_retained_without_provider_error_text(self):
        provider = FakeProvider(error=ProviderUnavailable("not_live"))
        report, rows, _ = await self.probe(provider)
        self.assertEqual(report["status"], "not_live")
        self.assertEqual(report["comment_count"], 0)
        self.assertEqual(rows[-1]["status"], "not_live")
        self.assertTrue(provider.closed)

    async def test_disconnect_is_not_success_or_a_comment(self):
        report, rows, _ = await self.probe(FakeProvider([
            ProviderEvent(kind="connected", native_live_id="726001"),
            ProviderEvent(kind="disconnected", native_live_id="726001")]))
        self.assertEqual(report["status"], "disconnected")
        self.assertEqual(report["comment_count"], 0)
        self.assertEqual([r["type"] for r in rows], ["connected", "disconnected"])

    async def test_noncomment_cannot_create_comment_or_agent_activity(self):
        report, rows, _ = await self.probe(FakeProvider([
            ProviderEvent(kind="gift", raw_text="not a comment"), ProviderEvent(kind="like")]))
        self.assertEqual(report["comment_count"], 0)
        self.assertEqual(rows, [])

    async def test_missing_native_id_is_rejected_not_invented(self):
        provider = FakeProvider([ProviderEvent(kind="comment", native_live_id="726001", raw_text="hello")])
        report, rows, _ = await self.probe(provider)
        self.assertEqual(report["comment_count"], 0)
        self.assertEqual(report["rejected_count"], 1)
        self.assertEqual(rows[0]["status"], "invalid_comment")

    async def test_probe_timeout_bounds_listener_and_closes_provider(self):
        provider = FakeProvider(stall=True)
        start = time.monotonic()
        report, rows, _ = await self.probe(provider, .02)
        self.assertLess(time.monotonic() - start, 1)
        self.assertEqual(report["status"], "timeout")
        self.assertEqual(rows[-1]["status"], "timeout")
        self.assertTrue(provider.closed)

    async def test_provider_exception_is_fixed_code_no_secret_in_files(self):
        report, rows, _ = await self.probe(FakeProvider(error=RuntimeError("cookie=secret")))
        self.assertEqual(report["status"], "provider_error")
        self.assertNotIn("secret", json.dumps([report, rows]))

    async def test_invalid_duration_or_target_creates_no_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "run"
            for duration in (0, -1, math.inf, math.nan, 3601):
                with self.assertRaises(ValueError):
                    await run_probe("shop", duration, output, provider=FakeProvider())
            with self.assertRaises(ValueError):
                await run_probe("https://evil.test/", .1, output, provider=FakeProvider())
            self.assertFalse(output.exists())

    async def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "report.json").write_text("prior evidence")
            with self.assertRaises(FileExistsError):
                await run_probe("shop", .1, directory, provider=FakeProvider())
            self.assertEqual((directory / "report.json").read_text(), "prior evidence")

    def test_append_only_segments_stop_at_capacity_preserving_earlier_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "run"
            capture = BoundedCapture(directory, max_files=2, max_bytes=25)
            with capture:
                capture.append({"text": "first"})
                first = (directory / "capture-001.jsonl").read_bytes()
                capture.append({"text": "second"})
                with self.assertRaises(CaptureFull):
                    capture.append({"text": "third"})
            self.assertEqual((directory / "capture-001.jsonl").read_bytes(), first)
            self.assertEqual(len(list(directory.glob("capture-*"))), 2)
            self.assertTrue(all(p.stat().st_size <= 25 for p in directory.glob("capture-*")))

    def test_oversized_record_is_rejected_before_partial_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            with BoundedCapture(Path(temporary) / "run", max_bytes=20) as capture:
                with self.assertRaises(CaptureFull):
                    capture.append({"text": "x" * 100})
            self.assertEqual(list((Path(temporary) / "run").glob("capture-*")), [])

    def test_native_projection_uses_verified_common_ids_content_and_ms_time(self):
        # Actual v7.0.1 shape; no viewer/profile object is needed or persisted.
        event = SimpleNamespace(common=SimpleNamespace(msg_id=99001, room_id=726001,
                                                       create_time=1704067200000),
                                content="Khong lay den", user=object())
        projected = native_comment(event)
        self.assertEqual(projected.native_comment_id, "99001")
        self.assertEqual(projected.native_live_id, "726001")
        self.assertEqual(projected.raw_text, "Khong lay den")
        self.assertEqual(projected.platform_created_at, "2024-01-01T00:00:00+00:00")
        self.assertEqual(projected.platform_timestamp_raw, 1704067200000)

    def test_absent_common_data_never_fabricates_identity_or_provider_time(self):
        projected = native_comment(SimpleNamespace(common=None, content="hello"))
        self.assertEqual(projected.native_comment_id, "")
        self.assertIsNone(projected.platform_created_at)

    async def test_cleanup_timeout_retains_report_and_finishes(self):
        class StuckClose(FakeProvider):
            async def close(self):
                await asyncio.Event().wait()
        start = time.monotonic()
        report, _, _ = await self.probe(StuckClose())
        self.assertLess(time.monotonic() - start, 3)
        self.assertEqual(report["cleanup_status"], "failed")

    async def test_cancellation_persists_condition_before_propagating(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "run"
            provider = FakeProvider(stall=True)
            task = asyncio.create_task(run_probe("shop", 600, directory, provider=provider))
            await asyncio.sleep(.01)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            report = json.loads((directory / "report.json").read_text())
            self.assertEqual(report["status"], "cancelled")
            self.assertTrue(provider.closed)

    async def test_cancellation_keeps_report_when_native_disconnect_has_cancelled_socket(self):
        async def disconnect(**kwargs):
            raise asyncio.CancelledError  # actual upstream disconnect awaits its cancelled socket
        async def close_web():
            pass
        async def listen(emit):
            await asyncio.Event().wait()
        provider = TikTokProvider.__new__(TikTokProvider)
        provider.client = SimpleNamespace(disconnect=disconnect, web=SimpleNamespace(close=close_web))
        provider.listen = listen
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / "run"
            task = asyncio.create_task(run_probe("shop", 600, directory, provider=provider))
            await asyncio.sleep(.01)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(json.loads((directory / "report.json").read_text())["status"], "cancelled")

    async def test_storage_full_stops_and_preserves_summary(self):
        real_capture = BoundedCapture
        with patch("collectors.tiktok.BoundedCapture", side_effect=lambda d: real_capture(d, max_files=1, max_bytes=700)):
            report, rows, directory = await self.probe(FakeProvider([comment() for _ in range(10)]))
        self.assertEqual(report["status"], "capture_full")
        self.assertEqual(report["comment_count"], 1)
        self.assertEqual(rows[0]["native_comment_id"], "99001")
        self.assertLessEqual(next(directory.glob("capture-*")).stat().st_size, 700)

    def test_cli_import_is_lightweight_without_collector_dependency(self):
        code = "import sys; import scripts.probe_tiktok_comments; print(sorted(set(sys.modules) & {'app','torch','TikTokLive','llm'}))"
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "[]")

    @unittest.skipUnless(importlib.util.find_spec("TikTokLive"), "isolated collector dependency only")
    async def test_installed_proto_and_provider_callbacks_preserve_actual_native_fields(self):
        from TikTokLive.events import CommentEvent, ConnectEvent, DisconnectEvent
        from TikTokLiveProto.v3.webcast.shared.message import CommonMessageData
        class Client:
            room_id = 726001
            logger = SimpleNamespace(disabled=False)
            def __init__(self):
                self.handlers = {}
            def add_listener(self, kind, handler):
                self.handlers[kind] = handler
            @property
            def web(self):
                return self
            async def start(self, **kwargs):
                return asyncio.create_task(self.deliver())
            async def deliver(self):
                self.handlers[ConnectEvent](ConnectEvent(unique_id="shop", room_id=726001))
                self.handlers[CommentEvent](CommentEvent(
                    common=CommonMessageData(msg_id=99001, room_id=726001, create_time=1704067200000),
                    content="native shape", user=None))
                self.handlers[DisconnectEvent](DisconnectEvent())
            async def disconnect(self, **kwargs):
                pass
            async def close(self):
                pass
        with patch("TikTokLive.TikTokLiveClient", return_value=Client()):
            provider = TikTokProvider("shop")
            report, rows, _ = await self.probe(provider)
        self.assertEqual(report["status"], "disconnected")
        self.assertEqual(report["comment_count"], 1)
        captured = next(row for row in rows if row["type"] == "comment")
        self.assertEqual(captured["native_comment_id"], "99001")
        self.assertEqual(captured["platform_created_at"], "2024-01-01T00:00:00+00:00")

    @unittest.skipUnless(importlib.util.find_spec("TikTokLive"), "isolated collector dependency only")
    async def test_installed_client_construction_and_cleanup_without_network(self):
        provider = TikTokProvider("shop")
        await asyncio.wait_for(provider.close(), timeout=2)

    def test_cli_cleanup_failure_is_nonzero_and_report_retained(self):
        import contextlib
        import io
        from scripts import probe_tiktok_comments as cli
        for cleanup, expected in ((None, 0), ('ok', 0), ('failed', 1)):
            report = dict(comment_count=1, status='ended', acceptance='not_verified')
            if cleanup is not None:
                report['cleanup_status'] = cleanup
            async def fake_probe(*args):
                return report
            output = io.StringIO()
            with self.subTest(cleanup=cleanup), patch.object(cli, 'run_probe', fake_probe), contextlib.redirect_stdout(output):
                code = cli.main(['--target', 'shop', '--output-dir', '/unused'])
                self.assertEqual(json.loads(output.getvalue()), report)
                self.assertEqual(code, expected)


    def test_cli_help_imports_no_application_or_gpu_modules(self):
        result = subprocess.run([sys.executable, "scripts/probe_tiktok_comments.py", "--help"],
                                capture_output=True, text=True, timeout=5)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--target", result.stdout)
        self.assertIn("--duration", result.stdout)
        self.assertIn("--output-dir", result.stdout)


if __name__ == "__main__":
    unittest.main()
