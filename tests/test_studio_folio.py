import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import cv2
import numpy as np

from avatars.gestures import AVATAR, CLIPS, load_gestures


def audio(name, i, turn=0, total=240):
    return [SimpleNamespace(type=0, userdata=dict(_gesture=name,
        _gesture_timing=(i * 2, total), _comment_request_id=str(turn)))]


class PresenterTest(unittest.TestCase):
    def setUp(self):
        self.src = np.zeros((768, 576, 3), np.uint8)
        self.src[:342] = 55
        self.player = load_gestures(AVATAR, self.src, [])

    def test_folder_at_rest_and_throughout_consultation(self):
        idle = self.player.render(self.src, [])[0]
        np.testing.assert_array_equal(idle[:342], self.src[:342])
        self.assertGreater(idle[425:680].mean(), 40)
        poses = []
        for turn in range(3):
            samples = []
            for i in range(0, 120, 4):
                frame = self.player.render(self.src, audio("consult", i, turn))[0]
                b, g, r = cv2.split(frame[435:710, 130:465])
                self.assertGreater(np.sum(b.astype(int) - r > 30), 3000)
                samples.append(frame[430:, 100:490])
            self.assertGreater(max(cv2.absdiff(s, samples[0]).mean() for s in samples), 1)
            poses.append(np.stack(samples[::4]))
        for first, second in zip(poses, poses[1:]):
            self.assertFalse(np.array_equal(first, second))

    def test_fabric_detail_is_local_and_keeps_skin_and_folder_unchanged(self):
        from avatars.studio_hands import fabric_detail
        y, x = np.indices((60, 96))
        detail = (4 * np.sin(.85 * x) + 6 * np.cos(.77 * y)).astype(np.int16)
        for bgr, gold in (((113, 138, 184), True), ((158, 162, 197), False),
                          ((100, 44, 30), False)):
            patch = (detail[..., None] + bgr).astype(np.uint8)
            result = fabric_detail(patch)
            if gold:
                self.assertGreater(result[:, :, 1].std(), patch[:, :, 1].std())
                self.assertLessEqual(cv2.absdiff(result, patch).max(), 12)
            else:
                np.testing.assert_array_equal(result, patch)

    def test_idle_keeps_moving_smoothly_into_consultation(self):
        previous = self.player.render(self.src, [])[0]
        differences = []
        for i in range(62):
            frame = self.player.render(self.src, [])[0]
            differences.append(cv2.absdiff(frame[420:], previous[420:]).mean())
            previous = frame
        self.assertGreater(sum(d > .1 for d in differences), 44)
        self.assertLess(max(differences), 2.0)
        first = self.player.render(self.src, audio("consult", 0))[0]
        np.testing.assert_array_equal(first, previous)

    def test_two_wrist_waves_before_lowering_the_arm(self):
        # Follow the fingertips only while the cuff is stationary. The lift
        # and return pass through this crop and must not count as swings.
        for turn, (left, right, top, bottom) in enumerate(((354, 575, 90, 188), (35, 216, 160, 253))):
            positions = []
            for i in range(42, 75):
                frame = self.player.render(self.src, audio("greet", i, turn))[0]
                b, g, r = cv2.split(frame[top:bottom, left:right])
                ys, xs = np.where((g > 95) & (r.astype(int) - b > 10) & (r.astype(int) - g < 80))
                if len(xs) > 200:
                    positions.append(xs.mean())
            self.assertGreater(len(positions), 22)
            middle = (max(positions) + min(positions)) / 2
            sides = [p > middle for p in positions if abs(p - middle) > 12]
            self.assertEqual(sum(a != b for a, b in zip(sides, sides[1:])), 3)

    def test_live_neck_survives_pickup_arm_and_wrist_frames(self):
        hands = self.player.hands
        folio = hands.folio
        source = np.random.default_rng(9).integers(256, size=self.src.shape, dtype=np.uint8)
        regions = (np.s_[339:370, 206:369], np.s_[370:380, 216:342],
                   np.s_[285:331, 369:402])

        def check(frame, baseline=source):
            for box in regions:
                self.assertTrue(np.array_equal(frame[box], baseline[box]))

        for i in range(len(folio.frames)):
            frame = folio._frame(source, i)
            check(frame)
            np.testing.assert_array_equal(frame[342], source[342])
        for name, clip in hands.clips.items():
            for i in range(len(clip.frames)):
                check(clip.exposure(source, i))
            if name in folio.wrists:
                for i in range(42, 75):
                    check(folio.render(source, 'greet', name, clip, i * 2, 240, 0), folio.finish(source))

    def test_hand_passes_in_front_of_hair_and_sleeve(self):
        # Compare with the decoded take, including the rise and return.
        for name, index, box in [('thumb', 20, np.s_[300:321, 188:210]),
                                 ('count', 25, np.s_[346:365, 181:194]),
                                 ('heart', 30, np.s_[456:510, 204:276])]:
            clip = self.player.hands.clips[name]
            take = np.zeros_like(self.src)
            take[clip.box] = clip.frames[index]
            self.assertGreater(take[box].mean(), 50)
            for offset in (index * 2, len(clip.frames) * 4 + 8 - index * 2):
                frame = clip.render(self.src, offset, 240)
                np.testing.assert_array_equal(frame[box], take[box])

    def test_clavicle_shadows_soften_without_recolouring_pearls(self):
        from avatars.studio_folio import balance_collar
        ref = cv2.imread(str(Path(__file__).parent / 'fixtures/studio/reference.png'))
        original = ref.copy()
        corrected = balance_collar(ref)
        np.testing.assert_array_equal(ref, original)
        np.testing.assert_array_equal(corrected[:342], ref[:342])
        for x, y in [(213, 369), (345, 372)]:
            roi = np.s_[y-2:y+3, x-5:x+5, 1]
            self.assertGreater(corrected[roi].mean() - ref[roi].mean(), 18)
        area = np.s_[342:380, 220:334]
        pearls = ref[area].min(axis=2) > 175
        self.assertGreater(pearls.sum(), 100)
        np.testing.assert_array_equal(corrected[area][pearls], ref[area][pearls])

    def test_folder_shoulder_heights_match_live_reference(self):
        ref = cv2.imread(str(Path(__file__).parent / 'fixtures/studio/reference.png'))

        def height(frame, x):
            b, g, r = cv2.split(frame[342:400, x:x+32].astype(np.int16))
            skin = (r - b > 17) & (g > 65) & (b > 52) & (r - g < 84)
            return np.median(np.where(skin.any(0), skin.argmax(0), 58))

        folio = self.player.hands.folio
        for i in range(1, len(folio.frames)):
            frame = folio._frame(ref, i)
            for x in (140, 382):
                self.assertLessEqual(abs(height(frame, x) - height(ref, x)), 3, (i, x))

    def test_incomplete_pack_never_plays_half_a_transition(self):
        from avatars.studio_folio import load_folio
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "folio.json").write_bytes((CLIPS / "v10/folio.json").read_bytes())
            (path / "folder.mp4").write_bytes(b"truncated")
            with self.assertLogs("utils.logger", level="WARNING"):
                self.assertIsNone(load_folio(path))

class StudioDetailTests(unittest.TestCase):
    def test_v11_uses_the_same_live_jewelry_through_all_poses(self):
        from avatars.studio_detail import load_detail, prepare_source
        from avatars.studio_folio import balance_collar
        src = cv2.imread(str(Path(__file__).parent / 'fixtures/studio/reference.png'))
        raw = src.copy()
        detail = load_detail(CLIPS / 'v11')
        self.assertIsNotNone(detail)
        prepare_source(src, detail)
        np.testing.assert_array_equal(src[:314], raw[:314])
        self.assertGreater(cv2.absdiff(src[625:730,315:430], raw[625:730,315:430]).mean(), 3)
        hands = load_gestures(AVATAR, src, []).hands
        self.assertTrue(hands.folio.aligned)
        # This section of the necklace translates exactly five pixels along
        # with the shoulders. The same live pixels must survive each pose.
        center = np.s_[339:375, 220:335]
        expected = hands.folio.finish(src)[center]
        # Above row 360 the displacement tapers off toward the jaw.
        np.testing.assert_array_equal(expected[21:], balance_collar(src)[365:380, 220:335])
        for pose, clip in hands.clips.items():
            for index in range(len(clip.frames)):
                result = hands.folio.finish(clip.exposure(src, index))
                np.testing.assert_array_equal(result[center], expected, err_msg=f'{pose} {index}')
        for index in range(len(hands.folio.frames)):
            result = hands.folio.finish(hands.folio._frame(src, index))
            np.testing.assert_array_equal(result[center], expected)

    def test_corrupt_detail_video_keeps_v10(self):
        from avatars.studio_detail import upgrade
        player = load_gestures(AVATAR, np.zeros((768,576,3), np.uint8), [])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'detail.json').write_bytes((CLIPS / 'v11/detail.json').read_bytes())
            (root / 'folder.mp4').write_bytes(b'corrupt')
            with self.assertLogs('utils.logger', level='WARNING'):
                clips, folio = upgrade(root, player.hands.clips, player.hands.folio)
            self.assertIs(clips, player.hands.clips)
            self.assertIs(folio, player.hands.folio)
