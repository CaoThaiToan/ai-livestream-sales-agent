import asyncio
import io
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import soundfile as sf
from av import AudioFrame

from avatars.base_avatar import BaseAvatar
from llm import llm_response
from server.routes import human
from server.webrtc import PlayerStreamTrack
from tts.edge import EdgeTTS


class RequestTimingTests(unittest.IsolatedAsyncioTestCase):
    async def test_echo_requests_get_distinct_server_ids_and_keep_voice_metadata(self):
        messages = []
        avatar = SimpleNamespace(put_msg_txt=lambda text, meta: messages.append((text, meta)))

        class Request:
            app = {}

            async def json(self):
                return {
                    'sessionid': 'demo', 'type': 'echo', 'text': 'private question',
                    'tts': {'ref_file': 'vi-VN-HoaiMyNeural'},
                    '_timing': {'request_id': 'client-supplied-id', 'started_at': 0},
                }

        with patch('server.routes.get_session', return_value=avatar):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                first = json.loads((await human(Request())).text)
                second = json.loads((await human(Request())).text)

        self.assertEqual(first['code'], 0)
        first_id = first['data']['request_id']
        self.assertNotEqual(first_id, second['data']['request_id'])
        self.assertNotEqual(first_id, 'client-supplied-id')
        self.assertEqual(messages[0][0], 'private question')
        self.assertEqual(messages[0][1]['_timing']['request_id'], first_id)
        self.assertEqual(messages[0][1]['tts'], {'ref_file': 'vi-VN-HoaiMyNeural'})
        self.assertNotIn('private question', '\n'.join(logs.output))

    async def test_chat_carries_the_same_id_through_executor_to_tts(self):
        loop = asyncio.get_running_loop()
        delivered = asyncio.Event()
        messages = []

        def put_msg_txt(text, metadata):
            messages.append((text, metadata))
            loop.call_soon_threadsafe(delivered.set)

        avatar = SimpleNamespace(sessionid='demo', put_msg_txt=put_msg_txt)

        class Request:
            app = {'llm_response': llm_response}

            async def json(self):
                return {'sessionid': 'demo', 'type': 'chat', 'text': 'M220 giá bao nhiêu?'}

        with patch('server.routes.get_session', return_value=avatar), patch(
            'llm.answer_question_with_trace', return_value=({
                'answer': 'Giá 299 nghìn đồng.', 'product_ids': ['SP001'], 'status': 'ok',
            }, {})
        ):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                response = json.loads((await human(Request())).text)
                await asyncio.wait_for(delivered.wait(), timeout=2)

        request_id = response['data']['request_id']
        self.assertEqual(messages[0][0], 'Giá 299 nghìn đồng.')
        self.assertEqual(messages[0][1]['_timing']['request_id'], request_id)
        for stage in ('request_received', 'agent_start', 'agent_done'):
            self.assertTrue(any(f'request_id={request_id} stage={stage} ' in l for l in logs.output))

    async def test_audio_trace_reaches_server_track_without_claiming_browser_playback(self):
        # A local WAV replaces only the external synthesis stream.
        wav = io.BytesIO()
        sf.write(wav, np.full(1280, 0.1, dtype=np.float32), 16000, format='WAV')
        payload = wav.getvalue()

        class Communicate:
            def __init__(self, *args):
                pass

            async def stream(self):
                yield {'type': 'audio', 'data': payload}

        events = []
        frames = []
        parent = SimpleNamespace(put_audio_frame=lambda frame, event: frames.append((frame, event)))
        tts = EdgeTTS(SimpleNamespace(fps=25, REF_FILE='vi-VN-HoaiMyNeural'), parent)
        # Metadata uses a known server-owned clock origin, as /human will supply.
        import time
        metadata = {'_timing': {'request_id': 'audio-test', 'started_at': time.perf_counter()}, 'case': 'W6'}
        with patch('tts.edge.edge_tts.Communicate', Communicate):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                tts.put_msg_txt('Xin chào.', metadata)
                # EdgeTTS is synchronous and owns an event loop; run like its worker.
                await asyncio.to_thread(tts.txt_to_audio, tts.msgqueue.get_nowait())
                player = SimpleNamespace(_start=lambda track: None, notify=events.append)
                track = PlayerStreamTrack(player, 'audio')
                audio = AudioFrame(format='s16', layout='mono', samples=320)
                track._queue.put((audio, frames[0][1]))
                await track.recv()

        stages = [line.split(' stage=')[1].split()[0] for line in logs.output if ' stage=' in line]
        self.assertEqual(stages, [
            'tts_queued', 'tts_start', 'tts_done', 'audio_ready',
            'first_audio_enqueued', 'server_audio_start',
        ])
        self.assertEqual(len(frames), 4)
        self.assertTrue(np.allclose(frames[0][0], 0.1, atol=0.0001))
        self.assertEqual(frames[0][1]['case'], 'W6')
        self.assertEqual(events[0]['_timing']['request_id'], 'audio-test')
        self.assertNotIn('browser', '\n'.join(logs.output))
        self.assertNotIn('Xin chào.', '\n'.join(logs.output))

    async def test_failed_tts_does_not_report_successful_audio(self):
        class Communicate:
            def __init__(self, *args):
                pass

            async def stream(self):
                raise RuntimeError('synthesis unavailable')
                yield

        frames = []
        tts = EdgeTTS(SimpleNamespace(fps=25, REF_FILE='vi-VN-HoaiMyNeural'),
                      SimpleNamespace(put_audio_frame=lambda *args: frames.append(args)))
        import time
        metadata = {'_timing': {'request_id': 'failure-test', 'started_at': time.perf_counter()}}
        with patch('tts.edge.edge_tts.Communicate', Communicate):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                await asyncio.to_thread(tts.txt_to_audio, ('Xin chào.', metadata))
        output = '\n'.join(logs.output)
        self.assertIn('stage=tts_error ', output)
        self.assertIn('stage=tts_no_audio ', output)
        self.assertNotIn('stage=first_audio_enqueued ', output)
        self.assertEqual(frames, [])

    async def test_client_notification_keeps_id_but_not_internal_clock(self):
        sent = []
        event = {'status': 'start', 'text': 'Xin chào.', 'case': 'W6',
                 '_timing': {'request_id': 'notification-test', 'started_at': 123.0}}
        BaseAvatar.notify(SimpleNamespace(send_msg=sent.append), event)
        public = json.loads(sent[0])
        self.assertNotIn('_timing', public)
        self.assertEqual(public['request_id'], 'notification-test')
        self.assertEqual(public['case'], 'W6')
        self.assertIn('_timing', event)  # Do not mutate frames shared with workers.

    async def test_agent_error_response_is_not_logged_as_success(self):
        import time
        messages = []
        avatar = SimpleNamespace(sessionid='demo', put_msg_txt=lambda *args: messages.append(args))
        metadata = {'_timing': {'request_id': 'agent-failure', 'started_at': time.perf_counter()}}
        with patch('llm.answer_question_with_trace', return_value=({
            'answer': 'Vui lòng thử lại.', 'product_ids': [], 'status': 'error',
        }, {})):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                llm_response('M220 giá bao nhiêu?', avatar, metadata)
        output = '\n'.join(logs.output)
        self.assertIn('stage=agent_error ', output)
        self.assertNotIn('stage=agent_done ', output)
        self.assertEqual(messages, [('Vui lòng thử lại.', metadata)])

    async def test_partial_synthesis_error_is_not_logged_as_completed_tts(self):
        import time
        wav = io.BytesIO()
        sf.write(wav, np.full(1280, 0.1, dtype=np.float32), 16000, format='WAV')

        class Communicate:
            def __init__(self, *args):
                pass

            async def stream(self):
                yield {'type': 'audio', 'data': wav.getvalue()}
                raise RuntimeError('connection closed after partial audio')

        frames = []
        tts = EdgeTTS(SimpleNamespace(fps=25, REF_FILE='vi-VN-HoaiMyNeural'),
                      SimpleNamespace(put_audio_frame=lambda *args: frames.append(args)))
        metadata = {'_timing': {'request_id': 'partial-test', 'started_at': time.perf_counter()}}
        with patch('tts.edge.edge_tts.Communicate', Communicate):
            with self.assertLogs('utils.logger', level='INFO') as logs:
                await asyncio.to_thread(tts.txt_to_audio, ('Xin chào.', metadata))
        output = '\n'.join(logs.output)
        self.assertIn('stage=tts_error ', output)
        self.assertIn('stage=tts_partial ', output)
        self.assertNotIn('stage=tts_done ', output)
        self.assertEqual(len(frames), 4)  # Preserve existing partial-audio behavior.


if __name__ == '__main__':
    unittest.main()
