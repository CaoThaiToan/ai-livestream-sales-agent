"""Studio may change provider only before the first frame of a reply."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from tts.viettel import (VoiceFailure, ViettelTTS, ViettelTTSCancelled, ViettelTTSError,
                         studio_voice)
from tests.test_viettel_tts import wav_bytes


class StudioVoiceTests(TestCase):
    def setUp(self):
        self.viettel = self.enterContext(patch('tts.viettel.synthesize_wav', side_effect=VoiceFailure('HTTP 500')))
        self.edge = self.enterContext(patch('tts.viettel.edge_wav', return_value=wav_bytes()))
        self.local = self.enterContext(patch('tts.viettel.local_wav', return_value=wav_bytes()))
        self.issue = Mock()

    def say(self, fallback=True):
        return studio_voice('Xin chào', 'private', 'hue-baoquoc', speed=1.1,
                            fallback=fallback, notify=self.issue)

    def test_disabled_does_not_share_text(self):
        with self.assertRaises(VoiceFailure):
            self.say(False)
        self.issue.assert_called_once_with('HTTP 500', '')
        self.edge.assert_not_called()
        self.local.assert_not_called()

    def test_edge_and_recovery_on_next_reply(self):
        self.assertEqual(self.say(), wav_bytes())
        self.issue.assert_called_once_with('HTTP 500', 'edge')
        self.assertEqual(self.edge.call_args.args[:3], ('Xin chào', True, 1.1))
        self.viettel.side_effect = None
        self.viettel.return_value = wav_bytes(64)
        self.assertEqual(self.say(), wav_bytes(64))
        self.edge.assert_called_once()
        self.local.assert_not_called()

    def test_cancel_never_triggers_another_provider(self):
        self.edge.side_effect = ViettelTTSCancelled()
        with self.assertRaises(ViettelTTSCancelled):
            self.say()
        self.local.assert_not_called()
        self.viettel.side_effect = ViettelTTSCancelled()
        with self.assertRaises(ViettelTTSCancelled):
            self.say()
        self.edge.assert_called_once()

    def test_both_services_down_sends_exactly_one_audio_sequence(self):
        self.edge.side_effect = TimeoutError('private')
        receive, failed = Mock(), Mock()
        with patch.dict('os.environ', VIETTEL_TTS_TOKEN='fixture'):
            tts = ViettelTTS(SimpleNamespace(fps=25, REF_FILE='hn-leyen', edge_fallback=True),
                             SimpleNamespace(put_audio_frame=receive))
        tts.txt_to_audio(('Xin chào', {'_on_voice_issue': self.issue, '_on_speech_error': failed}))
        self.local.assert_called_once_with('Xin chào', 'hn-leyen', 1.0)
        self.issue.assert_called_with('HTTP 500', 'local')
        failed.assert_not_called()
        self.assertEqual([call.args[1].get('status') for call in receive.call_args_list],
                         ['start', None, 'end'])

    def test_no_provider_does_not_leak_exception(self):
        self.edge.side_effect = TimeoutError('private')
        self.local.side_effect = OSError('private')
        with self.assertRaisesRegex(ViettelTTSError, '^Local speech unavailable$'):
            self.say()
