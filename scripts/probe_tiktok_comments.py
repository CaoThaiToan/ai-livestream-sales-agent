#!/usr/bin/env python3
"""Capture comments privately; does not submit to the agent, queue, or avatar.

Use a new --output-dir under .week9-private, outside public reports/Git. Run
for ~600 seconds with an operator; compare >=5 native IDs/texts with the live
source before declaring G1. Connection alone never proves source acceptance.
Retain only as long as the agreed evidence review requires, then delete locally.
"""
from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from collectors.tiktok import run_probe


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, "Invalid arguments. Use --help for usage.\n")


def main(argv=None) -> int:
    parser = SafeParser(description=__doc__)
    parser.add_argument("--target", required=True, help="@handle or exact https://www.tiktok.com/@handle/live")
    parser.add_argument("--duration", type=float, default=600, help="seconds, >0 and <=3600 (default: 600)")
    parser.add_argument("--output-dir", type=Path, required=True, help="new private directory; never overwritten")
    args = parser.parse_args(argv)
    try:
        report = asyncio.run(run_probe(args.target, args.duration, args.output_dir))
    except (ValueError, OSError):
        print('{"status":"invalid_input_or_output","acceptance":"not_verified"}')
        return 2
    except KeyboardInterrupt:
        print('{"status":"cancelled","acceptance":"not_verified"}')
        return 130
    print(json.dumps(report, ensure_ascii=False))
    return 0 if (report["comment_count"] and report["status"] in {"ended", "timeout"}
                 and report.get("cleanup_status", "ok") == "ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
