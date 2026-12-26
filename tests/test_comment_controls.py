import threading
import time
import unittest
from types import SimpleNamespace

from server.comment_queue import CommentQueueManager


def payload(comment_id="c1", text="Xin tư vấn chuột"):
    return {
        "sessionid": "session-1",
        "source": "simulated",
        "live_id": "live-1",
        "comment_id": comment_id,
        "text": text,
        "created_at": "2026-11-30T09:00:00+07:00",
    }


class FakeAvatar:
    sessionid = "session-1"


class CommentControlTests(unittest.TestCase):
    def setUp(self):
        self.manager = CommentQueueManager(processor=lambda *_: None)
        self.manager.register_session("session-1", FakeAvatar(), start_worker=False)

    def tearDown(self):
        self.manager.close()

    def test_intake_pause_preserves_duplicate_and_resume_is_idempotent(self):
        first = self.manager.submit(payload("same"))

        paused = self.manager.apply_control("session-1", "pause_intake")
        duplicate = self.manager.submit(payload("same"))
        rejected = self.manager.submit(payload("new"))
        resumed = self.manager.apply_control("session-1", "resume_intake")
        resumed_again = self.manager.apply_control("session-1", "resume_intake")
        accepted = self.manager.submit(payload("new"))

        self.assertEqual(paused["status"], "paused")
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertEqual(duplicate["request_id"], first["request_id"])
        self.assertEqual(rejected, {"status": "paused", "error": "intake is paused"})
        self.assertEqual(resumed["status"], "resumed")
        self.assertEqual(resumed_again, resumed)
        self.assertEqual(accepted["status"], "accepted")

    def test_cancel_waiting_removes_exact_item_and_frees_capacity(self):
        self.manager.close()
        self.manager = CommentQueueManager(processor=lambda *_: None, queue_size=2)
        self.manager.register_session("session-1", FakeAvatar(), start_worker=False)
        first = self.manager.submit(payload("first"))
        second = self.manager.submit(payload("second"))
        self.assertEqual(self.manager.submit(payload("full"))["status"], "full")

        cancelled = self.manager.apply_control(
            "session-1", "cancel_waiting", first["request_id"]
        )
        cancelled_again = self.manager.apply_control(
            "session-1", "cancel_waiting", first["request_id"]
        )
        third = self.manager.submit(payload("third"))
        still_full = self.manager.submit(payload("still-full"))

        self.assertEqual(cancelled["status"], "cancelled")
        self.assertEqual(cancelled_again, cancelled)
        self.assertEqual(
            self.manager.get_by_request_id("session-1", first["request_id"])["status"],
            "cancelled",
        )
        self.assertIsNotNone(self.manager.get_by_request_id("session-1", second["request_id"]))
        self.assertEqual(third["status"], "accepted")
        self.assertEqual(still_full["status"], "full")
        snapshot = self.manager.snapshot("session-1")
        self.assertEqual(
            [item["request_id"] for item in snapshot["waiting"]],
            [second["request_id"], third["request_id"]],
        )

    def test_control_rejects_unknown_session_action_and_stale_request(self):
        self.assertEqual(
            self.manager.apply_control("missing", "pause_intake"),
            {"status": "error", "error": "session_not_found"},
        )
        self.assertEqual(
            self.manager.apply_control("session-1", "unknown"),
            {"status": "error", "error": "invalid_action"},
        )
        self.assertEqual(
            self.manager.apply_control("session-1", "cancel_waiting", "old-request"),
            {"status": "error", "error": "request_not_found"},
        )

    def test_snapshot_is_bounded_safe_and_preserves_waiting_fifo(self):
        accepted = [self.manager.submit(payload(f"c{index}")) for index in range(3)]

        snapshot = self.manager.snapshot("session-1", limit=1)

        self.assertEqual(snapshot["sessionid"], "session-1")
        self.assertFalse(snapshot["intake_paused"])
        self.assertFalse(snapshot["processing_paused"])
        self.assertFalse(snapshot["blocked"])
        self.assertIsNone(snapshot["cleanup_error"])
        self.assertEqual(snapshot["queue_limit"], 10)
        self.assertIsNone(snapshot["active"])
        self.assertEqual(
            [item["request_id"] for item in snapshot["waiting"]],
            [item["request_id"] for item in accepted],
        )
        self.assertEqual(len(snapshot["recent"]), 1)
        self.assertEqual(snapshot["recent"][0]["request_id"], accepted[-1]["request_id"])
        for record in snapshot["waiting"] + snapshot["recent"]:
            self.assertFalse({"avatar", "cancel_event", "done", "started_at"} & record.keys())

    def test_snapshot_returns_none_for_missing_session_and_caps_limit(self):
        self.assertIsNone(self.manager.snapshot("missing"))

        manager_ref = []

        def complete(_text, _avatar, info):
            manager_ref[0].mark_audio_end(
                "session-1", "simulated", "live-1", info["_comment_id"],
                info["_comment_request_id"],
            )

        self.manager.close()
        self.manager = CommentQueueManager(processor=complete, history_size=40)
        manager_ref.append(self.manager)
        self.manager.register_session("session-1", FakeAvatar())
        request_ids = []
        for index in range(25):
            accepted = self.manager.submit(payload(f"c{index}"))
            request_ids.append(accepted["request_id"])
            deadline = time.monotonic() + 1
            while time.monotonic() < deadline:
                record = self.manager.get_by_request_id("session-1", accepted["request_id"])
                if record["status"] == "completed":
                    break
                time.sleep(0.002)
            self.assertEqual(record["status"], "completed")

        snapshot = self.manager.snapshot("session-1", limit=1000)

        self.assertEqual(len(snapshot["recent"]), 20)
        self.assertEqual(
            [record["request_id"] for record in snapshot["recent"]],
            request_ids[-20:],
        )

    def test_processing_pause_acknowledgement_prevents_next_dequeue(self):
        first_started = threading.Event()
        release_first = threading.Event()
        second_started = threading.Event()

        def process(_text, _avatar, info):
            if info["_comment_id"] == "first":
                first_started.set()
                release_first.wait(1)
            else:
                second_started.set()
            self.manager.mark_audio_end(
                "session-1", "simulated", "live-1", info["_comment_id"],
                info["_comment_request_id"],
            )

        self.manager.close()
        self.manager = CommentQueueManager(processor=process, audio_timeout=2)
        self.manager.register_session("session-1", FakeAvatar())
        self.manager.submit(payload("first"))
        self.assertTrue(first_started.wait(1))
        self.manager.submit(payload("second"))

        paused = self.manager.apply_control("session-1", "pause_processing")
        release_first.set()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            snapshot = self.manager.snapshot("session-1")
            if snapshot["active"] is None:
                break
            time.sleep(0.005)

        self.assertEqual(paused["status"], "paused")
        self.assertIsNone(snapshot["active"])
        self.assertEqual(len(snapshot["waiting"]), 1)
        self.assertFalse(second_started.wait(0.05))
        resumed = self.manager.apply_control("session-1", "resume_processing")
        self.assertEqual(resumed["status"], "resumed")
        self.assertTrue(second_started.wait(1))

    def test_stop_active_signals_cleanup_and_waits_before_next_request(self):
        first_started = threading.Event()
        release_first = threading.Event()
        flushed = threading.Event()
        second_started = threading.Event()
        flush_threads = []
        late_callback_results = []

        def process(_text, _avatar, info):
            if info["_comment_id"] == "first":
                first_started.set()
                release_first.wait(1)
                late_callback_results.append(self.manager.mark_audio_end(
                    "session-1", "simulated", "live-1", "first",
                    info["_comment_request_id"],
                ))
            else:
                second_started.set()
                self.manager.mark_audio_end(
                    "session-1", "simulated", "live-1", "second",
                    info["_comment_request_id"],
                )

        avatar = SimpleNamespace(sessionid="session-1")
        avatar.flush_talk = lambda: (flush_threads.append(threading.current_thread().name), flushed.set())
        self.manager.close()
        self.manager = CommentQueueManager(processor=process, audio_timeout=2)
        self.manager.register_session("session-1", avatar)
        first = self.manager.submit(payload("first"))
        self.assertTrue(first_started.wait(1))
        self.manager.submit(payload("second"))

        stopped = self.manager.apply_control(
            "session-1", "stop_speaking", first["request_id"]
        )
        immediate_snapshot = self.manager.snapshot("session-1")
        self.assertEqual(stopped["status"], "stopping")
        self.assertTrue(immediate_snapshot["blocked"])
        self.assertEqual(
            immediate_snapshot["active"]["request_id"], first["request_id"]
        )
        self.assertEqual(immediate_snapshot["active"]["status"], "stopping")
        self.assertTrue(flushed.wait(1))
        self.assertNotIn(threading.current_thread().name, flush_threads)
        self.assertFalse(second_started.wait(0.05))

        release_first.set()
        self.assertTrue(second_started.wait(1))
        self.assertEqual(late_callback_results, [False])
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            stopped_record = self.manager.get_by_request_id("session-1", first["request_id"])
            if stopped_record["status"] == "cancelled":
                break
            time.sleep(0.005)
        self.assertEqual(stopped_record["status"], "cancelled")

    def test_stop_rejects_stale_or_non_active_request(self):
        waiting = self.manager.submit(payload("waiting"))

        stale = self.manager.apply_control("session-1", "stop_speaking", "old-request")
        not_active = self.manager.apply_control(
            "session-1", "stop_speaking", waiting["request_id"]
        )

        self.assertEqual(stale, {"status": "error", "error": "request_not_found"})
        self.assertEqual(not_active, {"status": "error", "error": "request_not_active"})

    def test_late_agent_result_cannot_update_cancelled_or_successor_comment(self):
        first_started = threading.Event()
        release_first = threading.Event()
        second_completed = threading.Event()

        def process(text, _avatar, info):
            if text == "first question":
                first_started.set()
                release_first.wait(1)
                info["_on_agent_response"]("late first answer", ["FIRST"], "ok")
                return
            info["_on_agent_response"]("second answer", ["SECOND"], "ok")
            self.manager.mark_audio_end(
                "session-1", "simulated", "live-1", "second",
                info["_comment_request_id"],
            )
            second_completed.set()

        avatar = SimpleNamespace(sessionid="session-1", flush_talk=lambda: None)
        self.manager.close()
        self.manager = CommentQueueManager(processor=process, audio_timeout=2)
        self.manager.register_session("session-1", avatar)
        first = self.manager.submit(payload("first", "first question"))
        self.assertTrue(first_started.wait(1))
        second = self.manager.submit(payload("second", "second question"))

        stopped = self.manager.apply_control(
            "session-1", "stop_speaking", first["request_id"]
        )
        self.assertEqual(stopped["status"], "stopping")
        release_first.set()
        self.assertTrue(second_completed.wait(1))

        first_record = self.manager.get_by_request_id("session-1", first["request_id"])
        second_record = self.manager.get_by_request_id("session-1", second["request_id"])
        self.assertEqual(first_record["status"], "cancelled")
        self.assertNotIn("answer", first_record)
        self.assertEqual(second_record["answer"], "second answer")
        self.assertEqual(second_record["product_ids"], ["SECOND"])
        self.assertEqual(second_record["agent_status"], "ok")

    def test_failed_flush_remains_blocked_and_snapshot_hides_provider_exception(self):
        started = threading.Event()
        release_processor = threading.Event()
        late_callback_results = []

        def process(_text, _avatar, info):
            started.set()
            release_processor.wait(1)
            late_callback_results.append(self.manager.mark_audio_end(
                "session-1", "simulated", "live-1", "active",
                info["_comment_request_id"],
            ))

        def fail_flush():
            raise RuntimeError("sensitive raw provider detail")

        avatar = SimpleNamespace(sessionid="session-1", flush_talk=fail_flush)
        self.manager.close()
        self.manager = CommentQueueManager(processor=process, audio_timeout=2)
        self.manager.register_session("session-1", avatar)
        active = self.manager.submit(payload("active"))
        self.assertTrue(started.wait(1))
        self.manager.submit(payload("waiting"))

        stopping = self.manager.apply_control(
            "session-1", "stop_speaking", active["request_id"]
        )
        deadline = time.monotonic() + 1
        snapshot = None
        while time.monotonic() < deadline:
            snapshot = self.manager.snapshot("session-1")
            if snapshot and snapshot["cleanup_error"]:
                break
            time.sleep(0.005)

        self.assertEqual(stopping["status"], "stopping")
        self.assertIsNotNone(snapshot)
        self.assertTrue(snapshot["blocked"])
        self.assertEqual(snapshot["cleanup_error"], "audio cleanup failed")
        self.assertEqual(snapshot["waiting"], [])
        self.assertNotIn("sensitive raw provider detail", repr(snapshot))
        blocked = self.manager.submit(payload("after-failure"))
        self.assertEqual(blocked["status"], "full")
        self.assertFalse(blocked.get("retryable", True))
        release_processor.set()
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and not late_callback_results:
            time.sleep(0.005)
        self.assertEqual(late_callback_results, [False])

    def test_detached_session_cancels_waiting_and_disappears_from_snapshot(self):
        waiting = self.manager.submit(payload("waiting"))

        self.manager.unregister_session("session-1")

        self.assertIsNone(self.manager.snapshot("session-1"))
        self.assertIsNone(self.manager.get_by_request_id("session-1", waiting["request_id"]))
        self.assertEqual(
            self.manager.apply_control("session-1", "resume_intake"),
            {"status": "error", "error": "session_not_found"},
        )


if __name__ == "__main__":
    unittest.main()
