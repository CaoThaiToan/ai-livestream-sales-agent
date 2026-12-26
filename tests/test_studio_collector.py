"""Use a disposable Python child without a TikTok or avatar connection."""

import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from server import studio_collector as studio

_FAKE = r'''
import json, os, signal, sys, time
from pathlib import Path

args = dict(zip(sys.argv[1::2], sys.argv[2::2]))
out = Path(args['--output-dir'])
out.mkdir(mode=0o700)
target = args['--target']

def stop(*unused):
    (out / 'stopped').touch()
    sys.exit(130)

signal.signal(signal.SIGINT, signal.SIG_IGN if target == '@stall' else stop)
(out / 'report').write_text(json.dumps({
    'argv': args, 'token_ok': os.environ.get(args['--token-env']) == 'local-fake',
    'env_names': list(os.environ),
}))
(out / 'ready').touch()
if target == '@offline':
    print('x' * 200000)
    print(json.dumps({'stop_reason': 'provider_error'}))
    sys.exit(1)
if target == '@unexpected':
    print(json.dumps({'stop_reason': 'some private diagnostic'}))
    sys.exit(1)
if target == '@done':
    print(json.dumps({'stop_reason': 'duration'}))
    sys.exit(0)
time.sleep(15)
'''


class StudioCollectorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        script = root / 'fake.py'
        script.write_text(_FAKE)
        self.private = root / '.week9-private'
        self.enterContext(patch.multiple(studio, _PYTHON=sys.executable, _SCRIPT=script,
                                        _PRIVATE=self.private, _CHECK_INTERVAL=0.03, _GRACE=0.4))
        self.live = {'sid', 'other'}
        self.manager = studio.StudioCollector(8010, 'local-fake', self.live.__contains__)
        self.addAsyncCleanup(self.manager.close)

    async def until(self, condition):
        async with asyncio.timeout(5):
            while not condition():
                await asyncio.sleep(0.02)

    async def test_no_duration_starts_unlimited_worker_until_manual_stop(self):
        status = await self.manager.start('sid', '@shop')
        self.assertIsNone(status['minutes'])
        await self.until(lambda: list(self.private.glob('*/ready')))
        folder, = self.private.iterdir()
        report = json.loads((folder / 'report').read_text())
        self.assertEqual(report['argv']['--duration'], 'unlimited')
        self.assertEqual((await self.manager.stop('sid'))['reason'], 'operator_stop')
        self.assertTrue((folder / 'stopped').exists())

    async def test_share_link_and_child_settings(self):
        link = 'https://www.tiktok.com/@shop.one/live/?share_link_id=' + 'z' * 500
        with patch.dict(os.environ, GEMINI_API_KEY='stub', VIETTEL_TTS_TOKEN='stub', COMMENT_API_TOKEN='stub'):
            status = await self.manager.start('sid', link, 60)
        self.assertEqual(status, dict(state='running', minutes=60, target='@shop.one', reason=None))
        await self.until(lambda: list(self.private.glob('*/ready')))
        folder, = self.private.iterdir()
        report = json.loads((folder / 'report').read_text())
        self.assertTrue(report['token_ok'])
        self.assertFalse({'GEMINI_API_KEY', 'VIETTEL_TTS_TOKEN', 'COMMENT_API_TOKEN'} & set(report['env_names']))
        self.assertNotIn('local-fake', str(report['argv']))
        self.assertNotIn('share_link_id', str(report['argv']))
        self.assertEqual(report['argv']['--target'], '@shop.one')
        self.assertEqual(report['argv']['--session-id'], 'sid')
        self.assertEqual(report['argv']['--base-url'], 'http://127.0.0.1:8010')
        self.assertEqual(report['argv']['--duration'], '3600')
        self.assertEqual((await self.manager.stop('sid'))['state'], 'stopped')
        self.assertTrue((folder / 'stopped').exists())
        self.assertEqual(await self.manager.stop('sid'), self.manager.snapshot('sid'))
        self.assertIsNone(await self.manager.stop('other'))
        await self.manager.start('sid', 'shop.one', 1)
        await self.until(lambda: len(list(self.private.glob('*/ready'))) == 2)

    async def test_bad_input_and_unconfigured_server_never_spawn(self):
        with patch.object(asyncio, 'create_subprocess_exec') as spawn:
            for target in ['@a;exit', 'https://example.org/@shop/live', 'https://www.tiktok.com/@shop',
                           'https://www.tiktok.com/@shop/live\n', '@shop?query', None]:
                with self.assertRaisesRegex(ValueError, '^invalid_target$'):
                    await self.manager.start('sid', target, 1)
            for minutes in [0, 61, True, '10', 1.5]:
                with self.assertRaisesRegex(ValueError, '^invalid_minutes$'):
                    await self.manager.start('sid', '@shop', minutes)
            with self.assertRaisesRegex(ValueError, '^invalid_sessionid$'):
                await self.manager.start('--option', '@shop', 1)
            with self.assertRaisesRegex(RuntimeError, '^session_not_found$'):
                await self.manager.start('gone', '@shop', 1)
            for token in ['', 'bad token']:
                manager = studio.StudioCollector(8010, token, self.live.__contains__)
                with self.assertRaisesRegex(RuntimeError, '^collector_unavailable$'):
                    await manager.start('sid', '@shop', 1)
            spawn.assert_not_called()

    async def test_duplicate_during_spawn_and_shutdown_while_starting(self):
        entered = asyncio.Event()
        release = asyncio.Event()
        spawn = asyncio.create_subprocess_exec

        async def delayed(*args, **kwargs):
            entered.set()
            await release.wait()
            return await spawn(*args, **kwargs)

        with patch.object(asyncio, 'create_subprocess_exec', delayed):
            first = asyncio.create_task(self.manager.start('sid', '@shop', 1))
            await asyncio.wait_for(entered.wait(), 2)
            self.assertEqual(self.manager.snapshot('sid')['state'], 'starting')
            with self.assertRaisesRegex(RuntimeError, '^collector_busy$'):
                await self.manager.start('sid', '@second', 1)
            shutdown = asyncio.create_task(self.manager.close())
            await self.until(lambda: self.manager.snapshot('sid')['state'] == 'stopping')
            release.set()
            await asyncio.wait_for(asyncio.gather(first, shutdown), 3)
        self.assertEqual(self.manager.snapshot('sid')['state'], 'stopped')
        with self.assertRaisesRegex(RuntimeError, '^collector_unavailable$'):
            await self.manager.start('sid', '@shop', 1)

    async def test_session_disappears_and_shutdown_reaps_stuck_child(self):
        await self.manager.start('sid', '@shop', 1)
        await self.manager.start('other', '@stall', 1)
        await self.until(lambda: len(list(self.private.glob('*/ready'))) == 2)
        self.live.remove('sid')
        await self.until(lambda: self.manager.snapshot('sid')['state'] == 'stopped')
        self.assertEqual(self.manager.snapshot('other')['state'], 'running')
        await asyncio.wait_for(self.manager.close(), 3)
        self.assertEqual(self.manager.snapshot('other')['state'], 'stopped')
        self.assertEqual(len(list(self.private.glob('*/stopped'))), 1)

    async def test_exit_before_first_heartbeat_reports_only_fixed_reasons(self):
        for name, state, reason in [('offline', 'error', 'provider_error'),
                                    ('unexpected', 'error', 'collector_error'),
                                    ('done', 'stopped', 'duration')]:
            await self.manager.start('sid', name, 1)
            await self.until(lambda: self.manager.snapshot('sid')['state'] == state)
            self.assertEqual(self.manager.snapshot('sid')['reason'], reason)

    async def test_missing_interpreter_allows_a_retry(self):
        with patch.object(studio, '_PYTHON', self.private / 'missing'):
            with self.assertRaisesRegex(RuntimeError, '^collector_unavailable$'):
                await self.manager.start('sid', '@shop', 1)
        self.assertEqual(self.manager.snapshot('sid')['state'], 'error')
        self.assertEqual((await self.manager.start('sid', '@shop', 1))['state'], 'running')
