"""Offline CLI checks: no account credentials or live synthesis are used."""

import contextlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock
import wave

from scripts import probe_viettel_tts as probe


def wav_fixture():
    """A hand-sized 10 ms, 24 kHz WAV with nonzero signed PCM samples."""
    output = io.BytesIO()
    with wave.open(output, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(struct.pack("<240h", *([1000, -1000] * 120)))
    return output.getvalue()


class ViettelProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / "runs"
        # Replace, rather than read/copy, the developer's real environment.
        self.env = {"VIETTEL_TTS_TOKEN": "offline-test-credential"}
        self.environment = mock.patch.object(probe.os, "environ", self.env)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.network = mock.patch("urllib.request.OpenerDirector.open",
                                  side_effect=AssertionError("network forbidden"))
        self.network.start()
        self.addCleanup(self.network.stop)

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = probe.main(["--output-dir", str(self.output), *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def report(self):
        reports = list(self.output.glob("*/report.json"))
        self.assertEqual(len(reports), 1)
        return reports[0], json.loads(reports[0].read_text(encoding="utf-8"))

    def assert_private(self, stdout, stderr, report):
        rendered = stdout + stderr + json.dumps(report, ensure_ascii=False)
        for private in ("offline-test-credential", "raw-response-private", "Traceback"):
            self.assertNotIn(private, rendered)
        self.assertEqual(set(report), {
            "voice", "character_count", "generation_seconds", "audio_seconds",
            "wav_bytes", "status", "error",
        })

    def test_dry_run_never_reads_token_prompts_or_synthesizes(self):
        class NoTokenEnvironment(dict):
            def get(self, key, default=None):
                if key == "VIETTEL_TTS_TOKEN":
                    raise AssertionError("token read forbidden")
                return super().get(key, default)

            def __getitem__(self, key):
                if key == "VIETTEL_TTS_TOKEN":
                    raise AssertionError("token read forbidden")
                return super().__getitem__(key)

        with mock.patch.object(probe.os, "environ", NoTokenEnvironment()), \
                mock.patch.object(probe.getpass, "getpass", side_effect=AssertionError("prompt")), \
                mock.patch.object(probe, "synthesize_wav", side_effect=AssertionError("synthesis")):
            code, stdout, stderr = self.run_cli("--dry-run")
        self.assertEqual(code, 0, stderr)
        report = json.loads(stdout)
        self.assertEqual(report["status"], "dry_run")
        self.assertEqual(report["voice"], "hn-leyen")
        self.assertGreater(report["character_count"], 0)
        self.assertLessEqual(report["character_count"], 200)
        self.assertEqual(report["wav_bytes"], 0)
        self.assertFalse(self.output.exists())
        self.assert_private(stdout, stderr, report)

    def test_success_calls_service_once_and_saves_verified_wav_metadata(self):
        wav = wav_fixture()
        calls = []

        def synthesize(text, token, voice="hn-leyen"):
            calls.append((text, token, voice))
            return wav

        with mock.patch.object(probe, "synthesize_wav", side_effect=synthesize), \
                mock.patch.object(probe.getpass, "getpass", side_effect=AssertionError("prompt")), \
                mock.patch.object(probe.time, "perf_counter", side_effect=[10.0, 10.25]):
            code, stdout, stderr = self.run_cli("--text", "Xin chào.")
        self.assertEqual(code, 0, stderr)
        self.assertEqual(calls, [("Xin chào.", "offline-test-credential", "hn-leyen")])
        path, report = self.report()
        self.assertEqual(report, {
            "voice": "hn-leyen", "character_count": 9,
            "generation_seconds": 0.25, "audio_seconds": 0.01,
            "wav_bytes": len(wav), "status": "ok", "error": None,
        })
        self.assertEqual(json.loads(stdout), report)
        self.assertEqual((path.parent / "audio.wav").read_bytes(), wav)
        self.assert_private(stdout, stderr, report)

    def test_missing_environment_token_uses_hidden_prompt(self):
        self.env.clear()
        supplied = []

        def synthesize(text, token, voice="hn-leyen"):
            supplied.append(token)
            return wav_fixture()

        with mock.patch.object(probe.getpass, "getpass", return_value="offline-test-credential"), \
                mock.patch.object(probe, "synthesize_wav", side_effect=synthesize):
            code, stdout, stderr = self.run_cli()
        self.assertEqual(code, 0, stderr)
        self.assertEqual(supplied, ["offline-test-credential"])
        _, report = self.report()
        self.assert_private(stdout, stderr, report)

    def test_service_failures_are_sanitized_without_retry_or_audio(self):
        calls = []

        def fail(*args, **kwargs):
            calls.append(True)
            raise probe.ViettelTTSError("offline-test-credential raw-response-private")

        with mock.patch.object(probe, "synthesize_wav", side_effect=fail):
            code, stdout, stderr = self.run_cli()
        self.assertNotEqual(code, 0)
        self.assertEqual(len(calls), 1)
        _, report = self.report()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["wav_bytes"], 0)
        self.assertFalse(list(self.output.rglob("*.wav")))
        self.assert_private(stdout, stderr, report)

    def test_invalid_wav_is_rejected_without_saving_response(self):
        with mock.patch.object(probe, "synthesize_wav", return_value=b"raw-response-private"):
            code, stdout, stderr = self.run_cli()
        self.assertNotEqual(code, 0)
        _, report = self.report()
        self.assertEqual(report["status"], "failed")
        self.assertFalse(list(self.output.rglob("*.wav")))
        self.assert_private(stdout, stderr, report)

    def test_known_http_failure_has_safe_actionable_code(self):
        with mock.patch.object(probe, "synthesize_wav", side_effect=probe.ViettelTTSError(
                "Viettel TTS HTTP 401; check token, quota and voice access")):
            code, stdout, stderr = self.run_cli()
        self.assertNotEqual(code, 0)
        _, report = self.report()
        self.assertEqual(report.get("error"), "http_401")
        self.assertNotIn("offline-test-credential", stdout + stderr)

    def test_reflected_message_cannot_add_raw_error_details(self):
        with mock.patch.object(probe, "synthesize_wav", side_effect=probe.ViettelTTSError(
                "Viettel TTS HTTP 401; offline-test-credential raw-response-private")):
            code, stdout, stderr = self.run_cli()
        self.assertNotEqual(code, 0)
        _, report = self.report()
        self.assertEqual(report.get("error"), "probe_failed")
        self.assertNotIn("offline-test-credential", stdout + stderr)
        self.assertNotIn("raw-response-private", stdout + stderr)

    def test_empty_or_unavailable_hidden_prompt_fails_without_service(self):
        self.env.clear()
        for result in ("", EOFError("raw-response-private"), KeyboardInterrupt()):
            with self.subTest(result=type(result).__name__), \
                    mock.patch.object(probe.getpass, "getpass",
                                      **({"side_effect": result} if isinstance(result, BaseException)
                                         else {"return_value": result})), \
                    mock.patch.object(probe, "synthesize_wav", side_effect=AssertionError("service")):
                code, stdout, stderr = self.run_cli()
                self.assertNotEqual(code, 0)
                self.assertNotIn("raw-response-private", stdout + stderr)
                self.assertNotIn("Traceback", stdout + stderr)
        self.assertFalse(list(self.output.rglob("*.wav")))

    def test_repeated_runs_create_timestamped_directories_without_overwriting(self):
        with mock.patch.object(probe, "synthesize_wav", return_value=wav_fixture()):
            first_code, _, first_error = self.run_cli()
            saved = {path: path.read_bytes() for path in self.output.rglob("*") if path.is_file()}
            second_code, _, second_error = self.run_cli()
        self.assertEqual((first_code, second_code), (0, 0), first_error + second_error)
        runs = list(self.output.iterdir())
        self.assertEqual(len(runs), 2)
        for path in runs:
            self.assertRegex(path.name, r"^\d{8}T\d{6}.*Z-")
        for path, content in saved.items():
            self.assertEqual(path.read_bytes(), content)

    def test_report_write_failure_leaves_no_partial_audio(self):
        original_open = Path.open

        def broken_report(path, *args, **kwargs):
            if path.name == "report.json":
                raise OSError("offline-test-credential raw-response-private")
            return original_open(path, *args, **kwargs)

        with mock.patch.object(probe, "synthesize_wav", return_value=wav_fixture()), \
                mock.patch.object(Path, "open", new=broken_report):
            code, stdout, stderr = self.run_cli()
        self.assertNotEqual(code, 0)
        self.assertFalse(list(self.output.rglob("*.wav")))
        self.assertNotIn("offline-test-credential", stdout + stderr)
        self.assertNotIn("raw-response-private", stdout + stderr)
        self.assertNotIn("Traceback", stdout + stderr)

    def test_unsupported_or_overlong_arguments_do_not_echo_secrets(self):
        for args in (("--token", "offline-test-credential"), ("--text", ""),
                     ("--text", "x" * 201), ("--text", "\t \n")):
            with self.subTest(args=args[0]):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    with self.assertRaises(SystemExit) as caught:
                        probe.main(list(args))
                self.assertNotEqual(caught.exception.code, 0)
                self.assertNotIn("offline-test-credential", stdout.getvalue() + stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
