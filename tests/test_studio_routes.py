"""Exercise the Studio browser and collector contracts over local HTTP."""

import asyncio
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from app import create_app
from server import routes


START = dict(action='start', sessionid='sid', target='@shop', minutes=10)
STOP = dict(action='stop', sessionid='sid')
COLLECTOR = '/api/studio/collector'
QUEUE = '/api/comment-queue?sessionid=sid'
HEARTBEAT = dict(sessionid='sid', run_id='a' * 32, state='connected', stop_reason=None,
                 buffered=0, received=13, not_sent=1, unknown_delivery=0, remaining_seconds=60)


class StudioRoutesTests(unittest.IsolatedAsyncioTestCase):
    async def launch(self, *, studio=True, token=''):
        self.opt = SimpleNamespace(transport='webrtc', listenport=8877, avatar_id='sample')
        self.rtc = AsyncMock()
        self.rtc.handle_offer.return_value = web.json_response({'sessionid': 'sid'})
        self.avatar = SimpleNamespace(sessionid='sid', current_gesture='wave')
        self.enterContext(patch.object(routes, 'get_session',
                                       side_effect=lambda req, sid: self.avatar if sid == 'sid' else None))
        if studio:
            self.worker = self.enterContext(patch('server.studio_collector.StudioCollector', autospec=True)).return_value
            self.worker.snapshot.return_value = None
        with patch.dict(os.environ, KOL_STUDIO='1' if studio else '0', COMMENT_API_TOKEN=token):
            app = create_app(self.opt, self.rtc)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.headers = {'Host': '127.0.0.1:8877', 'Sec-Fetch-Site': 'same-origin', 'X-KOL-Studio': '1'}
        self.post_headers = self.headers | {'Origin': 'http://127.0.0.1:8877'}
        self.auth = {'Authorization': 'Bearer ' + app['comment_api_token']}
        return app

    async def test_presenter_catalog_and_preview(self):
        await self.launch()
        self.opt.avatar_id, self.opt.model, self.opt.tts = 'wav2lip256_avatar1', 'wav2lip', 'vietteltts'
        self.assertEqual((await self.client.get('/api/studio/hosts')).status, 403)
        response = await self.client.get('/api/studio/hosts', headers=self.headers)
        ids = [h['id'] for h in (await response.json())['data']['hosts']]
        self.assertIn('studio_ha', ids)
        preview = '/api/studio/preview?host='
        self.assertEqual((await self.client.get(preview + 'unknown', headers=self.headers)).status, 404)
        response = await self.client.get(preview + 'studio_ha', headers=self.headers)
        self.assertEqual(response.content_type, 'image/jpeg')
        await response.read()

    async def test_sample_audio_validation_and_privacy(self):
        await self.launch()
        path = '/api/studio/voice-sample'
        data = dict(voice='hcm-diemmy', speed=.9, text='Xin chào')
        with patch.dict(os.environ, VIETTEL_TTS_TOKEN='fixture'), \
                patch('tts.viettel.synthesize_wav', return_value=b'RIFF') as speak:
            self.assertEqual((await self.client.post(path, json=data)).status, 403)
            for invalid in [dict(fallback='false'), dict(speed=False), dict(voice='abc'), dict(text='a'*181), dict(text=' ')]:
                result = await self.client.post(path, json=data | invalid, headers=self.post_headers)
                self.assertEqual(result.status, 400)
            speak.assert_not_called()
            result = await self.client.post(path, json=data, headers=self.post_headers)
            self.assertEqual(await result.read(), b'RIFF')
            self.assertEqual(result.headers['Cache-Control'], 'no-store')
            speak.assert_called_once_with('Xin chào', 'fixture', 'hcm-diemmy', speed=.9)

    async def test_voice_sample_reports_the_actual_backup(self):
        from tts.viettel import VoiceFailure
        await self.launch()
        data = dict(voice='hn-leyen', speed=1, text='Xin chào', fallback=True)
        with patch('tts.viettel.synthesize_wav', side_effect=VoiceFailure('HTTP 500')), \
                patch('tts.viettel.edge_wav', return_value=b'RIFF'):
            response = await self.client.post('/api/studio/voice-sample', json=data, headers=self.post_headers)
            self.assertEqual(response.headers['X-Studio-Viettel'], 'HTTP 500')
            self.assertEqual(response.headers['X-Studio-Voice'], 'edge')
            self.assertEqual(await response.read(), b'RIFF')

    async def test_local_video_starts_at_high_detail_then_keeps_rate_adaptation(self):
        from aiortc.codecs import h264
        previous = h264.DEFAULT_BITRATE
        await self.launch()
        encoder = h264.H264Encoder()
        self.assertEqual(encoder.target_bitrate, min(h264.MAX_BITRATE, 3_000_000))
        encoder.target_bitrate = 800_000
        self.assertEqual(encoder.target_bitrate, 800_000)
        await self.client.close()
        self.assertEqual(h264.DEFAULT_BITRATE, previous)

    async def test_standard_launcher_preserves_auth_offer_and_homepage(self):
        from aiortc.codecs import h264
        previous = h264.DEFAULT_BITRATE
        await self.launch(studio=False, token='test-only')
        self.assertEqual(h264.DEFAULT_BITRATE, previous)
        home = await self.client.get('/', allow_redirects=False)
        self.assertEqual(home.headers['Location'], '/index.html')
        config = await self.client.get('/api/studio/config')
        self.assertEqual((await config.json())['data'], {'enabled': False})
        self.assertEqual((await self.client.post('/offer', json={})).status, 200)
        self.assertEqual((await self.client.get(QUEUE, headers=self.headers)).status, 401)
        denied = await self.client.get(QUEUE + '&stream=1', headers=self.headers | self.auth)
        self.assertEqual(denied.status, 403)
        response = await self.client.get(QUEUE, headers=self.auth)
        self.assertIsNone((await response.json())['data']['studio'])
        denied = await self.client.post(COLLECTOR, headers=self.post_headers | self.auth, json=START)
        self.assertEqual(denied.status, 403)
        self.assertEqual((await self.client.get('/api/studio/preview', headers=self.headers)).status, 403)

    async def test_home_offer_config_preview_and_shutdown(self):
        app = await self.launch()
        self.assertTrue(app['comment_api_token'])
        home = await self.client.get('/', allow_redirects=False)
        self.assertEqual(home.headers['Location'], '/studio.html')
        config = await self.client.get('/api/studio/config', headers=self.headers)
        self.assertEqual((await config.json())['data'], {'enabled': True})
        answer = await self.client.post('/offer', headers=self.post_headers, json={})
        self.assertEqual((await answer.json())['sessionid'], 'sid')
        with tempfile.TemporaryDirectory() as folder:
            self.opt.avatar_id = folder
            image = Path(folder, 'full_imgs', '00000000.png')
            preview = '/api/studio/preview?avatar=ignored'
            self.assertEqual((await self.client.get(preview, headers=self.headers)).status, 404)
            image.parent.mkdir()
            image.write_bytes(b'avatar preview')
            response = await self.client.get(preview, headers=self.headers)
            self.assertEqual(await response.read(), b'avatar preview')
        await self.client.close()
        self.worker.close.assert_awaited_once()
        self.rtc.shutdown.assert_awaited_once()

    async def test_require_local_browser_and_post_origin_before_any_action(self):
        await self.launch()
        for change in ({'Host': 'localhost:8877'}, {'X-KOL-Studio': '0'},
                       {'Sec-Fetch-Site': 'same-site'}, {'Origin': 'http://127.0.0.1:8878'}):
            with self.subTest(change=change):
                for path in (QUEUE, QUEUE + '&stream=1', '/api/studio/config', '/api/studio/preview'):
                    response = await self.client.get(path, headers=self.headers | change)
                    self.assertEqual(response.status, 403)
                response = await self.client.post(COLLECTOR, headers=self.post_headers | change, json=START)
                self.assertEqual(response.status, 403)
        for path in (COLLECTOR, '/api/comment-controls', '/offer'):
            for headers in ({}, self.headers):
                response = await self.client.post(path, headers=headers, json=START)
                self.assertEqual(response.status, 403)
        for path in (COLLECTOR, '/offer'):
            response = await self.client.post(path, headers=self.auth, json=START)
            self.assertEqual(response.status, 403)
        self.rtc.handle_offer.assert_not_awaited()
        self.worker.start.assert_not_awaited()

    async def test_heartbeat_is_private_and_active_manual_collector_blocks_start(self):
        await self.launch(token='test-only')
        endpoint = '/api/collector-status'
        response = await self.client.post(endpoint, json=HEARTBEAT, headers=self.post_headers)
        self.assertEqual(response.status, 401)
        for state in ('connected', 'backpressure'):
            response = await self.client.post(endpoint, json=HEARTBEAT | {'state': state}, headers=self.auth)
            self.assertEqual(response.status, 204)
            response = await self.client.post(COLLECTOR, json=START, headers=self.post_headers)
            self.assertEqual(response.status, 409)
            self.assertEqual((await response.json())['msg'], 'collector_busy')
        self.worker.start.assert_not_awaited()

    async def test_start_without_duration(self):
        await self.launch()
        self.worker.start.return_value = dict(state='running', target='@shop', minutes=None)
        response = await self.client.post(COLLECTOR, headers=self.post_headers,
                                          json=dict(sessionid='sid', action='start', target='@shop'))
        self.assertEqual(response.status, 200)
        self.worker.start.assert_awaited_once_with('sid', '@shop', None)

    async def test_start_control_snapshot_and_stop_share_offer_sid(self):
        await self.launch()
        previous = HEARTBEAT | {'state': 'stopped', 'stop_reason': 'duration'}
        response = await self.client.post('/api/collector-status', json=previous, headers=self.auth)
        self.assertEqual(response.status, 204)
        running = dict(state='running', reason=None, target='@shop', minutes=10)
        self.worker.start.return_value = self.worker.snapshot.return_value = running
        response = await self.client.post(COLLECTOR, json=START, headers=self.post_headers)
        self.assertEqual((await response.json())['data'], running)
        self.worker.start.assert_awaited_once_with('sid', '@shop', 10)
        response = await self.client.post('/api/comment-controls', headers=self.post_headers,
                                          json={'sessionid': 'sid', 'action': 'pause_processing'})
        self.assertEqual(response.status, 200)
        response = await self.client.get(QUEUE, headers=self.headers)
        snapshot = (await response.json())['data']
        self.assertTrue(snapshot['processing_paused'])
        self.assertIsNone(snapshot['collector'])
        self.assertEqual(snapshot['studio'], running)
        self.assertEqual(snapshot['gesture'], 'wave')
        self.worker.snapshot.assert_called_once_with('sid')
        self.worker.stop.return_value = None
        response = await self.client.post(COLLECTOR, json=STOP, headers=self.post_headers)
        self.assertIsNone((await response.json())['data'])
        self.worker.stop.assert_awaited_once_with('sid')

    async def test_invalid_payload_and_expired_session_do_not_launch_or_stop(self):
        await self.launch()
        for payload, expected in (([], 400), (STOP | {'action': 'start'}, 400),
                                  (START | {'action': []}, 400), (START | {'sessionid': ' '}, 400),
                                  (START | {'minutes': 5, 'extra': 1}, 400), (STOP | {'target': '@foo'}, 400),
                                  (START | {'target': '@' * 8192}, 413),
                                  (START | {'sessionid': 'gone'}, 404), (STOP | {'sessionid': 'gone'}, 404)):
            with self.subTest(payload=payload):
                response = await self.client.post(COLLECTOR, headers=self.post_headers, json=payload)
                self.assertEqual(response.status, expected)
        self.worker.start.assert_not_awaited()
        self.worker.stop.assert_not_awaited()

    async def test_worker_errors_have_stable_http_codes(self):
        await self.launch()
        for error, expected in ((ValueError('invalid_target'), 400), (ValueError('invalid_minutes'), 400),
                                (RuntimeError('collector_busy'), 409), (RuntimeError('session_not_found'), 404),
                                (RuntimeError('collector_unavailable'), 503)):
            self.worker.start.side_effect = error
            response = await self.client.post(COLLECTOR, headers=self.post_headers, json=START)
            self.assertEqual(response.status, expected)
            self.assertEqual((await response.json())['msg'], str(error))

    async def test_stream_tracks_controls_comments_and_expires_with_avatar(self):
        await self.launch()
        stream = await self.client.get(QUEUE + '&stream=1', headers=self.headers)
        self.assertEqual(stream.content_type, 'application/x-ndjson')
        self.assertEqual(stream.headers['Cache-Control'], 'no-store')

        async def snapshot():
            return json.loads(await asyncio.wait_for(stream.content.readline(), 2))

        self.assertEqual((await snapshot())['gesture'], 'wave')
        avatar = self.avatar
        self.assertEqual(len(avatar._studio_listeners), 1)
        response = await self.client.post('/api/comment-controls', headers=self.post_headers,
                                          json={'sessionid': 'sid', 'action': 'pause_processing'})
        self.assertEqual(response.status, 200)
        self.assertTrue((await snapshot())['processing_paused'])
        payload = dict(sessionid='sid', source='simulated', live_id='studio', comment_id='test',
                       text='M220 giá bao nhiêu?', created_at='2026-12-01T10:00:00+07:00')
        response = await self.client.post('/api/comments', headers=self.post_headers, json=payload)
        self.assertEqual(response.status, 202)
        data = await snapshot()
        self.assertEqual(data['waiting'][0]['text'], payload['text'])
        self.assertEqual(data['recent'][0]['source'], 'simulated')
        # A replacement session must never reach the previous subscriber.
        self.avatar = SimpleNamespace(sessionid='sid', current_gesture='price')
        self.assertEqual(await asyncio.wait_for(stream.content.read(), 2), b'')
        self.assertFalse(avatar._studio_listeners)
