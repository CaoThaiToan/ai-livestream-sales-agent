#!/usr/bin/env python3
"""Generate one short Lê Yến WAV; a saved WAV does not verify avatar playback.

No retries. Credentials come from VIETTEL_TTS_TOKEN or a hidden prompt.
--dry-run checks the sample without credentials, network access, or audio/reports.
The project's existing logger may open livetalking.log in the current directory.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import warnings


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tts.viettel import ViettelTTSCancelled, ViettelTTSError, decode_wav, synthesize_wav


VOICE = "hn-leyen"
DEFAULT_TEXT = "Xin chào, đây là giọng Lê Yến. Bạn nghe rõ không?"
DEFAULT_OUTPUT = PROJECT_ROOT / "reports" / "viettel-tts"


class _SafeParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's normal errors echo unknown arguments, including credentials.
        self.exit(2, "Đối số không hợp lệ. Dùng --help để xem cách chạy.\n")


def _short_text(value: str) -> str:
    value = value.strip()
    if not 1 <= len(value) <= 200:
        raise argparse.ArgumentTypeError("text must contain 1-200 characters")
    return value


def _safe_error_code(error: Exception) -> str:
    if isinstance(error, ViettelTTSError):
        # Match only messages constructed by the shared client in their entirety.
        # Never copy provider text or a free-form exception into the report.
        match = re.fullmatch(
            r"Viettel TTS HTTP ([3-5][0-9]{2})(?:; check token, quota and voice access)?",
            str(error),
        )
        if match:
            return "http_" + match.group(1)
    return "probe_failed"


def _write_exclusive(path: Path, data: bytes) -> None:
    created = False
    try:
        with path.open("xb") as output:
            created = True
            output.write(data)
    except (Exception, KeyboardInterrupt):
        if created:
            path.unlink(missing_ok=True)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = _SafeParser(description=__doc__)
    parser.add_argument("--text", type=_short_text, default=DEFAULT_TEXT,
                        help="one public sample, 1-200 characters (never include secrets)")
    parser.add_argument("--dry-run", action="store_true",
                        help="no token, network access, or output files")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT,
                        help="parent directory for a new timestamped run directory")
    args = parser.parse_args(argv)
    report = {
        "voice": VOICE, "character_count": len(args.text),
        "generation_seconds": 0.0, "audio_seconds": 0.0,
        "wav_bytes": 0, "status": "dry_run" if args.dry_run else "failed",
        "error": None,
    }
    if args.dry_run:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    run_dir = None
    audio_saved = False
    try:
        # Allocate storage before a quota-consuming request. mkdtemp's exclusive
        # creation handles simultaneous invocations with the same timestamp.
        args.output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        run_dir = Path(tempfile.mkdtemp(prefix=stamp + "-", dir=args.output_dir))
        token = os.environ.get("VIETTEL_TTS_TOKEN", "").strip()
        if not token:
            with warnings.catch_warnings():
                # Refuse getpass's echoing fallback when no terminal is available.
                warnings.simplefilter("error", getpass.GetPassWarning)
                token = getpass.getpass("VIETTEL_TTS_TOKEN (nhập kín): ").strip()
        if not token:
            raise ViettelTTSError("missing token")

        started = time.perf_counter()
        try:
            wav = synthesize_wav(args.text, token, VOICE)
        finally:
            report["generation_seconds"] = round(time.perf_counter() - started, 6)
        samples, sample_rate = decode_wav(wav)
        report["audio_seconds"] = round(len(samples) / sample_rate, 6)
        _write_exclusive(run_dir / "audio.wav", wav)
        audio_saved = True
        report["wav_bytes"] = len(wav)
        report["status"] = "ok"
    except (KeyboardInterrupt, ViettelTTSCancelled):
        report["status"] = "cancelled"
        report["error"] = "cancelled"
    except Exception as error:
        # Provider/decoder/filesystem errors may contain credentials or raw data.
        report["status"] = "failed"
        report["error"] = _safe_error_code(error)

    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if run_dir is not None:
        try:
            _write_exclusive(run_dir / "report.json", rendered.encode("utf-8"))
        except (Exception, KeyboardInterrupt):
            report["status"] = "failed"
            report["error"] = "output_failed"
            if audio_saved:
                (run_dir / "audio.wav").unlink(missing_ok=True)
                audio_saved = False
            report["audio_seconds"] = 0.0
            report["wav_bytes"] = 0
            rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n"

    print(rendered, end="")
    if report["status"] == "ok":
        print(f"Đã lưu audio.wav và report.json tại: {run_dir}", file=sys.stderr)
        print("WAV đã hợp lệ; cần tự nghe để xác nhận giọng và phát trên avatar.", file=sys.stderr)
        return 0
    print(f"Thử giọng chưa thành công ({report['error']}). "
          "Kiểm tra token, quota, kết nối và quyền ghi; "
          "không tự thử lại.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
