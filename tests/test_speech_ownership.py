import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf

from avatars.base_avatar import BaseAvatar
from llm import llm_response
from server.session_manager import SessionManager
from server.speech_ownership import SpeechOwnership
from tts.edge import EdgeTTS


def wav(samples):
    data = io.BytesIO()
    sf.write(data, samples, 16000, format='WAV', subtype='FLOAT')
    return data.getvalue()


class SpeechOwnershipTests(unittest.TestCase):
    def test_stale_end_cannot_release_a_new_manual_request(self):
        owner = SpeechOwnership()
        first = owner.begin('first')
        second = owner.begin('second')
        first['_on_manual_speech_end']('first')
        self.assertTrue(owner.pending_reason())
        first['_on_manual_speech_end']('first')
        self.assertTrue(owner.pending_reason())
        second['_on_manual_speech_end']('second')
        self.assertEqual(owner.pending_reason(), '')
        self.assertFalse(second['_cancel_event'].is_set())

    def test_failure_cancels_only_the_failed_request(self):
        owner = SpeechOwnership()
        first = owner.begin('first')
        second = owner.begin('second')
        first['_on_manual_speech_error']('no audio')
        self.assertTrue(first['_cancel_event'].is_set())
        self.assertFalse(second['_cancel_event'].is_set())
        self.assertTrue(owner.pending_reason())
        second['_on_manual_speech_end']('second')
        self.assertEqual(owner.pending_reason(), '')

    def test_interrupt_cancels_old_requests_before_new_request_begins(self):
        owner = SpeechOwnership()
        first = owner.begin('first')
        owner.cancel_pending()
        second = owner.begin('second')
        first['_on_manual_speech_end']('first')
        self.assertTrue(first['_cancel_event'].is_set())
        self.assertFalse(second['_cancel_event'].is_set())
        self.assertTrue(owner.pending_reason())

    def test_session_removal_cancels_manual_output_without_render_quit_event(self):
        owner = SpeechOwnership()
        metadata = owner.begin('manual')
        manager = object.__new__(SessionManager)
        manager.sessions = {'s':SimpleNamespace(_speech_ownership=owner)}
        manager.remove_session('s')
        self.assertTrue(metadata['_cancel_event'].is_set())
        with self.assertRaises(RuntimeError):
            owner.begin('late')

    def test_untracked_custom_audio_requires_reconnect_even_after_interrupt(self):
        owner = SpeechOwnership()
        owner.mark_untracked_manual()
        owner.cancel_pending()
        self.assertIn('reconnect', owner.pending_reason())


class ManualSpeechBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.owner = SpeechOwnership()
        self.metadata = self.owner.begin('manual')

    def test_manual_empty_agent_answer_releases_ownership(self):
        with patch('llm.answer_question_with_trace', return_value=({'status':'ok','answer':'  '}, {})):
            llm_response('question', SimpleNamespace(sessionid='s'), self.metadata)
        self.assertEqual(self.owner.pending_reason(), '')
        self.assertTrue(self.metadata['_cancel_event'].is_set())

    def test_manual_agent_exception_preserves_fallback_until_audio_end(self):
        messages = []
        avatar = SimpleNamespace(sessionid='s', put_msg_txt=lambda *args:messages.append(args),
                                 send_msg=lambda _:None)
        with patch('llm.answer_question_with_trace', side_effect=RuntimeError('unavailable')):
            with self.assertLogs('utils.logger', level='ERROR'):
                llm_response('question', avatar, self.metadata)
        self.assertEqual(len(messages), 1)
        self.assertIn('thử lại', messages[0][0])
        self.assertTrue(self.owner.pending_reason())
        BaseAvatar.notify(avatar, {**messages[0][1], 'status':'end'})
        self.assertEqual(self.owner.pending_reason(), '')

    def test_manual_tts_no_audio_releases_ownership(self):
        class Communicate:
            def __init__(self, *_): pass
            async def stream(self):
                return
                yield
        tts = EdgeTTS(SimpleNamespace(fps=25,REF_FILE='vi-VN-HoaiMyNeural'),
                      SimpleNamespace(put_audio_frame=lambda *_:self.fail('unexpected audio')))
        with patch('tts.edge.edge_tts.Communicate', Communicate):
            with self.assertLogs('utils.logger', level='ERROR'):
                tts.txt_to_audio(('Hello',self.metadata))
        self.assertEqual(self.owner.pending_reason(), '')
        self.assertTrue(self.metadata['_cancel_event'].is_set())

    def test_manual_partial_tts_preserves_legacy_audio_and_releases_at_end(self):
        audio = wav(np.full(320, 0.25, dtype=np.float32))
        class Communicate:
            def __init__(self, *_): pass
            async def stream(self):
                yield {'type':'audio', 'data':audio}
                raise RuntimeError('partial provider failure')
        frames = []
        avatar = SimpleNamespace(send_msg=lambda _:None)
        tts = EdgeTTS(SimpleNamespace(fps=25,REF_FILE='vi-VN-HoaiMyNeural'),
                      SimpleNamespace(put_audio_frame=lambda *args:frames.append(args)))
        with patch('tts.edge.edge_tts.Communicate', Communicate):
            with self.assertLogs('utils.logger', level='ERROR'):
                tts.txt_to_audio(('Hello',self.metadata))
        self.assertEqual(len(frames), 1)
        self.assertTrue(self.owner.pending_reason())
        self.assertFalse(self.metadata['_cancel_event'].is_set())
        BaseAvatar.notify(avatar, frames[0][1])
        self.assertEqual(self.owner.pending_reason(), '')

    def test_uploaded_short_audio_preserves_pcm_and_completes_manual_request(self):
        avatar = object.__new__(BaseAvatar)
        avatar.chunk = 320
        avatar.sample_rate = 16000
        frames = []
        avatar.put_audio_frame = lambda *args:frames.append(args)
        avatar.send_msg = lambda _:None
        samples = np.linspace(-0.25, 0.25, 117, dtype=np.float32)
        avatar.put_audio_file(wav(samples),self.metadata)
        self.assertEqual(len(frames),1)
        np.testing.assert_allclose(frames[0][0][:117],samples)
        np.testing.assert_array_equal(frames[0][0][117:],np.zeros(203))
        self.assertEqual(frames[0][1]['status'],'end')
        self.assertTrue(self.owner.pending_reason())
        avatar.notify(frames[0][1])
        self.assertEqual(self.owner.pending_reason(),'')

    def test_uploaded_empty_audio_releases_manual_request(self):
        avatar = object.__new__(BaseAvatar)
        avatar.chunk = 320
        avatar.sample_rate = 16000
        avatar.put_audio_frame = lambda *_:self.fail('unexpected audio')
        avatar.put_audio_file(wav(np.zeros(0,dtype=np.float32)),self.metadata)
        self.assertEqual(self.owner.pending_reason(),'')
