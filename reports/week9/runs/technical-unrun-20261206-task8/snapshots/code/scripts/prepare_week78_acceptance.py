#!/usr/bin/env python3
"""Create fresh, unrun week 7/8 acceptance records using only local files.

This does not contact services, score answers, or establish audible playback.
Replay comments.json separately with an active session; perform the nine manual
actions separately. Quynh's historical evidence files are never modified.
"""

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import subprocess
import uuid


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "tests/week8/acceptance_cases.csv"
GROUPS = {
    "P": (6, "product_price_stock"), "B": (5, "budget_filter"),
    "I": (4, "info_policy"), "M": (4, "missing_ambiguous"),
    "F": (5, "orchestration"), "E": (4, "error_recovery"),
    "A": (2, "anti_hallucination"),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def load_cases(raw, product_ids):
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    expected = {f"{prefix}{n:02d}": group
                for prefix, (count, group) in GROUPS.items()
                for n in range(1, count + 1)}
    if len(rows) != 30 or {row.get("case_id") for row in rows} != set(expected):
        raise ValueError("cases must contain exactly 30 unique IDs P01..A02")
    for row in rows:
        case_id = row["case_id"]
        if row.get("group") != expected[case_id]:
            raise ValueError(f"{case_id}: unexpected group")
        for key in ("question_or_action", "expected_status", "expected_facts", "evidence"):
            if not row.get(key, "").strip():
                raise ValueError(f"{case_id}: missing {key}")
        if row.get("is_critical") not in {"true", "false"}:
            raise ValueError(f"{case_id}: invalid critical flag")
        if "expected_product_ids" not in row:
            raise ValueError(f"{case_id}: missing expected_product_ids")
        ids = [pid.strip() for pid in row["expected_product_ids"].split(";") if pid.strip()]
        if len(ids) != len(set(ids)) or not set(ids) <= product_ids:
            raise ValueError(f"{case_id}: invalid expected product IDs")
        if case_id[0] not in "FE" and len(row["question_or_action"].strip()) > 500:
            raise ValueError(f"{case_id}: question exceeds 500 characters")
    return rows


def prepare(output, cases_path):
    cases_raw = cases_path.read_bytes()
    data = {name: (ROOT / name).read_bytes()
            for name in ("data/products.json", "data/store_policy.md")}
    products = json.loads(data["data/products.json"])
    ids = [product["id"] for product in products]
    if len(ids) != 15 or len(set(ids)) != 15:
        raise ValueError("catalog must contain 15 unique products")
    for product in products:
        if product.get("data_type") != "simulated":
            raise ValueError("catalog must be labeled simulated")
        for key in ("price_vnd", "stock", "warranty_months"):
            if type(product.get(key)) is not int or product[key] < 0:
                raise ValueError(f"invalid catalog field: {key}")
    if not data["data/store_policy.md"].strip():
        raise ValueError("store policy must not be empty")
    rows = load_cases(cases_raw, set(ids))
    questions = [row for row in rows if row["case_id"][0] not in "FE"]
    actions = [row for row in rows if row["case_id"][0] in "FE"]
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip())
    created_at = datetime.now(timezone.utc).isoformat()
    live_id = "acceptance-" + uuid.uuid4().hex
    hashes = {}
    for name, raw in data.items():
        lf = raw.replace(b"\r\n", b"\n")
        hashes[name] = {"sha256": digest(raw), "lf_sha256": digest(lf),
                        "windows_crlf_sha256": digest(lf.replace(b"\n", b"\r\n"))}
    manifest = {
        "format_version": 1, "execution_mode": "offline-preparation",
        "created_at": created_at, "source_commit": commit, "git_dirty": dirty,
        "python_version": platform.python_version(), "source": "simulated", "live_id": live_id,
        "case_count": len(rows), "question_count": len(questions), "manual_action_count": len(actions),
        "cases_source": str(cases_path.resolve()), "cases_sha256": digest(cases_raw),
        "data_files": hashes, "catalog_facts": products,
        "hash_provenance": "Historical Quynh products SHA256 e57b2143... uses Windows CRLF; "
                           "Git LF content hashes to 2527f5b2... . Compare lf_sha256 across line endings.",
        "network_requests_made": 0,
        "verified": {key: False for key in ("network", "services", "human", "audio", "content", "flow")},
    }
    with (ROOT / "reports/week8/results.csv").open(encoding="utf-8-sig", newline="") as source:
        result_fields = next(csv.reader(source))
    latency_header = (ROOT / "reports/week8/latency.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    # Exclusive creation prevents both accidental reuse and concurrent overwrite.
    output.mkdir(parents=True, exist_ok=False)
    (output / "acceptance_cases.csv").write_bytes(cases_raw)
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    events = [{"source": "simulated", "live_id": live_id, "comment_id": row["case_id"],
               "text": row["question_or_action"].strip(), "created_at": created_at} for row in questions]
    (output / "comments.json").write_text(json.dumps(events, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "results.csv").open("x", encoding="utf-8", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=result_fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({"case_id": row["case_id"], "source": "simulated", "live_id": live_id,
                             "comment_id": row["case_id"] if row in questions else "",
                             "expected_facts": row["expected_facts"], "content_verdict": "not_run",
                             "audio_result": "not_observed", "flow_verdict": "not_run", "commit": commit,
                             "data_sha256": hashes["data/products.json"]["sha256"],
                             "notes": "Offline preparation only; no request sent or audio observed."})
    (output / "latency.csv").write_text(latency_header + "\n", encoding="utf-8")
    checklist = ["# Manual actions — not run", "", "Use an active avatar session and the week 7/8 contracts. "
                 "Record actual request IDs, final states, evidence paths and errors in results.csv. "
                 "Server completed does not prove audible playback. Observe audio separately. "
                 "Arrange error injection with the operator; this tool installs no test hooks.", ""]
    for row in actions:
        checklist += [f"- [ ] {row['case_id']}: {row['question_or_action']}",
                      f"  Expected: {row['expected_status']}. {row['expected_facts']}"]
    (output / "manual_actions.md").write_text("\n".join(checklist) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", required=True, type=Path, help="new exclusive run directory")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    args = parser.parse_args(argv)
    try:
        prepare(args.output_dir, args.cases)
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Preparation failed: {exc}\n")
    print(f"Prepared {args.output_dir}: 30 unrun cases, 21 questions, 9 manual actions; no services called.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
