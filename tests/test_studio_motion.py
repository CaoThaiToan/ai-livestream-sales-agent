import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from avatars.gestures import AVATAR, CLIPS, load_gestures
from avatars.studio_motion import ACTIONS, GROUPS, StudioPlayer, load_studio_pack, studio_label, validate_pack


def chunk(name, offset, count=180, **kwargs):
    return SimpleNamespace(type=0, userdata=dict(_gesture=name, _gesture_timing=(offset, count), **kwargs))


class StudioMotionTests(unittest.TestCase):
    def setUp(self):
        self.source = np.random.default_rng(8).integers(0, 256, size=(768, 576, 3), dtype=np.uint8)
        self.player = load_gestures(AVATAR, self.source, [(154, 319, 216, 330)])
        self.clips = self.player.clips

    def test_question_and_answer_context(self):
        for question, answer, status, expected in [
            ('bạn là ai', 'Em là trợ lý AI', 'need_clarification', 'identity'),
            ('hạn hãy giới thiệu cho tôi 1 vài sản phẩm của bạn', 'Dạ, bên em có', 'ok', 'catalog'),
            ('bên bạn có các sản phẩm nào?', 'Bàn phím và chuột', 'ok', 'catalog'),
            ('Tư vấn cho tôi', 'Bạn cần mua gì?', 'need_clarification', 'consult'),
            ('Chuột nào phù hợp làm văn phòng?', 'Em gợi ý M220', 'ok', 'consult'),
            ('So sánh M220 và M618', 'Hai chuột', 'ok', 'compare'),
            ('Ship bao nhiêu?', 'Phí giao hàng', 'ok', 'shipping'),
            ('M220 bảo hành mấy tháng?', '12 tháng.', 'ok', 'warranty'),
            ('Mình muốn đặt hàng', 'Bạn chọn mẫu nào?', 'need_clarification', 'order'),
            ('Chào shop, M220 giá bao nhiêu?', '299k', 'ok', 'price'),
            ('M220 còn không?', 'Dạ hết hàng', 'ok', 'stock'),
            ('M220 giá?', 'Em xin lỗi bạn', 'need_clarification', 'apology'),
            ('Mình mua rồi', 'Dạ, cảm ơn anh đã mua hàng', 'ok', 'thanks'),
            ('Giá bao nhiêu?', 'Bạn cho em xin mã', 'need_clarification', 'clarify'),
        ]:
            with self.subTest(question=question):
                self.assertEqual(studio_label(question, answer, status), expected)

    def test_head_only_fallback_preserves_live_body_on_every_frame(self):
        self.player = StudioPlayer(*load_studio_pack(CLIPS / 'v6'))
        for question, answer, status, expected in (
            ('Mình mua rồi', 'Dạ, em cảm ơn bạn đã ủng hộ shop.', 'ok', 'thanks'),
            ('mini', 'Bạn cho em xin tên hoặc mã sản phẩm.', 'need_clarification', 'clarify'),
            ('Dùng ổn không bác', 'Bạn muốn hỏi mẫu nào?', 'need_clarification', 'clarify'),
            ('Xin chào shop', 'Chào bạn ạ', 'ok', 'greet'),
        ):
            name = studio_label(question, answer, status)
            self.assertEqual(name, expected)
            moved = False
            for step in range(0, 202, 2):
                # A different live frame each time catches frozen or cached body pixels.
                self.source[420:, 70:, 0] = step
                frame, label, _ = self.player.render(self.source, [chunk(name, step, 202)])
                self.assertEqual(label, name)
                self.assertTrue(np.array_equal(frame[342:], self.source[342:]), question)
                self.assertTrue(np.array_equal(frame[:, :150], self.source[:, :150]))
                self.assertTrue(np.array_equal(frame[:, 405:], self.source[:, 405:]))
                if step in (0, 200):
                    self.assertIs(frame, self.source)
                moved |= not np.array_equal(frame[165:310, 225:325], self.source[165:310, 225:325])
            self.assertTrue(moved, question)

    def test_different_poses_for_repeated_questions_and_separate_sessions(self):
        self.assertGreater(len(ACTIONS), 10)
        self.assertEqual(set(ACTIONS), {key for group in GROUPS.values() for key in group})
        for intent in GROUPS:
            player = load_gestures(AVATAR, self.source, [])
            history = []
            for i in range(4):
                player.render(self.source, [chunk(intent, 0, _stock_confirmed=True)])
                player.render(self.source, [chunk(intent, 80, _stock_confirmed=True)])
                history.append(player.pose)
            self.assertGreaterEqual(len(set(history)), 3, intent)
            self.assertTrue(all(a != b for a, b in zip(history, history[1:])), intent)
        self.player.render(self.source, [chunk('consult', 0)])
        self.assertEqual(self.player.pose, GROUPS['consult'][0])

    def test_removed_hand_takes_cannot_return_on_any_clause_or_from_old_pack(self):
        rejected = {'fold', 'waist', 'offer', 'emphasis', 'point', 'pinch',
                    'gather', 'release', 'sweep', 'rest', 'ease', 'wave', 'hello',
                    'welcome', 'thank', 'count', 'thumb', 'heart'}
        self.assertTrue(rejected.isdisjoint(ACTIONS))
        with TemporaryDirectory() as tmp, patch('avatars.gestures.CLIPS', Path(tmp)), \
                patch('avatars.gestures._read_clip', side_effect=AssertionError("reading retired video")):
            for version in ('v2', 'v3', 'v4', 'v5', 'v6'):
                folder = Path(tmp) / version
                folder.mkdir()
                for key in rejected | {'greet', 'stock'}:
                    (folder / (key + '.mp4')).touch()
            (folder / 'head.json').write_text('invalid')
            player = load_gestures(AVATAR, self.source, [])
            for name in GROUPS:
                frame, label, _ = player.render(self.source, [chunk(name, 60)])
                self.assertIs(frame, self.source)
                self.assertIsNone(player.pose)
                self.assertEqual(label, name)

    def test_all_actions_use_bounded_continuous_distinct_3d_motion(self):
        self.assertEqual(set(self.clips), set(ACTIONS))
        for key, angles in self.clips.items():
            with self.subTest(pose=key):
                np.testing.assert_array_equal(angles[[0, -1]], np.zeros((2, 3)))
                self.assertGreater(np.abs(angles).max(), 1.5)
                self.assertLessEqual(np.abs(angles).max(), 6)
                self.assertLess(np.linalg.norm(np.diff(angles, axis=0), axis=1).max(), 1.2)
                for other, trajectory in self.clips.items():
                    if other != key:
                        self.assertGreater(np.abs(angles - trajectory).max(), 0.75)

    def test_malformed_motion_data_is_never_played(self):
        raw = (CLIPS / 'v6/head.json').read_text()
        for index, value in ((0, .1), (30, float('nan')), (32, 90), (64, .05)):
            with self.subTest(value=value), self.assertRaises(ValueError):
                data = json.loads(raw)
                data['rotations']['listen'][index][0] = value
                validate_pack(data)
        data = json.loads(raw)
        data['depth'][0].pop()
        with self.assertRaises(ValueError):
            validate_pack(data)

    def test_straight_backdrop_edges_do_not_bend_during_head_turns(self):
        for name, angles in self.clips.items():
            with self.subTest(pose=name):
                peak = angles[np.linalg.norm(angles, axis=1).argmax()]
                frame = self.player.portrait.render(self.source, peak)
                # The line behind the hair is in these bands throughout
                # the source cycle. Compare both sides with the live frame.
                for side in (slice(156, 191), slice(357, 396)):
                    np.testing.assert_array_equal(frame[212:223, side], self.source[212:223, side])

    def test_long_reply_returns_hands_to_folder_after_first_gesture(self):
        idle = self.player.hands.folio.idle(self.source, 0)
        for name in GROUPS:
            poses = []
            for off in (60, 240, 420, 600, 780):
                frame, active, _ = self.player.render(self.source, [
                    chunk(name, off, 900, _gesture_breaks=(0,180,360,540,720,900))])
                self.assertEqual(active, name)
                if off > 200:
                    self.assertTrue(np.array_equal(frame[342:], idle[342:]), name)
                poses.append(self.player.pose)
            self.assertTrue(all(a != b for a, b in zip(poses, poses[1:])), name)

    def test_no_affirmative_nod_for_unknown_or_negative_stock(self):
        for _ in range(8):
            self.player.render(self.source, [chunk('stock', 0, _stock_confirmed=False)])
            self.assertIn(self.player.pose, GROUPS['unconfirmed'])
            self.assertNotIn(self.player.pose, GROUPS['stock'])
        self.player.render(self.source, [chunk('stock', 0, _stock_confirmed=True)])
        self.assertEqual(self.player.pose, 'acknowledge')

    def test_cancelled_missing_and_short_motion_keep_live_face(self):
        cancelled = Event()
        cancelled.set()
        for audio in ([], [chunk('price', 20, 36)], [chunk('price', 50, _cancel_event=cancelled)]):
            frame = self.player.render(self.source, audio)[0]
            np.testing.assert_array_equal(frame[:342], self.source[:342])
            self.assertIsNone(self.player.pose)
        self.assertIs(StudioPlayer({}).render(self.source, [chunk('consult', 80)])[0], self.source)
