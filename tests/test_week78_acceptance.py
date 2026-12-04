"""Offline acceptance preparation must never manufacture execution evidence."""

import csv
from datetime import datetime
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/prepare_week78_acceptance.py"
CASES = ROOT / "tests/week8/acceptance_cases.csv"


class AcceptancePreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.output = Path(self.temp.name) / "run"

    def invoke(self, *args):
        self.assertTrue(SCRIPT.exists(), "offline preparation command is missing")
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--output-dir", str(self.output), *args],
            cwd=ROOT, text=True, capture_output=True,
        )

    def read_csv(self, name):
        with (self.output / name).open(encoding="utf-8-sig", newline="") as source:
            return list(csv.DictReader(source))

    def test_creates_only_question_events_and_unrun_evidence_without_network(self):
        self.assertTrue(SCRIPT.exists(), "offline preparation command is missing")
        from scripts.prepare_week78_acceptance import main
        with patch("socket.socket", side_effect=AssertionError("network forbidden")):
            self.assertEqual(main(["--output-dir", str(self.output)]), 0)
        events = json.loads((self.output / "comments.json").read_text())
        self.assertEqual(len(events), 21)
        self.assertEqual(len({event["comment_id"] for event in events}), 21)
        self.assertEqual({event["comment_id"] for event in events if event["comment_id"].startswith("A")}, {"A01", "A02"})
        for event in events:
            self.assertEqual(set(event), {"source", "live_id", "comment_id", "text", "created_at"})
            self.assertEqual(event["source"], "simulated")
            self.assertNotIn(event["comment_id"][0], "FE")
            self.assertIsNotNone(datetime.fromisoformat(event["created_at"]).utcoffset())
        rows = self.read_csv("results.csv")
        self.assertEqual(len(rows), 30)
        with (ROOT / "reports/week8/results.csv").open(encoding="utf-8-sig") as source:
            self.assertEqual(list(rows[0]), next(csv.reader(source)))
        for row in rows:
            self.assertEqual((row["content_verdict"], row["audio_result"], row["flow_verdict"]), ("not_run", "not_observed", "not_run"))
            self.assertFalse(any(row[key] for key in ("request_id", "actual_answer", "actual_status", "actual_ids", "evidence_path")))
        self.assertEqual(self.read_csv("latency.csv"), [])
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["case_count"], 30)
        self.assertEqual(manifest["question_count"], 21)
        self.assertEqual(manifest["manual_action_count"], 9)
        self.assertEqual(len(manifest["source_commit"]), 40)
        self.assertIsInstance(manifest["git_dirty"], bool)
        self.assertTrue(manifest["python_version"])
        self.assertTrue(all(value is False for value in manifest["verified"].values()))
        raw = (ROOT / "data/products.json").read_bytes()
        hashes = manifest["data_files"]["data/products.json"]
        self.assertEqual(hashes["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(hashes["lf_sha256"], "2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f")
        self.assertEqual(hashes["windows_crlf_sha256"], "e57b2143533b4cab1edcad35a2df4b1c013fef6a3af2d592b134d5c8f2751cc6")
        self.assertEqual(len(manifest["catalog_facts"]), 15)
        self.assertEqual(manifest["catalog_facts"][0]["stock"], 15)
        self.assertEqual((self.output / "acceptance_cases.csv").read_bytes(), CASES.read_bytes())
        self.assertEqual(manifest["cases_sha256"], hashlib.sha256(CASES.read_bytes()).hexdigest())
        checklist = (self.output / "manual_actions.md").read_text()
        for case_id in ("F01", "F02", "F03", "F04", "F05", "E01", "E02", "E03", "E04"):
            self.assertIn(f"[ ] {case_id}", checklist)

    def test_second_run_has_new_live_id_and_existing_directory_is_never_overwritten(self):
        self.assertEqual(self.invoke().returncode, 0)
        original = {path.name: path.read_bytes() for path in self.output.iterdir()}
        self.assertNotEqual(self.invoke().returncode, 0)
        self.assertEqual(original, {path.name: path.read_bytes() for path in self.output.iterdir()})
        first = json.loads(original["comments.json"])[0]["live_id"]
        self.output = self.output.with_name("second")
        self.assertEqual(self.invoke().returncode, 0)
        self.assertNotEqual(first, json.loads((self.output / "comments.json").read_text())[0]["live_id"])

    def test_rejects_invalid_cases_before_creating_evidence_directory(self):
        with CASES.open(encoding="utf-8-sig", newline="") as source:
            original = list(csv.DictReader(source))
        for defect in ("missing", "duplicate", "wrong_group", "unknown_product", "empty_facts", "long_question"):
            with self.subTest(defect=defect):
                rows = [dict(row) for row in original]
                if defect == "missing": rows.pop()
                if defect == "duplicate": rows[-1] = rows[0].copy()
                if defect == "wrong_group": rows[0]["group"] = "orchestration"
                if defect == "unknown_product": rows[0]["expected_product_ids"] = "SP999"
                if defect == "empty_facts": rows[0]["expected_facts"] = ""
                if defect == "long_question": rows[0]["question_or_action"] = "x" * 501
                invalid = Path(self.temp.name) / "invalid.csv"
                with invalid.open("w", encoding="utf-8", newline="") as target:
                    writer = csv.DictWriter(target, fieldnames=list(original[0]))
                    writer.writeheader()
                    writer.writerows(rows)
                result = self.invoke("--cases", str(invalid))
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
