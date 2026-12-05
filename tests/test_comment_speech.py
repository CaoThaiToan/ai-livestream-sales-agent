"""Speech boundary regressions without a network or avatar model."""

import asyncio
import io
import json
import threading
import unittest
from fractions import Fraction
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf
from av import AudioFrame

from avatars.base_avatar import BaseAvatar
from llm import llm_response
from server.comment_queue import CommentQueueManager
from server.session_manager import SessionManager
from server.webrtc import PlayerStreamTrack
from tts.edge import EdgeTTS


def wav_bytes(samples):
    buffer = io.BytesIO()
    sf.write(buffer, samples, 16000, format="WAV", subtype="FLOAT")
    return buffer.getvalue()


def synthesis_stream(data=b"", error=None, cancel=None):
    class Communicate:
        def __init__(self, *args):
            pass

        async def stream(self):
            if data:
                yield {"type": "audio", "data": data}
            if cancel is not None:
                cancel.set()
                yield {"type": "audio", "data": data}
            if error is not None:
                raise error

    return Communicate


class AgentSpeechTests(unittest.TestCase):
    def test_comment_agent_error_reports_failure_without_speaking_fallback(self):
        delivered, failures = [], []
        avatar = SimpleNamespace(sessionid="s", put_msg_txt=lambda *a: delivered.append(a))
        metadata = {"_on_speech_error": failures.append}
        with patch('llm.answer_question_with_trace', return_value=({
            "status": "error", "answer": "Vui lòng thử lại.", "product_ids": [],
        }, {})):
            llm_response("question", avatar, metadata)
        self.assertEqual(delivered, [])
        self.assertEqual(len(failures), 1)

    def test_comment_agent_exception_reports_failure_without_speaking_fallback(self):
        delivered, failures = [], []
        avatar = SimpleNamespace(sessionid="s", put_msg_txt=lambda *a: delivered.append(a))
        with patch('llm.answer_question_with_trace', side_effect=RuntimeError("offline")):
            llm_response("question", avatar, {"_on_speech_error": failures.append})
        self.assertEqual(delivered, [])
        self.assertEqual(len(failures), 1)

    def test_comment_empty_answer_reports_failure(self):
        failures = []
        avatar = SimpleNamespace(sessionid="s", put_msg_txt=lambda *_: self.fail("empty speech"))
        with patch('llm.answer_question_with_trace', return_value=({"status": "ok", "answer": "  "}, {})):
            llm_response("question", avatar, {"_on_speech_error": failures.append})
        self.assertEqual(len(failures), 1)

    def test_already_cancelled_comment_does_not_start_agent(self):
        cancellation = threading.Event()
        cancellation.set()
        started = []
        with patch('llm.answer_question_with_trace', side_effect=lambda *_, **kwargs: started.append(True)):
            llm_response("question", SimpleNamespace(), {"_cancel_event": cancellation})
        self.assertEqual(started, [])

    def test_legacy_agent_exception_still_speaks_fallback(self):
        delivered = []
        avatar = SimpleNamespace(sessionid="s", put_msg_txt=lambda *a: delivered.append(a))
        with patch('llm.answer_question_with_trace', side_effect=RuntimeError("offline")):
            llm_response("question", avatar, {"case": "legacy"})
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0][1], {"case": "legacy"})

    def test_agent_failure_releases_comment_queue_without_audio_timeout(self):
        delivered = threading.Event()
        messages = []
        avatar = SimpleNamespace(
            sessionid="s", flush_talk=lambda: None,
            put_msg_txt=lambda *args: (messages.append(args), delivered.set()),
        )
        manager = CommentQueueManager(audio_timeout=30)
        self.addCleanup(manager.close)
        with patch('llm.answer_question_with_trace', side_effect=[
            ({"status": "error", "answer": "Không thể trả lời."}, {}),
            ({"status": "ok", "answer": "Đã tiếp tục."}, {}),
        ]):
            manager.register_session("s", avatar)
            first = manager.submit(comment_payload("first"))
            manager.submit(comment_payload("second"))
            self.assertTrue(delivered.wait(1), "agent failure held the queue until audio timeout")
        self.assertEqual([text for text, _ in messages], ["Đã tiếp tục."])
        self.assertEqual(manager.get_by_request_id("s", first["request_id"])["status"], "failed")


def comment_payload(comment_id):
    return {"sessionid": "s", "source": "replay", "live_id": "live",
            "comment_id": comment_id, "text": comment_id,
            "created_at": "2026-12-01T09:00:00+07:00"}


class TTSSpeechTests(unittest.TestCase):
    def setUp(self):
        self.frames, self.failures = [], []
        self.tts = EdgeTTS(
            SimpleNamespace(fps=25, REF_FILE="vi-VN-HoaiMyNeural"),
            SimpleNamespace(put_audio_frame=lambda *args: self.frames.append(args)),
        )

    def synthesize(self, data=b"", error=None, metadata=None, cancel=None):
        metadata = metadata if metadata is not None else {"_on_speech_error": self.failures.append}
        with patch("tts.edge.edge_tts.Communicate", synthesis_stream(data, error, cancel)):
            self.tts.txt_to_audio(("Xin chào.", metadata))

    def test_no_audio_reports_failure_and_clears_buffer(self):
        self.synthesize()
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")

    def test_decoded_empty_audio_reports_failure_without_enqueue(self):
        self.synthesize(wav_bytes(np.zeros(0, dtype=np.float32)))
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")

    def test_synthesis_exception_reports_failure(self):
        self.synthesize(error=RuntimeError("offline"))
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])

    def test_partial_comment_audio_reports_failure_without_enqueuing_audio(self):
        self.synthesize(wav_bytes(np.full(640, 0.25, dtype=np.float32)), RuntimeError("partial"))
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")

    def test_decode_error_reports_failure_without_killing_worker(self):
        self.synthesize(b"invalid audio")
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")
        self.synthesize(wav_bytes(np.full(320, 0.25, dtype=np.float32)))
        self.assertEqual(len(self.frames), 1)

    def test_cancelled_request_clears_previous_input_bytes(self):
        cancel = threading.Event()
        cancel.set()
        self.tts.input_stream.write(b"old request")
        self.synthesize(metadata={"_cancel_event": cancel, "_on_speech_error": self.failures.append})
        self.assertEqual(self.tts.input_stream.getvalue(), b"")
        self.assertEqual(self.frames, [])
        self.assertEqual(self.failures, [])

    def test_cancel_during_synthesis_suppresses_frames_and_cleans_buffer(self):
        cancel = threading.Event()
        with self.assertNoLogs("asyncio", level="ERROR"):
            self.synthesize(
                wav_bytes(np.full(640, 0.25, dtype=np.float32)), cancel=cancel,
                metadata={"_cancel_event": cancel, "_on_speech_error": self.failures.append},
            )
        self.assertEqual(self.frames, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")
        self.assertEqual(self.failures, [])

    def test_one_frame_emits_end_and_audio_start_marker(self):
        self.synthesize(wav_bytes(np.full(320, 0.25, dtype=np.float32)))
        self.assertEqual(len(self.frames), 1)
        self.assertEqual(self.frames[0][1]["status"], "end")
        self.assertTrue(self.frames[0][1].get("audio_start"))
        self.assertEqual(self.failures, [])

    def test_subchunk_audio_is_preserved_and_padded_to_one_completed_frame(self):
        samples = np.linspace(-0.25, 0.25, 117, dtype=np.float32)
        self.synthesize(wav_bytes(samples))
        self.assertEqual(len(self.frames), 1)
        frame, event = self.frames[0]
        self.assertEqual(frame.shape, (320,))
        np.testing.assert_allclose(frame[:117], samples)
        np.testing.assert_array_equal(frame[117:], np.zeros(203))
        self.assertEqual(event["status"], "end")
        self.assertTrue(event.get("audio_start"))

    def test_final_partial_frame_preserves_tail_and_signals_end(self):
        samples = np.linspace(-0.25, 0.25, 641, dtype=np.float32)
        self.synthesize(wav_bytes(samples))
        self.assertEqual(len(self.frames), 3)
        self.assertEqual([event.get("status") for _, event in self.frames], ["start", None, "end"])
        np.testing.assert_allclose(np.concatenate([frame for frame, _ in self.frames])[:641], samples)
        self.assertEqual(self.frames[-1][0][1:].tolist(), [0.0] * 319)

    def test_cancellation_after_first_enqueue_stops_remaining_frames(self):
        cancel = threading.Event()
        def put_audio(frame, metadata):
            self.frames.append((frame, metadata))
            cancel.set()
        self.tts.parent.put_audio_frame = put_audio
        self.synthesize(wav_bytes(np.full(1280, 0.25, dtype=np.float32)), metadata={
            "_cancel_event": cancel, "_on_speech_error": self.failures.append,
        })
        self.assertEqual(len(self.frames), 1)
        self.assertIs(self.frames[0][1]["_cancel_event"], cancel)
        self.assertEqual(self.failures, [])
        self.assertEqual(self.tts.input_stream.getvalue(), b"")

    def test_tts_failure_releases_comment_queue_without_audio_timeout(self):
        received = threading.Event()
        sent = []
        avatar = SimpleNamespace(sessionid="s", flush_talk=lambda: None,
                                 send_msg=lambda value: (sent.append(value), received.set()))
        self.tts.parent = SimpleNamespace(put_audio_frame=lambda frame, metadata: BaseAvatar.notify(avatar, metadata))
        manager = CommentQueueManager(processor=lambda text, _, metadata: self.tts.txt_to_audio((text, metadata)),
                                      audio_timeout=30)
        self.addCleanup(manager.close)
        audio = wav_bytes(np.full(117, 0.25, dtype=np.float32))
        class Communicate:
            def __init__(self, text, *_):
                self.text = text
            async def stream(self):
                if self.text == "second":
                    yield {"type": "audio", "data": audio}
        with patch("tts.edge.edge_tts.Communicate", Communicate):
            manager.register_session("s", avatar)
            first = manager.submit(comment_payload("first"))
            second = manager.submit(comment_payload("second"))
            self.assertTrue(received.wait(1), "TTS failure held the queue until audio timeout")
        self.assertEqual(manager.get_by_request_id("s", first["request_id"])["status"], "failed")
        self.assertEqual(manager.get_by_request_id("s", second["request_id"])["status"], "completed")
        self.assertEqual(json.loads(sent[0])["request_id"], second["request_id"])


class NotificationTests(unittest.TestCase):
    def test_end_requires_request_id_and_preserves_internal_frame_metadata(self):
        sent, completed = [], []
        manager = SimpleNamespace(mark_audio_end=lambda *args: completed.append(args))
        avatar = SimpleNamespace(sessionid="s", _comment_queue_manager=manager, send_msg=sent.append)
        callback = lambda _: None
        event = {"status": "end", "_comment_source": "replay", "_comment_live_id": "live",
                 "_comment_id": "comment", "_comment_request_id": "request",
                 "_on_speech_error": callback, "_cancel_event": threading.Event(),
                 "_future_internal": object(), "_timing": {"request_id": "request", "started_at": 1.0}}
        BaseAvatar.notify(avatar, event)
        self.assertEqual(completed, [("s", "replay", "live", "comment", "request")])
        public = json.loads(sent[0])
        self.assertEqual(public, {"status": "end", "request_id": "request", "comment_id": "comment"})
        self.assertIs(event["_on_speech_error"], callback)
        self.assertIn("_timing", event)

    def test_end_without_comment_request_id_cannot_complete_record(self):
        completed = []
        avatar = SimpleNamespace(sessionid="s", send_msg=lambda _: None,
                                 _comment_queue_manager=SimpleNamespace(
                                     mark_audio_end=lambda *args: completed.append(args)))
        BaseAvatar.notify(avatar, {"status": "end", "_comment_id": "c"})
        self.assertEqual(completed, [])

    def test_cancelled_end_cannot_notify_or_complete_record(self):
        completed, sent = [], []
        cancel = threading.Event()
        cancel.set()
        avatar = SimpleNamespace(sessionid="s", send_msg=sent.append,
                                 _comment_queue_manager=SimpleNamespace(
                                     mark_audio_end=lambda *args: completed.append(args)))
        BaseAvatar.notify(avatar, {"status": "end", "_comment_request_id": "r", "_cancel_event": cancel})
        self.assertEqual(completed, [])
        self.assertEqual(sent, [])

    def test_session_removal_unregisters_even_without_quit_event(self):
        removed = []
        avatar = SimpleNamespace(_comment_queue_manager=SimpleNamespace(unregister_session=removed.append))
        manager = object.__new__(SessionManager)
        manager.sessions = {"s": avatar}
        manager.remove_session("s")
        self.assertEqual(removed, ["s"])
        self.assertEqual(manager.sessions, {})

    def test_session_removal_stops_avatar_even_if_unregister_raises(self):
        quit_event = threading.Event()
        flushed = []
        def fail_unregister(_):
            raise RuntimeError("queue cleanup failed")
        avatar = SimpleNamespace(
            _comment_queue_manager=SimpleNamespace(unregister_session=fail_unregister),
            quit_event=quit_event, flush_talk=lambda: flushed.append(True),
        )
        manager = object.__new__(SessionManager)
        manager.sessions = {"s": avatar}
        with self.assertLogs("utils.logger", level="ERROR"):
            manager.remove_session("s")
        self.assertEqual(flushed, [True])
        self.assertTrue(quit_event.is_set())

    def test_nested_metadata_excludes_internal_callbacks_and_cancellation(self):
        sent = []
        callback = lambda _: None
        extra = {"voice": "vi", "_private": "secret", "callback": callback,
                 "cancel": threading.Event()}
        event = {"status": "start", "tts": extra}
        BaseAvatar.notify(SimpleNamespace(send_msg=sent.append), event)
        self.assertEqual(json.loads(sent[0]), {"status": "start", "tts": {"voice": "vi"}})
        self.assertIs(event["tts"]["callback"], callback)


class TrackCancellationTests(unittest.IsolatedAsyncioTestCase):
    async def test_audio_cancelled_after_enqueue_is_discarded_before_play(self):
        cancel = threading.Event()
        notified = []
        track = PlayerStreamTrack(SimpleNamespace(_start=lambda _: None, notify=notified.append), "audio")
        stale = AudioFrame(format="s16", layout="mono", samples=320)
        current = AudioFrame(format="s16", layout="mono", samples=320)
        track._queue.put((stale, {"status": "end", "_cancel_event": cancel}))
        track._queue.put((current, {"status": "start", "comment_id": "current"}))
        cancel.set()
        result = await asyncio.wait_for(track.recv(), 1)
        self.assertIs(result, current)
        self.assertEqual(notified, [{"status": "start", "comment_id": "current"}])

    async def test_cancellation_during_timestamp_wait_is_discarded(self):
        cancel = threading.Event()
        notified = []
        track = PlayerStreamTrack(SimpleNamespace(_start=lambda _: None, notify=notified.append), "audio")
        stale = AudioFrame(format="s16", layout="mono", samples=320)
        current = AudioFrame(format="s16", layout="mono", samples=320)
        track._queue.put((stale, {"status": "end", "_cancel_event": cancel}))
        track._queue.put((current, {"status": "start"}))
        async def timestamp():
            cancel.set()
            return 0, Fraction(1, 16000)
        track.next_timestamp = timestamp
        result = await asyncio.wait_for(track.recv(), 1)
        self.assertIs(result, current)
        self.assertEqual(notified, [{"status": "start"}])

    async def test_one_frame_end_logs_first_server_audio(self):
        import time
        metadata = {"status": "end", "audio_start": True,
                    "_timing": {"request_id": "short", "started_at": time.perf_counter()}}
        track = PlayerStreamTrack(SimpleNamespace(_start=lambda _: None, notify=lambda _: None), "audio")
        track._queue.put((AudioFrame(format="s16", layout="mono", samples=320), metadata))
        with self.assertLogs("utils.logger", level="INFO") as logs:
            await track.recv()
        self.assertIn("stage=server_audio_start ", "\n".join(logs.output))
