"""Local TikTok event → HTTP → queue → dashboard. No external services."""
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from collectors.tiktok import ProviderEvent
from scripts import run_tiktok_collector as cli
from server.comment_queue import CommentQueueManager
from server import routes


class LiveDashboardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.spoken = []
        self.avatar = SimpleNamespace(sessionid='sid', is_speaking=lambda: False)

        def finish(text, avatar, info):
            self.spoken.append(info['_comment_id'])
            self.manager.mark_audio_end('sid', 'tiktok', 'room', info['_comment_id'], info['_comment_request_id'])

        self.manager = CommentQueueManager(processor=finish)
        self.addCleanup(self.manager.close)
        self.manager.register_session('sid', self.avatar)
        self.manager.apply_control('sid', 'pause_processing')
        app = web.Application()
        app['comment_queue_manager'] = self.manager
        app['comment_api_token'] = 'local-test-only'
        app.router.add_post('/api/comments', routes.api_comment)
        app.router.add_get('/api/comment-queue', routes.api_comment_queue)
        app.router.add_post('/api/collector-status', routes.api_collector_status)
        self.client = TestClient(TestServer(app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.enterContext(patch.object(routes, 'get_session', side_effect=lambda req,sid: self.avatar if sid=='sid' else None))
        self.headers = {'Authorization': 'Bearer local-test-only'}

    async def snapshot(self):
        response = await self.client.get('/api/comment-queue?sessionid=sid', headers=self.headers)
        self.assertEqual(response.status, 200)
        return (await response.json())['data']

    async def test_status_requires_access_and_live_sid(self):
        with patch.object(routes, 'get_session', side_effect=AssertionError('check access first')):
            response = await self.client.post('/api/collector-status', data=b'bad')
            self.assertEqual(response.status, 401)
        for data, expected in [({'sessionid':'missing'},404), ({'sessionid':'sid','text':'never'},400)]:
            response = await self.client.post('/api/collector-status', json=data, headers=self.headers)
            self.assertEqual(response.status, expected)
        self.assertIsNone((await self.snapshot())['collector'])

    async def test_backpressure_live_stats_and_terminal_snapshot(self):
        finish = asyncio.Event()

        class Provider:
            version = 'local-test'

            async def listen(self, emit):
                emit(ProviderEvent('connected','room'))
                now = datetime.now(timezone.utc)
                emit(ProviderEvent('comment', 'room', 'old', 'M220', (now-timedelta(minutes=1)).isoformat()))
                texts = ['M220 giá bao nhiêu?', 'Giá SP001?', '🔥🔥🔥', 'Tỷ số bóng đá hôm nay?']
                texts.extend(f'Chốt {i} M220' for i in range(1, 11))
                for i, text in enumerate(texts):
                    emit(ProviderEvent('comment','room',str(i),text,now.isoformat()))
                await finish.wait()

            async def close(self):
                pass

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(cli, 'STATUS_INTERVAL', .04)):
            task = asyncio.create_task(cli.run_collector('test', str(self.client.make_url('')).rstrip('/'),
                'sid', Path(tmp)/'run', 'TEST_TOKEN', provider=Provider(), duration=15,
                environ={'TEST_TOKEN':'local-test-only'}))
            try:
                async with asyncio.timeout(7):
                    while True:
                        snap = await self.snapshot()
                        if (snap['collector'] or {}).get('state') == 'backpressure':
                            break
                        await asyncio.sleep(.03)
                    self.assertEqual(snap['collector']['received'], 15)
                    self.assertEqual(snap['collector']['not_sent'], 1)
                    self.assertEqual(snap['collector']['buffered'], 1)
                    self.assertEqual(len(snap['waiting']), 10)
                    self.assertEqual(snap['stats']['grouped'], 1)
                    self.assertEqual(snap['stats']['filtered'], 2)
                    self.manager.apply_control('sid', 'resume_processing')
                    while True:
                        current = await self.snapshot()
                        if current['stats']['completed'] == 11 and current['collector']['state'] == 'connected':
                            break
                        await asyncio.sleep(.03)
            finally:
                finish.set()
                report = await task
            self.assertEqual(report['stop_reason'], 'provider_ended')
            self.assertEqual(report['counters']['accepted'], 11)
            self.assertEqual(report['counters']['filtered'], 2)
            self.assertEqual(report['counters']['grouped'], 1)
            self.assertEqual(len(set(self.spoken)), 11)
            self.assertEqual(len(self.spoken), 11)
            self.assertEqual(self.spoken[0], '4')
            final = await self.snapshot()
            self.assertEqual(final['stats']['received'], 14)
            self.assertEqual(final['collector']['state'], 'stopped')
            self.assertEqual(final['collector']['buffered'], 0)
            self.assertNotIn('run_id', final['collector'])
