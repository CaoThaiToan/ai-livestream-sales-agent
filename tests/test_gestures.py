import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from avatars.base_avatar import AudioFrameData, BaseAvatar
from avatars.gestures import ACTIONS, AVATAR, CLIPS, GesturePlayer, load_gestures, select_gesture
from llm import llm_response
from server.webrtc import HumanPlayer
from tts.base_tts import BaseTTS


def chunk(name, offset=0, total=60, **kwargs):
    return AudioFrameData(
        None, type=0, userdata=dict(_gesture=name, _gesture_timing=(offset, total), **kwargs)
    )


SILENCE = AudioFrameData(None, type=1)


class IntentTests(unittest.TestCase):
    def test_vietnamese_sales_intent(self):
        for question, answer, action in [
            ("xin chào shop!", "Chào bạn", "greet"),
            ("Chào shop, M220 gia bn?", "Dạ, vẫn còn hàng ạ", "price"),
            ("M220 co con hang ko?", "Giá 299 nghìn", "stock"),
            ("Mẫu này còn không?", "", "stock"),
            ("Còn SP001 k?", "", "stock"),
            ("Giá đỡ loại nào tốt?", "", "product"),
            ("Đánh giá M220", "", "product"),
            ("Bảo hành bao nhiêu tháng?", "", "product"),
            ("Tư vấn cho mình", "Giá chỉ 299k", "product"),
            ("", "Mẫu này hiện đã hết hàng", "stock"),
            ("", "Mẫu này 299.000 đồng ạ", "price"),
            ("", "Đây là chuột không dây", "product"),
        ]:
            with self.subTest(question=question, answer=answer):
                self.assertEqual(select_gesture(question, answer), action)
        self.assertEqual(select_gesture("giá?", "Mẫu nào?", "need_clarification"), "clarify")

    def test_specifications_are_not_prices_and_greetings_survive_a_followup(self):
        for question in ("M220 bao nhiêu DPI?", "M220 bn DPI", "Bảo hành bao nhiêu tháng?"):
            self.assertEqual(select_gesture(question, "M220 giá 299 nghìn"), "product")
        self.assertEqual(select_gesture("M220 1000 DPI giá bao nhiêu?", ""), "price")
        self.assertEqual(select_gesture("Xin chào shop", "Chào bạn, bạn cần gì?", "need_clarification"), "greet")
        self.assertEqual(select_gesture("Chào, mẫu này còn hàng?", "", "need_clarification"), "clarify")

    def test_conversational_openings_fit_the_actual_reply(self):
        cases = [
            ("Mình mua r", "Dạ cảm ơn bạn đã ủng hộ shop ạ, bạn có cần hỗ trợ gì thêm không?", "thanks"),
            ("Mình mua trước khi có ưu đãi", "Dạ shop rất tiếc vì trải nghiệm của bạn.", "apology"),
            ("Đổi được không?", "Em xin lỗi anh. Anh cho em xin mã đơn nhé.", "apology"),
            ("1tr060", "Dạ, bạn cho shop xin tên sản phẩm nhé.", "clarify"),
        ]
        for question, reply, name in cases:
            with self.subTest(reply=reply):
                self.assertEqual(select_gesture(question, reply, "need_clarification"), name)
        self.assertEqual(select_gesture("M220 giá bao nhiêu?", "Cảm ơn bạn đã hỏi. Giá 299k."), "price")
        self.assertEqual(select_gesture("M220 còn hàng không?", "Rất tiếc, M220 đã hết hàng."), "stock")

    def test_thumbs_up_requires_an_affirmative_stock_reply(self):
        from avatars.gestures import confirms_stock
        for reply in ["Dạ vẫn còn mười lăm chiếc", "Shop còn hàng", "M220 có sẵn", "Còn 15 cái", "Chuột không dây M220 còn hàng"]:
            self.assertTrue(confirms_stock(reply), reply)
        for reply in ["Không còn hàng", "Tạm hết hàng", "Còn 0 chiếc", "Hết mẫu này, mẫu kia còn hàng",
                      "Bạn muốn biết mẫu nào còn hàng?", "Để shop kiểm tra tồn kho"]:
            self.assertFalse(confirms_stock(reply), reply)

    def test_long_answer_uses_quiet_gaps_to_time_movements(self):
        tts = BaseTTS(SimpleNamespace(fps=25), None)
        audio = np.full(500*tts.chunk, .2, dtype=np.float32)
        for pause in (150, 345):
            audio[(pause-6)*tts.chunk:(pause+6)*tts.chunk] = 0
        timing = tts.gesture_metadata({"_gesture":"clarify"}, audio)
        breaks = timing["_gesture_breaks"]
        self.assertEqual((breaks[0], breaks[-1], len(breaks)), (0, 500, 4))
        self.assertLess(abs(breaks[1]-150), 6)
        self.assertLess(abs(breaks[2]-345), 6)
        self.assertEqual(tts.gesture_metadata({}, audio), {})

    def test_gesture_snapshot_belongs_to_answer(self):
        sent = []
        avatar = SimpleNamespace(gestures=object(), put_msg_txt=lambda _, meta: sent.append(meta))
        shared = {"_cancel_event": Event()}
        response = {"answer": "Dạ có ạ", "status": "ok", "product_ids": []}
        with patch("llm.answer_question_with_trace", return_value=(response, {})):
            llm_response("giá?", avatar, shared)
            llm_response("còn hàng?", avatar, shared)
        self.assertEqual([item["_gesture"] for item in sent], ["price", "stock"])
        self.assertNotIn("_gesture", shared)
        self.assertIs(sent[0]["_cancel_event"], shared["_cancel_event"])

    def test_chunk_timing_counts_short_tail(self):
        tts = BaseTTS(SimpleNamespace(fps=25), None)
        meta = {"_gesture": "stock"}
        self.assertEqual(tts.chunk_metadata(meta, 320, 321)["_gesture_timing"], (1, 2))
        self.assertNotIn("_gesture_timing", meta)


class GestureTests(unittest.TestCase):
    def setUp(self):
        self.source = np.full((768, 576, 3), 255, dtype=np.uint8)
        self.player = GesturePlayer(
            {
                key: [np.full_like(self.source, i + base) for i in range(4)]
                for key, base in [("idle", 0), ("price", 10), ("stock", 20)]
            }
        )

    def test_speaking_changes_only_the_mouth_on_this_avatar(self):
        from avatars.wav2lip_avatar import LipReal
        base = np.full_like(self.source, [140, 155, 188])
        avatar = SimpleNamespace(gestures=self.player, frame_list_cycle=[base],
                                 coord_list_cycle=[(155, 315, 220, 330)])
        predicted = np.full((160, 110, 3), [135, 158, 192], dtype=np.uint8)
        predicted[113:120, 50:60] = [50, 40, 145]
        frame = LipReal.paste_back_frame(avatar, predicted, 0)
        np.testing.assert_array_equal(frame[:240], base[:240])
        np.testing.assert_array_equal(frame[290, 272], base[290, 272])
        self.assertLess(frame[271, 277, 1], 60)
        self.assertTrue((base == [140, 155, 188]).all())

    def test_real_face_region_intact_and_body_timed(self):
        for offset, expected in [(0, 10), (2, 11), (6, 13), (8, 12), (58, 10)]:
            frame, name, _ = self.player.render(self.source, [SILENCE, chunk("price", offset)])
            self.assertEqual(frame[550, 200, 0], expected)
            self.assertEqual(name, "price")
            np.testing.assert_array_equal(frame[154:319, 216:330], self.source[154:319, 216:330])
        self.assertTrue((self.source == 255).all())

    def test_audio_boundary_cancellation_and_return_to_idle(self):
        old, new = chunk("price", 58, _cancel_event=Event()), chunk("stock")
        self.assertEqual(self.player.render(self.source, [old, new])[1], "price")
        old.userdata["_cancel_event"].set()
        self.assertEqual(self.player.render(self.source, [old, new])[1], "stock")
        self.assertIs(self.player.render(self.source, [old, old])[2], old.userdata)
        self.assertEqual(self.player.render(self.source, [SILENCE, SILENCE])[1], "idle")
        self.assertIs(self.player.render(self.source, [chunk("missing"), SILENCE])[0], self.source)

    def test_short_reply_and_independent_idle_playback(self):
        other = GesturePlayer(self.player.clips)
        for _ in range(3):
            self.player.render(self.source, [SILENCE, SILENCE])
        self.assertEqual(other.render(self.source, [SILENCE, SILENCE])[0][550, 200, 0], 0)
        self.assertEqual(self.player.render(self.source, [SILENCE, SILENCE])[0][550, 200, 0], 3)
        self.assertEqual(self.player.render(self.source, [chunk("price", 0, 1), SILENCE])[1], "price")
        self.assertEqual(other.idle_step, 1)

    def test_all_studio_movements_reproject_live_lips_and_never_touch_the_body(self):
        from avatars.studio_motion import ACTIONS as names
        from avatars.studio_portrait import ROI, TOP, LEFT
        player = load_gestures(AVATAR, self.source, [(154, 319, 216, 330)])
        self.assertEqual(set(player.clips), set(names))
        source = np.zeros_like(self.source)
        source[265:279, 259:292] = 255  # live lip marker
        source[342:] = 201
        for name, angles in player.clips.items():
            with self.subTest(gesture=name):
                self.assertIs(player.portrait.render(source, angles[0]), source)
                self.assertIs(player.portrait.render(source, angles[-1]), source)
                # Only the live texture is sampled. Verify the marker is still
                # present at the projected mouth, including at the largest turn.
                peak = angles[np.linalg.norm(angles, axis=1).argmax()]
                frame = player.portrait.render(source, peak)
                coords = player.portrait.project(peak)
                x, y = (coords + (LEFT, TOP)).transpose(2, 0, 1)
                mouth = (x > 261) & (x < 290) & (y > 267) & (y < 277)
                self.assertGreater(mouth.sum(), 200)
                # Lanczos4 samples up to four pixels into the black border.
                # Its full footprint inside the marker must remain white.
                core = (x > 263) & (x < 287) & (y > 269) & (y < 274)
                self.assertGreater(core.sum(), 90)
                self.assertTrue((frame[ROI][core] == 255).all())
                self.assertGreater(frame[ROI][mouth].mean(), 253)
                np.testing.assert_array_equal(frame[342:], source[342:])
                np.testing.assert_array_equal(frame[:, :LEFT], source[:, :LEFT])

    def test_studio_silence_and_short_replies_keep_current_face_and_folder(self):
        player = load_gestures(AVATAR, self.source, [])
        active = chunk("greet", 64, 200)
        live = np.random.default_rng(34).integers(0, 256, self.source.shape, dtype=np.uint8)
        before = live.copy()
        changed, _, _ = player.render(live, [active])
        self.assertFalse(np.array_equal(changed, live))
        np.testing.assert_array_equal(live, before)
        for audio in [SILENCE, chunk("greet", 6, 36)]:
            frame, _, _ = player.render(live, [audio])
            np.testing.assert_array_equal(frame[:342], live[:342])
            np.testing.assert_array_equal(frame, player.hands.folio.idle(live, player.hands.idle_tick))
            self.assertIsNone(player.pose)

    def test_studio_does_not_fall_back_to_old_actions_if_v6_is_missing(self):
        with TemporaryDirectory() as tmp, patch("avatars.gestures.CLIPS", Path(tmp)), \
                patch.dict("os.environ", {"KOL_STUDIO": "1"}), \
                patch("avatars.gestures._load_clips", side_effect=AssertionError("loaded stale clips")):
            (Path(tmp) / "v3").mkdir()
            player = load_gestures(AVATAR, self.source, [])
            frame, name, _ = player.render(self.source, [chunk("thanks", 60, 180)])
            self.assertIs(frame, self.source)
            self.assertEqual(name, "thanks")

    def test_long_speech_keeps_head_beats_after_single_arm_movement(self):
        player = load_gestures(AVATAR, self.source, [(154, 319, 216, 330)])
        live = np.random.default_rng(208).integers(0, 256, self.source.shape, dtype=np.uint8)
        idle = player.hands.folio.idle(live, 0)
        for name in ("clarify", "product", "price", "stock", "greet"):
            positions = []
            for off in range(0, 600, 10):
                audio = chunk(name, off, 600, _stock_confirmed=name == "stock")
                frame, actual, _ = player.render(live, [audio, audio])
                self.assertEqual(actual, name)
                if off >= 240:
                    self.assertTrue(np.array_equal(frame[342:], idle[342:]))
                positions.append(frame[154:319:4,216:330:4].astype(float))
            with self.subTest(action=name):
                for block in np.array_split(positions, 3):
                    changes = np.abs(block - block[0]).mean(axis=(1,2,3))
                    self.assertGreater(changes.max(), 10, "motion stalled mid-reply")

    def test_closed_motion_follows_pauses_without_changing_label(self):
        def clip(values):
            return [np.full_like(self.source, v) for v in values]
        player = GesturePlayer({"price":clip([0,100,50,0]), "explain":clip([0,200,140,0])}, closed=True)
        for step, expected in [(0,0),(20,100),(40,50),(60,0),(62,0),(82,200),(122,0)]:
            audio = chunk("price", step, 124, _gesture_breaks=(0,62,124))
            frame, name, _ = player.render(self.source, [audio,audio])
            self.assertEqual(name, "price")
            self.assertEqual(frame[500,280,0],expected)

    def test_conversational_actions_keep_labels_and_change_on_second_beat(self):
        def clip(value):
            return [np.full_like(self.source, v) for v in (0, value, 0)]
        player = GesturePlayer({"stock": clip(10), "explain": clip(20), "invite": clip(30)}, closed=True)
        for name, lead, followup in [("thanks", 20, 30), ("apology", 10, 20)]:
            for step, expected in [(30, lead), (92, followup)]:
                frame, active, _ = player.render(self.source, [
                    chunk(name, step, 124, _gesture_breaks=(0, 62, 124)), SILENCE
                ])
                self.assertEqual(active, name)
                self.assertEqual(frame[500, 280, 0], expected)
        # The legacy pack still has a hand-to-heart action.
        self.assertEqual(self.player.render(self.source, [chunk("thanks"), SILENCE])[1], "thanks")

    def test_single_arm_never_blends_two_hand_positions_or_uses_old_idle(self):
        def poses(*values):
            return tuple(np.full_like(self.source, v) for v in values)
        player = GesturePlayer(
            {"idle": poses(10, 20), "price": poses(0, 100, 200, 100, 0)},
            closed=True, single_arm=True,
        )
        still, label, _ = player.render(self.source, [SILENCE, SILENCE])
        self.assertIs(still, self.source)
        self.assertEqual(label, "idle")
        for step in range(0, 74, 2):
            frame, label, _ = player.render(self.source, [chunk("price", step, 74)])
            self.assertEqual(label, "price")
            # Both endpoints are the actual idle image for the current lip frame.
            if step in (0, 72):
                self.assertIs(frame, self.source)
            else:
                self.assertIn(frame[500, 100, 0], (0, 100, 200, 255))
            np.testing.assert_array_equal(frame[620:, 302:], self.source[620:, 302:])
            np.testing.assert_array_equal(frame[:, 450:], self.source[:, 450:])
            np.testing.assert_array_equal(frame[154:320, 216:331], self.source[154:320, 216:331])

    def test_stock_without_confirmation_uses_neutral_arm_and_wave_keeps_other_arm(self):
        player = GesturePlayer({
            name: tuple(np.full_like(self.source, v) for v in (0, value, 0))
            for name, value in (("stock", 50), ("greet", 100), ("clarify", 150))
        }, closed=True, single_arm=True)
        for flag, value in ((False, 150), (True, 50)):
            frame, name, _ = player.render(self.source, [chunk("stock", 30, 62, _stock_confirmed=flag)])
            self.assertEqual(name, "stock")
            self.assertEqual(frame[500, 100, 0], value)
        frame, _, _ = player.render(self.source, [chunk("greet", 30, 62)])
        self.assertEqual(frame[254, 477, 0], 100)
        np.testing.assert_array_equal(frame[:, :210], self.source[:, :210])

    def test_incomplete_single_arm_pack_never_reactivates_bad_hand_clips(self):
        with TemporaryDirectory() as tmp, patch("avatars.gestures.CLIPS", Path(tmp)):
            (Path(tmp) / "v3").mkdir()
            (Path(tmp) / "v2").mkdir()
            (Path(tmp) / "v3/price.mp4").write_bytes(b"bad video")
            with patch("avatars.gestures._load_clips", side_effect=[{}, self.player.clips]) as load:
                self.assertIsNone(load_gestures(AVATAR, self.source, []))
                load.assert_called_once_with(Path(tmp) / "v3")

    def test_incompatible_or_corrupt_pack_falls_back(self):
        with TemporaryDirectory() as tmp, patch("avatars.gestures.CLIPS", Path(tmp)):
            (Path(tmp) / "price.mp4").write_bytes(b"not a clip")
            self.assertIsNone(load_gestures(AVATAR, self.source, [(157, 316, 220, 328)]))
            self.assertIsNone(load_gestures("other", self.source, []))
            self.assertIsNone(load_gestures(AVATAR, self.source, [(157, 380, 220, 328)]))


class PlaybackTests(unittest.IsolatedAsyncioTestCase):
    async def test_caption_changes_only_on_playout_and_skips_cancelled_video(self):
        avatar = SimpleNamespace(current_gesture="idle")
        avatar.notify = lambda point: BaseAvatar.notify(avatar, point)
        player = HumanPlayer(avatar)
        player._start = lambda _: None
        cancelled = Event()
        image = np.zeros((8, 8, 3), dtype=np.uint8)
        player.push_video(image, {"_video_gesture": "price", "_cancel_event": cancelled})
        player.push_video(image, {"_video_gesture": "stock"})
        self.assertEqual(avatar.current_gesture, "idle")
        cancelled.set()
        await asyncio.wait_for(player.video.recv(), 1)
        self.assertEqual(avatar.current_gesture, "stock")
        player.video.stop()
        player.audio.stop()
