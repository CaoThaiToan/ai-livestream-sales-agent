import threading
import time
import unittest

from server.comment_queue import CommentQueueManager


def comment(comment_id="first", **changes):
    item = {
        "sessionid": "session-1",
        "source": "simulated",
        "live_id": "live-1",
        "comment_id": comment_id,
        "text": "Xin tư vấn chuột",
        "created_at": "2026-11-30T09:00:00+07:00",
    }
    return {**item, **changes}


class Avatar:
    sessionid = "session-1"


class CommentLifecycleTests(unittest.TestCase):
    def manager(self, processor=lambda *_: None, avatar=None, **options):
        manager = CommentQueueManager(processor=processor, **options)
        manager.register_session("session-1", avatar or Avatar())
        self.addCleanup(manager.close)
        return manager

    def wait_status(self, manager, comment_id, expected, timeout=1):
        deadline = time.monotonic() + timeout
        result = None
        while time.monotonic() < deadline:
            result = manager.get("session-1", "simulated", "live-1", comment_id)
            if result and result["status"] == expected:
                return result
            time.sleep(0.002)
        self.fail(f"Expected {comment_id} status {expected!r}; got {result!r}")

    def complete(self, manager, record):
        return manager.mark_audio_end(
            "session-1", "simulated", "live-1", record["comment_id"], record["request_id"]
        )

    def test_created_at_requires_a_timezone_aware_timestamp(self):
        manager = self.manager()
        for timestamp in ("2026-11-30", "2026-11-30T09:00:00", "not-a-date"):
            with self.subTest(timestamp=timestamp):
                result = manager.submit(comment(created_at=timestamp))
                self.assertEqual(result["status"], "invalid")
        for index, timestamp in enumerate(("2026-11-30T09:00:00Z", "2026-11-30T09:00:00-05:00")):
            with self.subTest(timestamp=timestamp):
                result = manager.submit(comment(str(index), created_at=timestamp))
                self.assertEqual(result["status"], "accepted")

    def test_audio_end_cannot_complete_a_waiting_comment(self):
        manager = CommentQueueManager(processor=lambda *_: None)
        self.addCleanup(manager.close)
        manager.register_session("session-1", Avatar(), start_worker=False)
        record = manager.submit(comment())["record"]

        self.assertFalse(self.complete(manager, record))
        self.assertEqual(manager.get_by_request_id("session-1", record["request_id"])["status"], "waiting")

    def test_next_comment_waits_for_audio_end_after_processor_returns(self):
        first_processed = threading.Event()
        second_processed = threading.Event()

        def process(_text, _avatar, info):
            (first_processed if info["_comment_id"] == "first" else second_processed).set()

        manager = self.manager(processor=process)
        first = manager.submit(comment())["record"]
        manager.submit(comment("second"))
        self.assertTrue(first_processed.wait(1))
        self.wait_status(manager, "first", "enqueued")
        self.assertFalse(second_processed.wait(0.03))
        self.assertFalse(manager.mark_audio_end("session-1", "simulated", "live-1", "first", "wrong-request"))
        self.assertFalse(second_processed.wait(0.03))

        self.assertTrue(self.complete(manager, first))
        self.assertTrue(second_processed.wait(1))

    def test_stale_audio_end_cannot_complete_reused_key_after_history_pruning(self):
        manager = self.manager(history_size=2)
        first = None
        for comment_id in ("first", "second", "third"):
            record = manager.submit(comment(comment_id))["record"]
            first = first or record
            self.wait_status(manager, comment_id, "enqueued")
            self.assertTrue(self.complete(manager, record))

        replacement = manager.submit(comment())["record"]
        self.assertNotEqual(replacement["request_id"], first["request_id"])
        self.wait_status(manager, "first", "enqueued")
        self.assertFalse(self.complete(manager, first))
        self.assertEqual(manager.get_by_request_id("session-1", replacement["request_id"])["status"], "enqueued")
        self.assertTrue(self.complete(manager, replacement))

    def test_timeout_cancels_before_flush_and_flush_finishes_before_next_comment(self):
        supplied = {}
        flushing = threading.Event()
        release_flush = threading.Event()
        next_started = threading.Event()
        observations = []

        class FlushingAvatar(Avatar):
            def flush_talk(self):
                observations.append(supplied["first"]["_cancel_event"].is_set())
                flushing.set()
                release_flush.wait(1)

        def process(_text, _avatar, info):
            supplied[info["_comment_id"]] = info
            if info["_comment_id"] == "second":
                next_started.set()
                manager.mark_audio_end("session-1", "simulated", "live-1", "second", info["_comment_request_id"])

        manager = self.manager(processor=process, avatar=FlushingAvatar(), audio_timeout=0.05)
        self.addCleanup(release_flush.set)
        manager.submit(comment())
        manager.submit(comment("second"))

        self.assertTrue(flushing.wait(1))
        self.assertEqual(observations, [True])
        self.assertFalse(next_started.is_set())
        self.assertEqual(self.wait_status(manager, "first", "failed")["error"], "audio end timeout")
        release_flush.set()
        self.assertTrue(next_started.wait(1))

    def test_speech_failure_callback_cancels_audio_and_unblocks_fifo(self):
        supplied = {}
        processed = threading.Event()
        next_started = threading.Event()
        flush_observations = []

        class FlushingAvatar(Avatar):
            def flush_talk(self):
                flush_observations.append(supplied["first"]["_cancel_event"].is_set())

        def process(_text, _avatar, info):
            supplied[info["_comment_id"]] = info
            if info["_comment_id"] == "first":
                processed.set()
            else:
                next_started.set()

        manager = self.manager(processor=process, avatar=FlushingAvatar())
        first = manager.submit(comment())["record"]
        manager.submit(comment("second"))
        self.assertTrue(processed.wait(1))
        callback = supplied["first"].get("_on_speech_error")
        self.assertTrue(callable(callback), "speech pipeline requires a failure callback")

        callback(reason="TTS failed with private provider details")

        failed = self.wait_status(manager, "first", "failed")
        self.assertNotIn("private provider", failed["error"])
        self.assertTrue(supplied["first"]["_cancel_event"].is_set())
        self.assertTrue(next_started.wait(1))
        self.assertEqual(flush_observations, [True])
        callback("late error after next comment started")
        self.assertEqual(manager.get_by_request_id("session-1", first["request_id"])["status"], "failed")
        self.assertEqual(len(flush_observations), 1)

    def test_processor_exception_is_private_and_does_not_stall_next_comment(self):
        supplied = {}
        next_started = threading.Event()

        def process(_text, _avatar, info):
            supplied[info["_comment_id"]] = info
            if info["_comment_id"] == "first":
                raise RuntimeError("private API credential detail")
            next_started.set()

        manager = self.manager(processor=process)
        manager.submit(comment())
        manager.submit(comment("second"))

        failed = self.wait_status(manager, "first", "failed")
        self.assertNotIn("credential", failed["error"])
        self.assertTrue(supplied["first"]["_cancel_event"].is_set())
        self.assertTrue(next_started.wait(1))

    def test_hung_processor_times_out_without_spawning_more_work_and_close_is_bounded(self):
        started = threading.Event()
        release_processor = threading.Event()
        processor_returned = threading.Event()
        next_started = threading.Event()
        supplied = {}

        def process(_text, _avatar, info):
            supplied[info["_comment_id"]] = info
            if info["_comment_id"] == "first":
                started.set()
                release_processor.wait(2)
                processor_returned.set()
            else:
                next_started.set()

        manager = self.manager(processor=process, audio_timeout=0.05)
        self.addCleanup(release_processor.set)
        manager.submit(comment())
        self.assertTrue(started.wait(1))
        manager.submit(comment("second"))
        state = manager._sessions["session-1"]
        waiting = state.records[("simulated", "live-1", "second")]

        self.wait_status(manager, "first", "failed", timeout=0.5)
        self.assertTrue(supplied["first"]["_cancel_event"].is_set())
        self.assertFalse(next_started.is_set())
        self.assertEqual(manager.submit(comment("third"))["status"], "full")
        before_close = time.monotonic()
        manager.close()
        self.assertLess(time.monotonic() - before_close, 0.5)
        self.assertFalse(state.worker.is_alive())
        self.assertEqual(waiting.status, "cancelled")
        release_processor.set()
        self.assertTrue(processor_returned.wait(1))
        self.assertFalse(next_started.is_set())

    def test_hung_processor_must_return_before_queued_comment_can_resume(self):
        started = threading.Event()
        release_processor = threading.Event()
        next_started = threading.Event()
        first_info = {}

        def process(_text, _avatar, info):
            if info["_comment_id"] == "first":
                first_info.update(info)
                started.set()
                release_processor.wait(2)
            else:
                next_started.set()

        manager = self.manager(processor=process, audio_timeout=0.05)
        self.addCleanup(release_processor.set)
        manager.submit(comment())
        self.assertTrue(started.wait(1))
        manager.submit(comment("second"))
        self.wait_status(manager, "first", "failed", timeout=0.5)
        self.assertFalse(next_started.is_set())
        release_processor.set()
        self.assertTrue(next_started.wait(1))
        self.assertTrue(first_info["_cancel_event"].is_set())

    def test_closed_manager_and_retired_avatar_cannot_restart_workers(self):
        retired = Avatar()
        manager = self.manager(avatar=retired)
        manager.unregister_session("session-1")
        self.assertFalse(manager.register_session("session-1", retired))
        self.assertEqual(manager.submit(comment())["status"], "invalid")
        manager.close()
        self.assertFalse(manager.register_session("session-2", Avatar()))
        self.assertEqual(manager.submit(comment(sessionid="session-2"))["status"], "invalid")

    def test_new_avatar_can_reuse_session_id_without_accepting_stale_callbacks(self):
        supplied = []

        def process(_text, _avatar, info):
            supplied.append(info)

        retired = Avatar()
        manager = self.manager(processor=process, avatar=retired)
        old_record = manager.submit(comment())["record"]
        self.wait_status(manager, "first", "enqueued")
        old_info = supplied[0]
        manager.unregister_session("session-1")

        self.assertTrue(manager.register_session("session-1", Avatar()))
        self.assertFalse(manager.register_session("session-1", retired))
        current = manager.submit(comment())["record"]
        self.wait_status(manager, "first", "enqueued")
        self.assertNotEqual(current["request_id"], old_record["request_id"])
        self.assertFalse(self.complete(manager, old_record))
        old_info["_on_speech_error"]("late failure from retired avatar")
        self.assertEqual(manager.get_by_request_id("session-1", current["request_id"])["status"], "enqueued")
        self.assertTrue(old_info["_cancel_event"].is_set())
        self.assertTrue(self.complete(manager, current))

    def test_close_cancels_late_processor_output_even_after_audio_end(self):
        audio_ended = threading.Event()
        release_processor = threading.Event()
        processor_returned = threading.Event()
        supplied = {}
        delivered = []

        def process(_text, _avatar, info):
            supplied.update(info)
            manager.mark_audio_end("session-1", "simulated", "live-1", "first", info["_comment_request_id"])
            audio_ended.set()
            release_processor.wait(2)
            if not info["_cancel_event"].is_set():
                delivered.append("late output")
            processor_returned.set()

        manager = self.manager(processor=process)
        self.addCleanup(release_processor.set)
        manager.submit(comment())
        self.assertTrue(audio_ended.wait(1))
        self.assertTrue(manager.has_pending("session-1"))

        manager.close()

        self.assertTrue(supplied["_cancel_event"].is_set())
        self.assertFalse(manager.has_pending("session-1"))
        release_processor.set()
        self.assertTrue(processor_returned.wait(1))
        self.assertEqual(delivered, [])

    def test_flush_failure_cancels_waiting_records_and_keeps_session_blocked(self):
        next_started = threading.Event()

        class FailingAvatar(Avatar):
            def flush_talk(self):
                raise RuntimeError("private flush error")

        def process(_text, _avatar, info):
            if info["_comment_id"] == "second":
                next_started.set()

        manager = self.manager(processor=process, avatar=FailingAvatar(), audio_timeout=0.03)
        manager.submit(comment())
        manager.submit(comment("second"))

        self.wait_status(manager, "first", "failed")
        waiting = self.wait_status(manager, "second", "cancelled")
        self.assertNotIn("private", waiting["error"])
        self.assertFalse(next_started.is_set())
        self.assertTrue(manager.has_pending("session-1"))
        self.assertNotEqual(manager.submit(comment("third"))["status"], "accepted")


if __name__ == "__main__":
    unittest.main()
