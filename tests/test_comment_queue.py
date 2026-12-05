import threading
import time
import unittest
import asyncio
import io
import json
from unittest.mock import patch

import numpy as np
import soundfile as sf

from avatars.base_avatar import BaseAvatar
from collectors.contracts import CaptureEvent
from collectors.normalize import canonicalize
from llm import llm_response
from server.comment_queue import CommentQueueManager
from server.routes import api_comment, api_comment_status
from server.session_manager import SessionManager
from tts.edge import EdgeTTS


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


class CommentQueueTests(unittest.TestCase):
    def test_native_source_is_isolated_by_sid_room_and_source_with_same_duplicate_contract(self):
        manager = CommentQueueManager(processor=lambda *args: None)
        self.addCleanup(manager.close)
        manager.register_session("session-1", FakeAvatar(), start_worker=False)
        manager.register_session("session-2", FakeAvatar(), start_worker=False)
        native = canonicalize(CaptureEvent(
            capture_id="capture-1", platform="tiktok", native_live_id="live-1",
            native_comment_id="c1", raw_text=" Xin tư vấn chuột ",
            received_at="2026-12-06T09:00:00+07:00", platform_created_at=None,
            collector_version="tiktok-capture/1;TikTokLive/7.0.1"), "session-1")
        first = manager.submit(native)
        self.assertEqual(first["status"], "accepted")
        duplicate = manager.submit(native)
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertEqual(duplicate["request_id"], first["request_id"])
        for change in ({"sessionid": "session-2"}, {"live_id": "other-room"},
                       {"source": "simulated"}, {"source": "replay"}, {"comment_id": "new"}):
            with self.subTest(change=change):
                self.assertEqual(manager.submit({**native, **change})["status"], "accepted")
        for change in ({"sessionid": "missing"}, {"source": "facebook"},
                       {"source": "youtube"}, {"text": "x" * 501}, {"raw_text": "private"}):
            with self.subTest(change=change):
                self.assertEqual(manager.submit({**native, **change})["status"], "invalid")

    def test_native_source_preserves_ten_waiter_limit(self):
        manager = CommentQueueManager(processor=lambda *args: None)
        self.addCleanup(manager.close)
        manager.register_session("session-1", FakeAvatar(), start_worker=False)
        for index in range(10):
            self.assertEqual(manager.submit({**payload(str(index)), "source": "tiktok"})["status"], "accepted")
        self.assertEqual(manager.submit({**payload("full"), "source": "tiktok"})["status"], "full")

    def test_accepts_comment_and_rejects_exact_duplicate(self):
        calls = []
        manager = CommentQueueManager(processor=lambda text, avatar, info: calls.append(text))
        manager.register_session("session-1", FakeAvatar(), start_worker=False)

        first = manager.submit(payload())
        duplicate = manager.submit(payload())

        self.assertEqual(first["status"], "accepted")
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertEqual(duplicate["request_id"], first["request_id"])
        self.assertEqual(calls, [])
        manager.close()

    def test_same_text_with_new_comment_id_is_accepted(self):
        manager = CommentQueueManager(processor=lambda *args: None)
        manager.register_session("session-1", FakeAvatar(), start_worker=False)

        first = manager.submit(payload("c1", "cùng nội dung"))
        second = manager.submit(payload("c2", "cùng nội dung"))

        self.assertEqual(first["status"], "accepted")
        self.assertEqual(second["status"], "accepted")
        self.assertNotEqual(first["request_id"], second["request_id"])
        manager.close()

    def test_rejects_empty_missing_and_over_limit_text(self):
        manager = CommentQueueManager()
        manager.register_session("session-1", FakeAvatar(), start_worker=False)

        for item in (
            payload(text="   "),
            {k: v for k, v in payload().items() if k != "comment_id"},
            payload(text="x" * 501),
        ):
            self.assertEqual(manager.submit(item)["status"], "invalid")
        manager.close()

    def test_rejects_unexpected_fields_and_oversized_http_payloads(self):
        manager = CommentQueueManager()
        manager.register_session("session-1", FakeAvatar(), start_worker=False)
        self.assertEqual(manager.submit({**payload(), "admin": True})["status"], "invalid")
        manager.close()

        request = _MockRequest(payload(), {"comment_queue_manager": None}, content_length=8193)
        response = asyncio.run(api_comment(request))
        self.assertEqual(response.status, 413)

    def test_returns_full_when_ten_items_are_waiting(self):
        manager = CommentQueueManager()
        manager.register_session("session-1", FakeAvatar(), start_worker=False)

        for index in range(10):
            self.assertEqual(manager.submit(payload(f"c{index}"))["status"], "accepted")
        self.assertEqual(manager.submit(payload("c10"))["status"], "full")
        manager.close()

    def test_unregister_cancels_active_and_waiting_records_and_stops_worker(self):
        started = threading.Event()

        def process(text, avatar, info):
            started.set()

        manager = CommentQueueManager(processor=process, audio_timeout=30)
        manager.register_session("session-1", FakeAvatar())
        manager.submit(payload("active"))
        self.assertTrue(started.wait(1))
        manager.submit(payload("waiting"))
        state = manager._sessions["session-1"]
        active = state.records[("simulated", "live-1", "active")]
        waiting = state.records[("simulated", "live-1", "waiting")]

        manager.unregister_session("session-1")

        self.assertEqual(active.status, "failed")
        self.assertEqual(waiting.status, "cancelled")
        self.assertFalse(state.worker.is_alive())
        self.assertIsNone(manager.get_by_request_id("session-1", active.request_id))
        manager.close()

    def test_worker_processes_comments_in_fifo_order(self):
        calls = []
        finished = threading.Event()

        def process(text, avatar, info):
            comment_id = info["_comment_id"]
            calls.append(comment_id)
            manager.mark_audio_end(
                avatar.sessionid,
                info["_comment_source"],
                info["_comment_live_id"],
                comment_id,
                info["_comment_request_id"],
            )
            if len(calls) == 3:
                finished.set()

        manager = CommentQueueManager(processor=process, audio_timeout=1)
        manager.register_session("session-1", FakeAvatar())
        for index in range(3):
            manager.submit(payload(f"c{index}"))
        self.assertTrue(finished.wait(1))
        self.assertEqual(calls, ["c0", "c1", "c2"])
        manager.close()

    def test_base_avatar_end_event_completes_comment(self):
        fake = FakeAvatar()
        sent = []
        fake.send_msg = sent.append

        def process(text, avatar, info):
            BaseAvatar.notify(avatar, {
                "status": "end",
                "_comment_source": info["_comment_source"],
                "_comment_live_id": info["_comment_live_id"],
                "_comment_id": info["_comment_id"],
                "_comment_request_id": info["_comment_request_id"],
            })

        manager = CommentQueueManager(processor=process, audio_timeout=1)
        manager.register_session("session-1", fake)
        manager.submit(payload())
        deadline = time.time() + 1
        result = None
        while time.time() < deadline:
            result = manager.get("session-1", "simulated", "live-1", "c1")
            if result and result["status"] == "completed":
                break
            time.sleep(0.005)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(len(sent), 1)
        manager.close()

    def test_cancelled_comment_does_not_enqueue_answer_after_agent_returns(self):
        answer_started = threading.Event()
        finish_answer = threading.Event()
        delivered = []

        def delayed_answer(*_, **kwargs):
            answer_started.set()
            finish_answer.wait(1)
            return {"answer": "Câu trả lời", "product_ids": [], "status": "ok"}, {}

        avatar = FakeAvatar()
        avatar.put_msg_txt = lambda *args: delivered.append(args)
        cancellation = threading.Event()
        with patch('llm.answer_question_with_trace', side_effect=delayed_answer):
            thread = threading.Thread(
                target=llm_response,
                args=("Câu hỏi", avatar, {"_cancel_event": cancellation}),
            )
            thread.start()
            self.assertTrue(answer_started.wait(1))
            cancellation.set()
            finish_answer.set()
            thread.join(1)

        self.assertFalse(thread.is_alive())
        self.assertEqual(delivered, [])

    def test_session_removal_unregisters_comment_queue_before_avatar_cleanup(self):
        order = []

        class Manager:
            def unregister_session(self, sessionid):
                order.append(("unregister", sessionid))

        class Avatar:
            _comment_queue_manager = Manager()
            quit_event = threading.Event()

            def flush_talk(self):
                order.append(("flush", None))

        session_manager = SessionManager.__new__(SessionManager)
        session_manager.sessions = {"session-1": Avatar()}
        session_manager.remove_session("session-1")

        self.assertEqual(order, [("unregister", "session-1"), ("flush", None)])

    def test_single_chunk_tts_emits_audio_end_for_queue_completion(self):
        wav = io.BytesIO()
        sf.write(wav, np.full(320, 0.1, dtype=np.float32), 16000, format="WAV")
        audio_bytes = wav.getvalue()

        class Communicate:
            def __init__(self, *args):
                pass

            async def stream(self):
                yield {"type": "audio", "data": audio_bytes}

        events = []

        class Parent:
            def put_audio_frame(self, _frame, event):
                events.append(event)

        opt = type("Opt", (), {"fps": 25, "REF_FILE": "vi-VN-HoaiMyNeural"})()
        tts = EdgeTTS(opt, Parent())
        with patch("tts.edge.edge_tts.Communicate", Communicate):
            tts.txt_to_audio(("Chào bạn.", {"_comment_id": "short-1"}))

        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["status"], "end")

    def test_cancelled_tts_does_not_enqueue_audio_for_closed_session(self):
        wav = io.BytesIO()
        sf.write(wav, np.full(320, 0.1, dtype=np.float32), 16000, format="WAV")
        audio_bytes = wav.getvalue()

        class Communicate:
            def __init__(self, *args):
                pass

            async def stream(self):
                yield {"type": "audio", "data": audio_bytes}

        frames = []

        class Parent:
            def put_audio_frame(self, frame, event):
                frames.append((frame, event))

        opt = type("Opt", (), {"fps": 25, "REF_FILE": "vi-VN-HoaiMyNeural"})()
        tts = EdgeTTS(opt, Parent())
        cancelled = threading.Event()
        cancelled.set()
        with patch("tts.edge.edge_tts.Communicate", Communicate):
            tts.txt_to_audio(("Câu trả lời cũ.", {"_cancel_event": cancelled}))

        self.assertEqual(frames, [])

    def test_http_endpoint_accepts_comment_and_exposes_status(self):
        fake = FakeAvatar()
        fake.send_msg = lambda _: None
        manager = None

        def process(text, avatar, info):
            manager.mark_audio_end(
                avatar.sessionid,
                info["_comment_source"],
                info["_comment_live_id"],
                info["_comment_id"],
                info["_comment_request_id"],
            )

        manager = CommentQueueManager(processor=process, audio_timeout=1)
        request = _MockRequest(payload(), {"comment_queue_manager": manager})
        with patch("server.routes.get_session", return_value=fake):
            response = asyncio.run(api_comment(request))
        self.assertEqual(response.status, 202)
        accepted = json.loads(response.text)["data"]
        self.assertEqual(accepted["status"], "accepted")
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline:
            record = manager.get_by_request_id("session-1", accepted["request_id"])
            if record["status"] == "completed":
                break
            time.sleep(0.002)

        status_request = _MockRequest(
            {}, {"comment_queue_manager": manager},
            query={"sessionid": "session-1"},
            match_info={"request_id": accepted["request_id"]},
        )
        with patch("server.routes.get_session", return_value=fake):
            status_response = asyncio.run(api_comment_status(status_request))
        self.assertEqual(status_response.status, 200)
        status_data = json.loads(status_response.text)["data"]
        self.assertEqual(status_data["status"], "completed")
        self.assertNotIn("text", status_data)
        manager.close()


class _MockRequest:
    def __init__(self, data, app, query=None, match_info=None, content_length=1024):
        self.data = data
        self.app = app
        self.query = query or {}
        self.match_info = match_info or {}
        self.content_length = content_length
        self.remote = "127.0.0.1"
        self.headers = {}
        self.content = _MockContent(data)

    async def json(self):
        return self.data


class _MockContent:
    def __init__(self, data):
        self.body = json.dumps(data).encode("utf-8")

    async def iter_chunked(self, size):
        for offset in range(0, len(self.body), size):
            yield self.body[offset:offset + size]


if __name__ == "__main__":
    unittest.main()
