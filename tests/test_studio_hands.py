import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from types import SimpleNamespace

import numpy as np

from avatars.gestures import AVATAR, CLIPS, load_gestures
from avatars.studio_motion import GROUPS, StudioPlayer, load_studio_pack
from avatars.studio_hands import HANDS, load_hands


def audio(label, offset, length=220, **meta):
    return [SimpleNamespace(type=0, userdata=dict(
        _gesture=label, _gesture_timing=(offset, length), **meta))]


class StudioHandsTests(unittest.TestCase):
    def setUp(self):
        self.src = np.random.default_rng(31).integers(0, 256, size=(768, 576, 3), dtype=np.uint8)
        self.player = load_gestures(AVATAR, self.src, [])

    def test_restore_hands_without_changing_head_or_mouth(self):
        self.assertEqual(set(GROUPS), set(HANDS))
        self.assertEqual(len(self.player.clips), 12)
        keys = {k for group in HANDS.values() for k in group}
        self.assertTrue({'gather', 'release', 'sweep', 'rest', 'ease', 'wave', 'hello',
                         'count', 'thumb', 'heart'}.issubset(keys))
        self.assertEqual(len(keys), 13)
        self.assertFalse({'welcome', 'thank'} & keys)
        self.assertEqual(keys, set(load_hands(CLIPS / 'v7')))
        before = self.src.copy()
        idle = self.player.hands.folio.idle(self.src, 0)
        head = StudioPlayer(*load_studio_pack(CLIPS / 'v6'))
        for label in GROUPS:
            for offset in (0, 26, 60, 74, 105, 174, 218):
                msg = audio(label, offset, _stock_confirmed=True)
                frame, actual, _ = self.player.render(self.src, msg)
                baseline = head.render(self.src, msg)[0]
                self.assertEqual(self.player.pose, head.pose)
                self.assertEqual(actual, label)
                self.assertTrue(np.array_equal(frame[:342, 216:342], baseline[:342, 216:342]))
                if offset == 60:
                    self.assertFalse(np.array_equal(frame[360:], self.src[360:]), label)
                if offset in (0, 218):
                    np.testing.assert_array_equal(frame, idle)
        np.testing.assert_array_equal(before, self.src)

    def test_one_hand_choice_per_answer_independent_of_head_and_session(self):
        other = load_gestures(AVATAR, self.src, [])
        for i in range(2):
            hands = set()
            heads = set()
            for off in (48, 202, 408, 612):
                self.player.render(self.src, audio('consult', off, 800,
                    _gesture_breaks=(0, 200, 400, 600, 800), _comment_request_id=i+10))
                hands.add(self.player.hands.pose)
                heads.add(self.player.pose)
            self.assertEqual(len(hands), 1)
            self.assertGreater(len(heads), 1)
            self.assertEqual('gather' in hands, i == 0)
        other.render(self.src, audio('consult', 60))
        self.assertEqual(other.hands.pose, 'gather')

    def test_unconfirmed_stock_stop_and_short_answers(self):
        for i in range(6):
            self.player.render(self.src, audio('stock', 60, _comment_id=str(i)))
            self.assertNotEqual(self.player.hands.pose, 'thumb')
        cancel = Event()
        cancel.set()
        for msg in (audio('stock', 30, 50), audio('consult', 50, _cancel_event=cancel), []):
            frame = self.player.render(self.src, msg)[0]
            np.testing.assert_array_equal(frame, self.player.hands.folio.idle(
                self.src, self.player.hands.idle_tick))
            self.assertIsNone(self.player.hands.pose)

    def test_missing_or_changed_video_keeps_head_track_and_other_arms(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            pack = CLIPS / 'v7'
            (folder / 'hands.json').write_bytes((pack / 'hands.json').read_bytes())
            (folder / 'gather.mp4').write_bytes(b'incomplete video')
            (folder / 'wave.mp4').write_bytes((pack / 'wave.mp4').read_bytes())
            with self.assertLogs('utils.logger', level='WARNING'):
                hands = load_hands(folder)
            self.assertEqual(set(hands), {'wave'})
            player = StudioPlayer(*load_studio_pack(CLIPS / 'v6'), hands=hands)
            frame, _, _ = player.render(self.src, audio('consult', 60))
            self.assertEqual(player.pose, 'listen')
            self.assertIsNone(player.hands.pose)
            np.testing.assert_array_equal(frame[342:], self.src[342:])

    def test_each_turn_rotates_without_replaying_the_two_hand_salute(self):
        for label, group in HANDS.items():
            with self.subTest(label=label):
                history = []
                for i in range(len(group) + 1):
                    self.player.render(self.src, audio(label, 50, _stock_confirmed=True,
                                                       _comment_request_id=f'{label}-{i}'))
                    history.append(self.player.hands.pose)
                self.assertEqual(set(history[:-1]), set(group))
                self.assertTrue(all(a != b for a, b in zip(history, history[1:])))
