"""Contract tests for Quynh's simulated comment fixture adapter."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from server.comment_events import normalize_fixture_event
from server import comment_events


ROOT = Path(__file__).resolve().parents[1]


def fixture_event(**changes):
    event = {
        "source": "mock",
        "platform": "facebook",
        "live_video_id": "mock-live-01",
        "comment_id": "mock-comment-001",
        "message": "Chuột Delux M618 Mini còn hàng không?",
        "created_at": "2026-11-27T10:00:00Z",
    }
    return {**event, **changes}


class FixtureEventTests(unittest.TestCase):
    def test_maps_exact_schema_to_the_six_queue_fields_without_mutating_input(self):
        event = fixture_event()
        before = copy.deepcopy(event)

        actual = normalize_fixture_event(event, "avatar-session")

        self.assertEqual(actual, {
            "sessionid": "avatar-session",
            "source": "simulated",
            "live_id": '["facebook","mock-live-01"]',
            "comment_id": "mock-comment-001",
            "text": "Chuột Delux M618 Mini còn hàng không?",
            "created_at": "2026-11-27T10:00:00Z",
        })
        self.assertEqual(event, before)

    def test_supplied_fixture_preserves_seven_events_and_six_comment_ids(self):
        events = json.loads((ROOT / "data/mock_comments.json").read_text(encoding="utf-8"))
        normalized = [normalize_fixture_event(event, "avatar-session") for event in events]

        self.assertEqual(len(normalized), 7)
        self.assertEqual(len({event["comment_id"] for event in normalized}), 6)
        self.assertEqual(normalized[0]["comment_id"], normalized[-1]["comment_id"])
        self.assertEqual(normalized[-1]["created_at"], "2026-11-27T10:01:30Z")

    def test_same_live_and_comment_id_on_different_platforms_do_not_collide(self):
        actual = [normalize_fixture_event(fixture_event(platform=platform), "s")
                  for platform in ("facebook", "tiktok", "youtube")]

        self.assertEqual({event["live_id"] for event in actual}, {
            '["facebook","mock-live-01"]',
            '["tiktok","mock-live-01"]',
            '["youtube","mock-live-01"]',
        })
        self.assertEqual({event["source"] for event in actual}, {"simulated"})

    def test_json_identity_preserves_unicode_delimiters_and_raw_live_id(self):
        live_id = ' video:Việt,"雪"\\[] '
        actual = normalize_fixture_event(fixture_event(live_video_id=live_id), "s")

        self.assertEqual(json.loads(actual["live_id"]), ["facebook", live_id])
        self.assertIn("Việt", actual["live_id"])
        self.assertIn("雪", actual["live_id"])

    def test_real_collector_claims_and_unknown_platforms_are_rejected(self):
        for changes in ({"source": "facebook"}, {"source": "simulated"},
                        {"source": "replay"}, {"source": "live"},
                        {"platform": "instagram"}, {"platform": "Facebook"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                normalize_fixture_event(fixture_event(**changes), "s")

    def test_missing_extra_nonobject_and_nonstring_fields_are_rejected(self):
        missing = fixture_event()
        del missing["comment_id"]
        for event in (None, [], "mock", missing, fixture_event(access_token="secret"),
                      fixture_event(comment_id=3), fixture_event(message=None),
                      fixture_event(live_video_id=True)):
            with self.subTest(event=event), self.assertRaises(ValueError):
                normalize_fixture_event(event, "s")

    def test_empty_and_overlong_identifiers_and_text_are_rejected(self):
        for sessionid in (None, 7, "", "   ", "s" * 129):
            with self.subTest(sessionid=sessionid), self.assertRaises(ValueError):
                normalize_fixture_event(fixture_event(), sessionid)
        for changes in ({"comment_id": ""}, {"comment_id": "c" * 129},
                        {"live_video_id": " "}, {"message": "\n\t "},
                        {"message": "x" * 501}, {"created_at": "x" * 65}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                normalize_fixture_event(fixture_event(**changes), "s")

    def test_encoded_live_id_limit_counts_json_overhead_and_escaping(self):
        accepted = normalize_fixture_event(fixture_event(live_video_id="x" * 113), "s")
        self.assertEqual(len(accepted["live_id"]), 128)
        for live_id in ("x" * 114, '"' * 57):
            with self.subTest(live_id=live_id), self.assertRaises(ValueError):
                normalize_fixture_event(fixture_event(live_video_id=live_id), "s")

    def test_accepts_text_and_identifiers_at_queue_limits(self):
        actual = normalize_fixture_event(
            fixture_event(comment_id="c" * 128, message="ệ" * 500), "s" * 128
        )
        self.assertEqual(len(actual["comment_id"]), 128)
        self.assertEqual(len(actual["text"]), 500)
        self.assertEqual(len(actual["sessionid"]), 128)

    def test_timezone_offsets_are_preserved_and_invalid_timestamps_are_rejected(self):
        for stamp in ("2026-11-27T10:00:00Z", "2026-11-27T17:00:00+07:00",
                      "2026-11-27T06:30:00.125-03:30"):
            with self.subTest(stamp=stamp):
                self.assertEqual(normalize_fixture_event(
                    fixture_event(created_at=stamp), "s")["created_at"], stamp)
        for stamp in ("yesterday", "2026-02-30T10:00:00Z", "2026-11-27",
                      "2026-11-27T10:00:00", "2026-11-27T10:00:00+25:00"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                normalize_fixture_event(fixture_event(created_at=stamp), "s")

    def test_adapter_import_does_not_load_llm_or_queue_dependencies(self):
        code = (
            "import sys; from server.comment_events import normalize_fixture_event, normalize_replay_event; "
            "assert 'llm' not in sys.modules; "
            "assert 'server.comment_queue' not in sys.modules"
        )
        result = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)


class ReplayEventTests(unittest.TestCase):
    def event(self, **changes):
        return {"source": "simulated", "live_id": "quynh-week7-01",
                "comment_id": "Q7-01", "text": "Chuột còn hàng không?",
                "created_at": "2026-12-02T21:15:00+07:00", **changes}

    def test_preserves_canonical_values_without_mutation_and_uses_operator_session(self):
        for source in ("simulated", "replay"):
            event = self.event(source=source)
            before = copy.deepcopy(event)
            actual = comment_events.normalize_replay_event(event, "operator-session")
            self.assertEqual(actual, {**before, "sessionid": "operator-session"})
            self.assertEqual(event, before)

    def test_rejects_live_sources_nonobjects_missing_extra_and_embedded_session(self):
        missing = self.event()
        del missing["comment_id"]
        for event in (None, [], missing, self.event(sessionid="untrusted"),
                      self.event(access_token="secret"),
                      *(self.event(source=source) for source in
                        ("mock", "live", "facebook", "tiktok", "youtube", "Simulated"))):
            with self.subTest(event=event), self.assertRaises(ValueError):
                comment_events.normalize_replay_event(event, "operator-session")

    def test_requires_nonempty_strings_for_every_field(self):
        for field in self.event():
            for value in (None, 5, True, [], {}, "", " \n\t"):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    comment_events.normalize_replay_event(self.event(**{field: value}), "s")
        for session in (None, True, "", " ", "s" * 129):
            with self.subTest(session=session), self.assertRaises(ValueError):
                comment_events.normalize_replay_event(self.event(), session)

    def test_enforces_identifier_text_and_timestamp_limits(self):
        accepted = comment_events.normalize_replay_event(
            self.event(live_id="l" * 128, comment_id="c" * 128, text="ệ" * 500),
            "s" * 128,
        )
        self.assertEqual(len(accepted["text"]), 500)
        for changes in ({"live_id": "l" * 129}, {"comment_id": "c" * 129},
                        {"text": "ệ" * 501}, {"created_at": "x" * 65}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                comment_events.normalize_replay_event(self.event(**changes), "s")

    def test_requires_valid_datetime_with_timezone_and_preserves_representation(self):
        for stamp in ("2026-11-27T10:00:00Z", "2026-11-27T17:00:00+07:00",
                      "2026-11-27T06:30:00.125-03:30"):
            with self.subTest(stamp=stamp):
                actual = comment_events.normalize_replay_event(self.event(created_at=stamp), "s")
                self.assertEqual(actual["created_at"], stamp)
        for stamp in ("yesterday", "2026-02-30T10:00:00Z", "2026-11-27",
                      "2026-11-27T10:00:00", "2026-11-27T10:00:00+25:00"):
            with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                comment_events.normalize_replay_event(self.event(created_at=stamp), "s")


if __name__ == "__main__":
    unittest.main()
