"""Presenter selection is local to a session and never names arbitrary files."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import app
from avatars.studio_samples import SAMPLE_IDS, load_sample
from server.studio_hosts import catalog, offer_settings


class PresenterTests(unittest.TestCase):
    def setUp(self):
        self.opt = SimpleNamespace(model='wav2lip', avatar_id='wav2lip256_avatar1',
                                   REF_FILE='hn-leyen', tts='vietteltts')
        self.choice = dict(host='studio_nam', voice='hue-baoquoc', speed=1.1)

    def test_session_overrides_do_not_change_original(self):
        self.assertEqual(offer_settings(self.opt, dict(sdp='a', type='offer')), {})
        params = offer_settings(self.opt, dict(presenter=self.choice))
        with patch.object(app, 'opt', self.opt), patch.object(app, 'global_avatars', {}), \
                patch.object(app, 'load_avatar', create=True) as load, \
                patch.object(app.registry, 'create') as create:
            app.build_avatar_session('test', params)
            load.assert_called_once_with('studio_nam')
            session = create.call_args.kwargs['opt']
            self.assertEqual((session.avatar_id, session.REF_FILE, session.voice_speed),
                             ('studio_nam', 'hue-baoquoc', 1.1))
            app.build_avatar_session('default', {})
            session = create.call_args.kwargs['opt']
            self.assertEqual((session.avatar_id, session.REF_FILE, session.voice_speed),
                             ('wav2lip256_avatar1', 'hn-leyen', 1.0))

    def test_only_supported_combinations(self):
        self.assertEqual(len(catalog(self.opt)['voices']), 6)
        for item in [dict(speed=True), dict(speed=3), dict(host='../x'), dict(voice='x'),
                     dict(refaudio='x'), dict(host=[])]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                offer_settings(self.opt, dict(presenter=self.choice | item))
        with self.assertRaises(ValueError):
            offer_settings(self.opt, dict(avatar='x'))
        self.opt.tts = 'edgetts'
        self.assertFalse(catalog(self.opt)['hosts'])

    def test_samples_have_matching_face_crops(self):
        for key in SAMPLE_IDS:
            with self.subTest(key=key):
                frames, faces, coords = load_sample(key)
                self.assertEqual((len(frames), len(faces), len(coords)), (65, 65, 65))
                self.assertTrue(all(frame.shape == (768, 576, 3) for frame in frames))
                self.assertTrue(all(face.shape == (256, 256, 3) for face in faces))
