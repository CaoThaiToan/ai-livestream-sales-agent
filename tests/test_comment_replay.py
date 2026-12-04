"""Exercise the replay CLI with only the HTTP transport replaced."""

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from scripts import replay_comments


ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "data/mock_comments.json"


class Response(io.BytesIO):
    def __init__(self, status, payload):
        super().__init__(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        self.status = status


class CommentReplayTests(unittest.TestCase):
    def invoke(self, extra=(), transport=None, env=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.dict(os.environ, env or {}, clear=True), \
                patch("urllib.request.OpenerDirector.open", side_effect=transport), \
                redirect_stdout(stdout), redirect_stderr(stderr):
            try:
                exit_code = replay_comments.main([
                    "--base-url", "http://127.0.0.1:8010", "--session-id", "session-1",
                    "--input", str(FIXTURE), *extra,
                ])
            except SystemExit as exc:
                exit_code = exc.code
        return exit_code, stdout.getvalue(), stderr.getvalue()

    def test_week7_canonical_fixture_dry_run_never_opens_network(self):
        code, stdout, stderr = self.invoke(
            ["--input", str(ROOT / "tests/week7/comments_week7.json"), "--dry-run"],
            transport=lambda *args, **kwargs: self.fail("dry-run opened network"),
        )
        self.assertEqual(code, 0, stderr)
        report = json.loads(stdout)
        self.assertEqual(report["input_count"], 10)
        self.assertEqual(report["results"][0]["comment_id"], "Q7-01")
        self.assertEqual(report["results"][-1]["comment_id"], "Q7-10")

    def test_canonical_sources_preserve_payload_and_attach_operator_session(self):
        for source in ("simulated", "replay"):
            with self.subTest(source=source), tempfile.TemporaryDirectory() as tmp:
                event = {"source": source, "live_id": "quynh-week7-01",
                         "comment_id": "Q7-01", "text": "Chuột còn hàng không?",
                         "created_at": "2026-12-02T21:15:00+07:00"}
                fixture = Path(tmp) / "canonical.json"
                fixture.write_text(json.dumps([event]), encoding="utf-8")
                sent = []

                def transport(request, timeout):
                    sent.append(json.loads(request.data))
                    return Response(202, {"data": {"status": "accepted", "request_id": "r1"}})

                code, _, stderr = self.invoke(["--input", str(fixture)], transport=transport)
                self.assertEqual(code, 0, stderr)
                self.assertEqual(sent, [{**event, "sessionid": "session-1"}])

    def test_posts_all_seven_original_ids_and_treats_duplicate_as_success(self):
        requests = []

        def transport(request, timeout):
            self.assertEqual(timeout, 10)
            self.assertEqual(request.full_url, "http://127.0.0.1:8010/api/comments")
            self.assertEqual(request.method, "POST")
            self.assertEqual(request.get_header("Content-type"), "application/json")
            payload = json.loads(request.data.decode("utf-8"))
            requests.append(payload)
            duplicate = len(requests) == 7
            return Response(200 if duplicate else 202, {
                "code": 0, "msg": "ok", "data": {
                    "status": "duplicate" if duplicate else "accepted",
                    "request_id": "request-1" if duplicate else f"request-{len(requests)}",
                },
            })

        code, stdout, stderr = self.invoke(transport=transport)

        self.assertEqual(code, 0, stderr)
        self.assertEqual(len(requests), 7)
        self.assertEqual(len({item["comment_id"] for item in requests}), 6)
        self.assertEqual(requests[0]["comment_id"], "mock-comment-001")
        self.assertEqual(requests[-1]["comment_id"], "mock-comment-001")
        self.assertEqual(requests[0]["text"], "Chuột Delux M618 Mini còn hàng không?")
        self.assertEqual(set(requests[0]), {
            "sessionid", "source", "live_id", "comment_id", "text", "created_at"
        })
        self.assertEqual(requests[0]["source"], "simulated")
        report = json.loads(stdout)
        self.assertTrue(report["success"])
        self.assertEqual(report["input_count"], 7)
        self.assertEqual(report["results"][-1]["status"], "duplicate")
        self.assertEqual(report["results"][-1]["request_id"], "request-1")
        self.assertEqual(report["results"][0]["http_status"], 202)

    def test_dry_run_writes_report_without_any_network_request(self):
        def forbidden_transport(*args, **kwargs):
            self.fail("dry-run opened a network connection")

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            code, stdout, stderr = self.invoke(
                ["--dry-run", "--output", str(output)], transport=forbidden_transport
            )
            report = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(code, 0, stderr)
        self.assertEqual(report, json.loads(stdout))
        self.assertTrue(report["dry_run"])
        self.assertEqual(len(report["results"]), 7)
        self.assertEqual(report["results"][0]["http_status"], None)
        self.assertEqual(report["results"][0]["status"], "dry_run")

    def test_default_fixture_is_relative_to_project_not_current_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([
                sys.executable, str(ROOT / "scripts/replay_comments.py"),
                "--session-id", "s", "--dry-run",
            ], cwd=tmp, capture_output=True, text=True, check=False)

        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["input_count"], 7)

    def test_rejects_nonfinite_or_negative_intervals_before_network(self):
        for interval in ("nan", "inf", "-inf", "-1", "not-a-number"):
            with self.subTest(interval=interval):
                code, _, _ = self.invoke(["--interval", interval], transport=lambda *_: self.fail())
                self.assertEqual(code, 2)

    def test_rejects_unsafe_or_malformed_base_urls_before_network(self):
        for url in ("file:///tmp/comments", "ftp://localhost", "localhost:8010", "http://",
                    "http://user:secret@localhost", "http://localhost?token=secret",
                    "http://localhost/#fragment", "http://localhost:99999", "http://local host",
                    "http://localhost\n/evil"):
            with self.subTest(url=url):
                code, _, _ = self.invoke(["--base-url", url], transport=lambda *_: self.fail())
                self.assertEqual(code, 2)

    def test_missing_or_blank_session_and_overlong_session_are_rejected(self):
        for session in ("", " ", "s" * 129):
            with self.subTest(session=session):
                code, _, _ = self.invoke(["--session-id", session], transport=lambda *_: self.fail())
                self.assertEqual(code, 2)

    def test_entire_fixture_is_validated_before_first_post(self):
        events = json.loads(FIXTURE.read_text(encoding="utf-8"))
        events[-1]["source"] = "facebook"
        with tempfile.TemporaryDirectory() as tmp:
            bad_input = Path(tmp) / "bad.json"
            bad_input.write_text(json.dumps(events), encoding="utf-8")
            code, _, stderr = self.invoke(["--input", str(bad_input)],
                                         transport=lambda *_: self.fail("invalid fixture was sent"))

        self.assertEqual(code, 2)
        self.assertIn("event 7", stderr)

    def test_canonical_invalid_tail_and_embedded_session_are_rejected_before_post(self):
        events = json.loads((ROOT / "tests/week7/comments_week7.json").read_text(encoding="utf-8"))
        for changes in ({"source": "facebook"}, {"sessionid": "embedded-session"},
                        {"text": 123}, {"live_id": "l" * 129}, {"text": "x" * 501},
                        {"created_at": "2026-12-02T21:15:00"}):
            with self.subTest(changes=changes), tempfile.TemporaryDirectory() as tmp:
                invalid = [*events[:-1], {**events[-1], **changes}]
                fixture = Path(tmp) / "invalid.json"
                fixture.write_text(json.dumps(invalid), encoding="utf-8")
                code, _, stderr = self.invoke(["--input", str(fixture)],
                    transport=lambda *args, **kwargs: self.fail("invalid fixture was sent"))
                self.assertEqual(code, 2)
                self.assertIn("event 10", stderr)

    def test_invalid_json_nonarray_and_missing_files_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.json"
            for content in ("{bad", "{}", "[]", "null"):
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content):
                    code, _, _ = self.invoke(["--input", str(path)],
                                             transport=lambda *_: self.fail())
                    self.assertEqual(code, 2)
            code, _, _ = self.invoke(["--input", str(path.with_name("missing.json"))],
                                     transport=lambda *_: self.fail())
            self.assertEqual(code, 2)

    def test_queue_full_http_error_is_reported_once_and_exits_nonzero(self):
        attempts = []

        def full(request, timeout):
            attempts.append(json.loads(request.data))
            raise HTTPError(request.full_url, 429, "Too Many Requests", {}, io.BytesIO(
                b'{"code":429,"msg":"full","data":{"status":"full"}}'
            ))

        code, stdout, _ = self.invoke(transport=full)

        self.assertEqual(code, 1)
        self.assertEqual(len(attempts), 1)
        report = json.loads(stdout)
        self.assertFalse(report["success"])
        self.assertEqual(report["results"], [{
            "comment_id": "mock-comment-001", "live_id": '["facebook","mock-live-01"]',
            "http_status": 429, "status": "full", "request_id": None,
        }])

    def test_invalid_status_in_success_http_response_still_exits_nonzero(self):
        code, stdout, _ = self.invoke(transport=lambda *args, **kwargs: Response(200, {
            "code": 400, "msg": "invalid", "data": {"status": "invalid"}
        }))
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(stdout)["results"][0]["status"], "invalid")

    def test_route_errors_keep_their_reported_status(self):
        for http_status, status in ((409, "busy"), (503, "unavailable"),
                                    (409, "unsupported"), (409, "paused")):
            with self.subTest(status=status):
                def transport(request, timeout):
                    body = json.dumps({"code": http_status, "msg": status,
                                       "data": {"status": status}}).encode("utf-8")
                    raise HTTPError(request.full_url, http_status, status, {}, io.BytesIO(body))

                code, stdout, _ = self.invoke(transport=transport)

                self.assertEqual(code, 1)
                results = json.loads(stdout)["results"]
                self.assertEqual(len(results), 1)
                self.assertEqual(results[0]["http_status"], http_status)
                self.assertEqual(results[0]["status"], status)

    def test_http_error_cannot_be_hidden_by_an_accepted_json_status(self):
        def failure(request, timeout):
            raise HTTPError(request.full_url, 500, "error", {}, io.BytesIO(
                b'{"data":{"status":"accepted","request_id":"r1"}}'
            ))

        code, stdout, _ = self.invoke(transport=failure)
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(stdout)["success"])

    def test_network_and_malformed_response_fail_without_retry_or_secret_leak(self):
        for failure in (URLError("connection failed secret-value"), TimeoutError("secret-value")):
            with self.subTest(failure=type(failure).__name__):
                attempts = []

                def transport(request, timeout):
                    attempts.append(request)
                    raise failure

                code, stdout, stderr = self.invoke(transport=transport,
                    env={"COMMENT_API_TOKEN": "secret-value"})
                self.assertEqual(code, 1)
                self.assertEqual(len(attempts), 1)
                self.assertEqual(json.loads(stdout)["results"][0]["status"], "transport_error")
                self.assertNotIn("secret-value", stdout + stderr)
        for payload in (None, [], {"data": []}, {"data": {"status": "unknown"}}):
            with self.subTest(payload=payload):
                code, stdout, _ = self.invoke(transport=lambda *args, **kwargs: Response(200, payload))
                self.assertEqual(code, 1)
                self.assertEqual(json.loads(stdout)["results"][0]["status"], "invalid_response")

    def test_optional_env_bearer_token_is_sent_but_not_written_or_printed(self):
        tokens_seen = []

        def transport(request, timeout):
            tokens_seen.append(request.get_header("Authorization"))
            return Response(202, {"code": 0, "msg": "ok", "data": {
                "status": "accepted", "request_id": "request-1", "token": "secret-value"
            }, "access_token": "secret-value"})

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "report.json"
            code, stdout, stderr = self.invoke(["--token-env", "REPLAY_TOKEN", "--output", str(output)],
                transport=transport, env={"REPLAY_TOKEN": "secret-value"})
            saved = output.read_text(encoding="utf-8")

        self.assertEqual(code, 0, stderr)
        self.assertEqual(tokens_seen, ["Bearer secret-value"] * 7)
        self.assertNotIn("secret-value", stdout + stderr + saved)
        self.assertNotIn("access_token", saved)

    def test_control_characters_in_env_token_are_rejected_before_network(self):
        code, stdout, stderr = self.invoke(transport=lambda *_: self.fail(),
            env={"COMMENT_API_TOKEN": "secret\r\nInjected: header"})
        self.assertEqual(code, 2)
        self.assertNotIn("Injected", stdout + stderr)


if __name__ == "__main__":
    unittest.main()
