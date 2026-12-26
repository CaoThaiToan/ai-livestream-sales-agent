"""Catch provider failures and stale audio without spending Viettel quota."""
import io
import http.server
import json
import threading
import time
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock, patch

import aiohttp
import numpy as np

from tts.viettel import (
    ViettelTTS, ViettelTTSError, ViettelTTSCancelled, decode_wav, synthesize_wav,
)


def wav_bytes(frames=641, rate=16000, channels=1, silent=False):
    samples = np.zeros(frames * channels, dtype='<i2') if silent else np.full(
        frames * channels, 4000, dtype='<i2')
    output = io.BytesIO()
    with wave.open(output, 'wb') as writer:
        writer.setnchannels(channels)
        writer.setsampwidth(2)
        writer.setframerate(rate)
        writer.writeframes(samples.tobytes())
    return output.getvalue()


class Response(io.BytesIO):
    status = 200

    def __init__(self, data, **headers):
        super().__init__(data)
        self.headers = headers
        self.content = SimpleNamespace(read=self.read_async)

    async def read_async(self, size=-1):
        return self.read(size)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        self.close()


class ViettelClientTests(unittest.TestCase):
    def call(self, response=None, error=None, **kwargs):
        with patch('tts.viettel.aiohttp.ClientSession') as factory:
            session = factory.return_value.__aenter__.return_value
            session.post = Mock()
            session.post.side_effect = error
            session.post.return_value = response if response is not None else Response(wav_bytes())
            result = synthesize_wav('Xin chào.', 'fake-private-token', **kwargs)
            return result, session.post.call_args, factory.call_args

    def test_presenter_speed_reaches_provider(self):
        _, call, _ = self.call(voice='hue-baoquoc', speed=1.1)
        body = json.loads(call.kwargs['data'])
        self.assertEqual((body['voice'], body['speed']), ('hue-baoquoc', 1.1))
        for speed in (True, '1', 1.5):
            with self.assertRaises(ViettelTTSError):
                self.call(speed=speed)

    def test_sends_selected_voice_and_token_only_in_https_body(self):
        data, call, factory_call = self.call()
        self.assertEqual(call.args[0], 'https://viettelai.vn/tts/speech_synthesis')
        self.assertFalse(call.kwargs['allow_redirects'])
        self.assertEqual(call.kwargs['headers']['Accept-Encoding'], 'identity')
        self.assertEqual(json.loads(call.kwargs['data']), {
            'text': 'Xin chào.', 'token': 'fake-private-token', 'voice': 'hn-leyen',
            'speed': 1.0, 'tts_return_option': 2, 'without_filter': False,
        })
        self.assertNotIn('fake-private-token', str(call.kwargs['headers']))
        self.assertEqual(factory_call.kwargs['timeout'].total, 45)
        self.assertEqual(factory_call.kwargs['timeout'].connect, 10)
        self.assertEqual(factory_call.kwargs['timeout'].sock_read, 10)
        self.assertFalse(factory_call.kwargs['trust_env'])
        self.assertFalse(factory_call.kwargs['auto_decompress'])
        self.assertEqual(data, wav_bytes())

    def test_rejects_bad_credentials_and_input_before_network(self):
        for text, token, voice in [('', 't', 'hn-leyen'), ('x'*5001, 't', 'hn-leyen'),
                                   ('Hello', '', 'hn-leyen'), ('Hello', 'a\nb', 'hn-leyen'),
                                   ('Hello', 't', 'https://other.test/voice')]:
            with self.subTest(text_length=len(text), voice=voice):
                with patch('tts.viettel.aiohttp.ClientSession') as factory:
                    with self.assertRaises(ViettelTTSError):
                        synthesize_wav(text, token, voice)
                    factory.assert_not_called()

    def test_http_failures_do_not_retry_or_expose_token(self):
        for code in (301, 302, 307, 400, 401, 403, 429, 500):
            with self.subTest(code=code):
                with patch('tts.viettel.aiohttp.ClientSession') as factory:
                    response = Response(b'fake-private-token')
                    response.status = code
                    session = factory.return_value.__aenter__.return_value
                    session.post = Mock()
                    session.post.return_value = response
                    with self.assertRaises(ViettelTTSError) as caught:
                        synthesize_wav('Xin chào.', 'fake-private-token')
                    self.assertIn(str(code), str(caught.exception))
                    self.assertNotIn('fake-private-token', str(caught.exception))
                    self.assertEqual(session.post.call_count, 1)
                    self.assertFalse(session.post.call_args.kwargs['allow_redirects'])

    def test_timeout_and_transport_errors_are_sanitized(self):
        for error in (TimeoutError('fake-private-token'), aiohttp.ClientConnectionError('fake-private-token')):
            with self.subTest(error=type(error).__name__):
                with self.assertRaises(ViettelTTSError) as caught:
                    self.call(error=error)
                self.assertNotIn('fake-private-token', str(caught.exception))

    def test_rejects_json_empty_truncated_or_oversized_responses(self):
        cases = [Response(b'{"token":"fake-private-token"}'), Response(b''),
                 Response(wav_bytes()[:-3]),
                 Response(b'x', **{'Content-Length': str(8*1024*1024+1)}),
                 Response(wav_bytes(), **{'Content-Length': str(len(wav_bytes())+1)})]
        for response in cases:
            with self.subTest(size=len(response.getvalue())):
                with self.assertRaises(ViettelTTSError) as caught:
                    self.call(response=response)
                self.assertNotIn('fake-private-token', str(caught.exception))

    def test_cancel_before_request_never_calls_service(self):
        with patch('tts.viettel.aiohttp.ClientSession') as factory:
            with self.assertRaises(ViettelTTSCancelled):
                synthesize_wav('Xin chào.', 't', is_cancelled=lambda: True)
            factory.assert_not_called()

    def test_cancel_during_download_stops_reading(self):
        cancel = threading.Event()

        class CancellingResponse(Response):
            def read(self, size=-1):
                result = super().read(size)
                cancel.set()
                return result

        with self.assertRaises(ViettelTTSCancelled):
            self.call(response=CancellingResponse(wav_bytes()), is_cancelled=cancel.is_set)

    def test_download_without_content_length_is_bounded(self):
        with patch('tts.viettel.MAX_WAV_BYTES', 2000):
            with self.assertRaises(ViettelTTSError):
                self.call(response=Response(b'x' * 2001))

    def test_slow_drip_cannot_extend_total_deadline(self):
        body = wav_bytes(frames=20)

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(200)
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                try:
                    for value in body:
                        self.wfile.write(bytes([value]))
                        self.wfile.flush()
                        time.sleep(0.005)
                except (BrokenPipeError, ConnectionResetError):
                    pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        server.daemon_threads = True
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = f'http://127.0.0.1:{server.server_port}/synthesis'
        with patch('tts.viettel.ENDPOINT', url), patch('tts.viettel.DOWNLOAD_SECONDS', 0.05):
            started = time.perf_counter()
            with self.assertRaises(ViettelTTSError):
                synthesize_wav('Xin chào.', 'fake-test-token')
            self.assertLess(time.perf_counter() - started, 0.25)

    def test_decoder_keeps_samples_and_averages_stereo(self):
        audio, rate = decode_wav(wav_bytes(frames=31, rate=8000, channels=2))
        self.assertEqual((audio.shape, audio.dtype, rate), ((31,), np.float32, 8000))
        np.testing.assert_allclose(audio, np.full(31, 4000/32768), atol=1e-6)

    def test_decoder_rejects_silent_or_empty_wav(self):
        for data in (wav_bytes(frames=0), wav_bytes(silent=True), wav_bytes()[:-2]):
            with self.assertRaises(ViettelTTSError):
                decode_wav(data)

    def test_stereo_that_becomes_silent_after_downmix_is_rejected(self):
        output = io.BytesIO()
        with wave.open(output, 'wb') as writer:
            writer.setnchannels(2)
            writer.setsampwidth(2)
            writer.setframerate(16000)
            writer.writeframes(np.tile(np.array([4000, -4000], dtype='<i2'), 320).tobytes())
        with self.assertRaises(ViettelTTSError):
            decode_wav(output.getvalue())


class ViettelPluginTests(unittest.TestCase):
    def setUp(self):
        self.frames = []
        self.failures = []
        self.environment = patch.dict('os.environ', {'VIETTEL_TTS_TOKEN': 'fake-private-token'})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        self.tts = ViettelTTS(SimpleNamespace(fps=25, REF_FILE='hn-leyen'),
                             SimpleNamespace(put_audio_frame=self.receive))

    def receive(self, frame, metadata):
        self.frames.append((frame.copy(), metadata.copy()))

    def synthesize(self, data=None, metadata=None, side_effect=None):
        with patch('tts.viettel.synthesize_wav', return_value=data if data is not None else wav_bytes(),
                   side_effect=side_effect):
            self.tts.txt_to_audio(('Xin chào.', metadata if metadata is not None else {
                '_comment_request_id': 'req-1', '_on_speech_error': self.failures.append}))

    def test_preserves_request_id_end_and_short_audio_tail(self):
        self.synthesize()
        self.assertFalse(self.failures)
        self.assertEqual(len(self.frames), 3)
        self.assertEqual([event['_comment_request_id'] for _, event in self.frames], ['req-1']*3)
        self.assertEqual(self.frames[0][1]['status'], 'start')
        self.assertEqual(self.frames[-1][1]['status'], 'end')
        self.assertTrue(all(frame.shape == (320,) for frame, _ in self.frames))
        self.assertGreater(self.frames[-1][0][0], 0)
        self.assertTrue(np.all(self.frames[-1][0][1:] == 0))

    def test_single_frame_carries_audio_start_and_end(self):
        self.synthesize(data=wav_bytes(frames=20))
        self.assertEqual(len(self.frames), 1)
        self.assertEqual(self.frames[0][1]['status'], 'end')
        self.assertTrue(self.frames[0][1]['audio_start'])
        self.assertGreater(self.frames[0][0][:20].sum(), 0)

    def test_resamples_to_avatar_sample_rate(self):
        self.synthesize(data=wav_bytes(frames=320, rate=8000, channels=2))
        self.assertEqual(sum(len(frame) for frame, _ in self.frames), 640)
        self.assertEqual(self.frames[-1][1]['status'], 'end')

    def test_cancel_after_network_discards_audio_and_end(self):
        cancelled = threading.Event()

        def service(*args, **kwargs):
            cancelled.set()
            return wav_bytes()

        self.synthesize(metadata={'_cancel_event': cancelled, '_on_speech_error': self.failures.append},
                        side_effect=service)
        self.assertEqual(self.frames, [])
        self.assertEqual(self.failures, [])

    def test_cancel_between_frames_prevents_stale_end(self):
        cancelled = threading.Event()

        def receive(frame, event):
            self.receive(frame, event)
            cancelled.set()

        self.tts.parent.put_audio_frame = receive
        self.synthesize(metadata={'_cancel_event': cancelled, '_comment_request_id': 'old',
                                  '_on_speech_error': self.failures.append})
        self.assertEqual(len(self.frames), 1)
        self.assertNotEqual(self.frames[0][1].get('status'), 'end')
        self.assertEqual(self.failures, [])

    def test_bad_audio_or_service_failure_calls_error_without_end(self):
        for error in (None, ViettelTTSError('Viettel TTS HTTP 401')):
            self.frames.clear()
            self.failures.clear()
            self.synthesize(data=b'not audio', side_effect=error)
            self.assertEqual(self.frames, [])
            self.assertEqual(len(self.failures), 1)
            self.assertNotIn('fake-private-token', self.failures[0])

    def test_manual_speech_uses_its_own_error_callback(self):
        self.synthesize(data=b'bad', metadata={'_on_manual_speech_error': self.failures.append})
        self.assertEqual(len(self.failures), 1)
        self.assertEqual(self.frames, [])

    def test_missing_token_fails_at_initialization(self):
        with patch.dict('os.environ', {'VIETTEL_TTS_TOKEN': ''}):
            with self.assertRaisesRegex(ViettelTTSError, 'VIETTEL_TTS_TOKEN'):
                ViettelTTS(SimpleNamespace(fps=25, REF_FILE='hn-leyen'), SimpleNamespace())

    def test_provider_failure_releases_real_queue_for_next_comment(self):
        from avatars.base_avatar import BaseAvatar
        from server.comment_queue import CommentQueueManager

        received = threading.Event()
        sent = []
        avatar = SimpleNamespace(sessionid='viettel-session', flush_talk=lambda: None,
                                 send_msg=lambda message: (sent.append(message), received.set()))
        self.tts.parent = SimpleNamespace(
            put_audio_frame=lambda frame, event: BaseAvatar.notify(avatar, event))
        manager = CommentQueueManager(
            processor=lambda text, _, event: self.tts.txt_to_audio((text, event)), audio_timeout=30)
        self.addCleanup(manager.close)

        def service(text, *args, **kwargs):
            if text == 'first':
                raise ViettelTTSError('Viettel TTS HTTP 401')
            return wav_bytes(frames=117)

        def payload(comment):
            return {'sessionid': 'viettel-session', 'source': 'simulated', 'live_id': 'v-test',
                    'comment_id': comment, 'text': comment, 'created_at': '2026-12-03T12:00:00+07:00'}

        with patch('tts.viettel.synthesize_wav', side_effect=service):
            manager.register_session('viettel-session', avatar)
            first = manager.submit(payload('first'))
            second = manager.submit(payload('second'))
            self.assertTrue(received.wait(2), 'TTS error held later comments until timeout')
        self.assertEqual(manager.get_by_request_id('viettel-session', first['request_id'])['status'], 'failed')
        self.assertEqual(manager.get_by_request_id('viettel-session', second['request_id'])['status'], 'completed')
        self.assertEqual(json.loads(sent[0])['request_id'], second['request_id'])


if __name__ == '__main__':
    unittest.main()
