import asyncio
import contextlib
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import FormData, web
from aiohttp.test_utils import TestClient, TestServer

from server.comment_queue import CommentQueueManager
from server.routes import (
    api_comment, api_comment_status, api_comment_queue, api_comment_control,
    human, humanaudio, interrupt_talk, set_audiotype,
)
from avatars.base_avatar import BaseAvatar
from llm import llm_response
from scripts.replay_comments import main as replay_comments


def event(cid='http-1'):
    return dict(sessionid='http-session', source='simulated', live_id='http-live',
                comment_id=cid, text='M220 giá bao nhiêu?', created_at='2026-12-01T10:00:00+07:00')


class CommentHTTPTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_source_auth_sid_and_duplicate_contract(self):
        self.app['comment_api_token'] = 'local-test-token'
        native = event() | {'source': 'tiktok'}
        with patch('server.routes.get_session', side_effect=AssertionError('auth first')):
            for headers in ({}, {'Authorization': 'Bearer wrong'}):
                denied = await self.client.post('/api/comments', json=native, headers=headers)
                self.assertEqual(denied.status, 401)
        auth = {'Authorization': 'Bearer local-test-token'}
        missing = await self.client.post('/api/comments', json=native | {'sessionid': 'missing'}, headers=auth)
        self.assertEqual(missing.status, 404)
        first = await self.client.post('/api/comments', json=native, headers=auth)
        self.assertEqual(first.status, 202)
        first_data = (await first.json())['data']
        self.assertEqual(first_data['status'], 'accepted')
        duplicate = await self.client.post('/api/comments', json=native, headers=auth)
        self.assertEqual(duplicate.status, 200)
        duplicate_data = (await duplicate.json())['data']
        self.assertEqual(duplicate_data['status'], 'duplicate')
        self.assertEqual(duplicate_data['request_id'], first_data['request_id'])
        self.assertTrue(await asyncio.to_thread(self.called.wait, 1))
        self.assertEqual(len(self.received), 1)
        self.assertEqual(self.received[0]['_comment_source'], 'tiktok')
        invalid = await self.client.post('/api/comments', json=native | {'source': 'facebook'}, headers=auth)
        self.assertEqual(invalid.status, 400)

    async def asyncSetUp(self):
        self.received = []
        self.called = threading.Event()
        self.avatar = SimpleNamespace(sessionid='http-session', is_speaking=lambda:False,
                                      flush_talk=lambda:None, put_msg_txt=lambda *a:None)

        def process(text, avatar, info):
            self.received.append(info)
            self.called.set()

        self.manager = CommentQueueManager(processor=process, audio_timeout=5)
        self.app = web.Application()
        self.app['comment_queue_manager'] = self.manager
        self.app['comment_api_token'] = ''
        self.app.router.add_post('/api/comments', api_comment)
        self.app.router.add_get('/api/comments/{request_id}', api_comment_status)
        self.app.router.add_get('/api/comment-queue', api_comment_queue)
        self.app.router.add_post('/api/comment-controls', api_comment_control)
        self.app.router.add_post('/human', human)
        self.app.router.add_post('/humanaudio', humanaudio)
        self.app.router.add_post('/interrupt_talk', interrupt_talk)
        self.app.router.add_post('/set_audiotype', set_audiotype)
        self.patch = patch('server.routes.get_session', side_effect=lambda req, sid: self.avatar if sid == 'http-session' else None)
        self.patch.start()
        self.client = TestClient(TestServer(self.app))
        await self.client.start_server()

    async def asyncTearDown(self):
        self.manager.close()
        self.patch.stop()
        await self.client.close()

    async def test_real_http_accepts_deduplicates_and_exposes_bound_request(self):
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)
        first = (await response.json())['data']
        self.assertTrue(await asyncio.to_thread(self.called.wait, 1))
        duplicate = await self.client.post('/api/comments', json=event())
        self.assertEqual(duplicate.status, 200)
        data = (await duplicate.json())['data']
        self.assertEqual(data['status'], 'duplicate')
        self.assertEqual(data['request_id'], first['request_id'])
        info = self.received[0]
        self.assertTrue(self.manager.mark_audio_end('http-session', info['_comment_source'],
            info['_comment_live_id'], info['_comment_id'], info['_comment_request_id']))
        status = await self.client.get('/api/comments/'+first['request_id'], params={'sessionid':'http-session'})
        result = (await status.json())['data']
        self.assertEqual(result['status'], 'completed')
        self.assertNotIn('text', result)
        self.assertEqual(len(self.received), 1)

    async def test_queue_snapshot_is_bounded_public_and_authenticates_before_session_lookup(self):
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

        self.app['comment_api_token'] = 'local-test-token'
        with patch('server.routes.get_session', side_effect=AssertionError('session lookup must follow auth')):
            denied = await self.client.get('/api/comment-queue', params={'sessionid': 'http-session'})
        self.assertEqual(denied.status, 401)
        self.assertNotIn('local-test-token', await denied.text())

        response = await self.client.get(
            '/api/comment-queue', params={'sessionid': 'http-session'},
            headers={'Authorization': 'Bearer local-test-token'},
        )
        self.assertEqual(response.status, 200)
        data = (await response.json())['data']
        self.assertEqual(data['sessionid'], 'http-session')
        self.assertEqual(data['queue_limit'], 10)
        self.assertLessEqual(len(data['recent']), 20)
        self.assertNotIn('local-test-token', repr(data))
        for record in data['recent'] + data['waiting'] + ([data['active']] if data['active'] else []):
            self.assertFalse({'avatar', 'cancel_event', 'done', 'started_at', 'exception'} & record.keys())

    async def test_queue_snapshot_creates_empty_queue_only_for_live_session(self):
        response = await self.client.get('/api/comment-queue', params={'sessionid': 'http-session'})
        self.assertEqual(response.status, 200)
        data = (await response.json())['data']
        self.assertIsNone(data['active'])
        self.assertEqual(data['waiting'], [])
        self.assertEqual(data['recent'], [])

        response = await self.client.get('/api/comment-queue', params={'sessionid': 'missing'})
        self.assertEqual(response.status, 404)

    async def test_control_authenticates_before_reading_body_and_enforces_exact_schema(self):
        self.app['comment_api_token'] = 'local-test-token'
        denied = await self.client.post(
            '/api/comment-controls', data=b'not-json',
            headers={'Authorization': 'Bearer incorrect'},
        )
        self.assertEqual(denied.status, 401)
        self.assertNotIn('local-test-token', await denied.text())

        extra = await self.client.post(
            '/api/comment-controls', json={
                'sessionid': 'http-session', 'action': 'pause_intake', 'extra': True,
            }, headers={'Authorization': 'Bearer local-test-token'},
        )
        self.assertEqual(extra.status, 400)

        malformed = await self.client.post(
            '/api/comment-controls', data=b'{',
            headers={'Authorization': 'Bearer local-test-token'},
        )
        self.assertEqual(malformed.status, 400)

        oversized = await self.client.post(
            '/api/comment-controls', data=b'x' * 8193,
            headers={'Authorization': 'Bearer local-test-token'},
        )
        self.assertEqual(oversized.status, 413)

        missing_id = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'cancel_waiting',
        }, headers={'Authorization': 'Bearer local-test-token'})
        self.assertEqual(missing_id.status, 400)

        invalid_action = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'flush_all',
        }, headers={'Authorization': 'Bearer local-test-token'})
        self.assertEqual(invalid_action.status, 400)

    async def test_pause_resume_rejects_request_id_without_changing_queue_flags(self):
        for action in ('pause_intake', 'resume_intake', 'pause_processing', 'resume_processing'):
            with self.subTest(action=action):
                response = await self.client.post('/api/comment-controls', json={
                    'sessionid': 'http-session', 'action': action,
                    'request_id': 'unrelated-request',
                })
                self.assertEqual(response.status, 400)
        response = await self.client.get('/api/comment-queue', params={
            'sessionid': 'http-session',
        })
        data = (await response.json())['data']
        self.assertFalse(data['intake_paused'])
        self.assertFalse(data['processing_paused'])

    async def test_control_pause_preserves_duplicates_and_returns_stable_conflicts(self):
        self.app['comment_api_token'] = 'local-test-token'
        auth = {'Authorization': 'Bearer local-test-token'}
        first = await self.client.post('/api/comments', json=event(), headers=auth)
        first_id = (await first.json())['data']['request_id']
        paused = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'pause_intake',
        }, headers=auth)
        self.assertEqual(paused.status, 200)
        self.assertEqual((await paused.json())['data']['status'], 'paused')

        duplicate = await self.client.post('/api/comments', json=event(), headers=auth)
        self.assertEqual(duplicate.status, 200)
        self.assertEqual((await duplicate.json())['data']['request_id'], first_id)
        new_comment = await self.client.post('/api/comments', json=event('new'), headers=auth)
        self.assertEqual(new_comment.status, 409)

        stale = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'cancel_waiting', 'request_id': 'stale',
        }, headers=auth)
        self.assertEqual(stale.status, 404)
        unknown = await self.client.post('/api/comment-controls', json={
            'sessionid': 'missing', 'action': 'resume_intake',
        }, headers=auth)
        self.assertEqual(unknown.status, 404)

    async def test_control_cancels_exact_waiter_and_stops_active_record(self):
        self.app['comment_api_token'] = 'local-test-token'
        auth = {'Authorization': 'Bearer local-test-token'}
        flushed = threading.Event()
        self.avatar.flush_talk = lambda: flushed.set()
        first = await self.client.post('/api/comments', json=event('active'), headers=auth)
        active_id = (await first.json())['data']['request_id']
        second = await self.client.post('/api/comments', json=event('waiting'), headers=auth)
        waiting_id = (await second.json())['data']['request_id']

        cancelled = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'cancel_waiting', 'request_id': waiting_id,
        }, headers=auth)
        self.assertEqual(cancelled.status, 200)
        self.assertEqual((await cancelled.json())['data']['status'], 'cancelled')
        not_waiting = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'cancel_waiting', 'request_id': active_id,
        }, headers=auth)
        self.assertEqual(not_waiting.status, 409)

        stopped = await self.client.post('/api/comment-controls', json={
            'sessionid': 'http-session', 'action': 'stop_speaking', 'request_id': active_id,
        }, headers=auth)
        self.assertEqual(stopped.status, 200)
        self.assertEqual((await stopped.json())['data']['status'], 'stopping')
        self.assertTrue(await asyncio.to_thread(flushed.wait, 1))

    async def test_answer_evidence_is_attached_to_matching_comment_request(self):
        self.manager.close()
        delivered = threading.Event()
        self.avatar.put_msg_txt = lambda *_: delivered.set()
        self.manager = CommentQueueManager(processor=llm_response, audio_timeout=5)
        self.app['comment_queue_manager'] = self.manager
        self.app['comment_api_token'] = 'local-test-token'
        self.avatar.flush_talk = lambda: None
        self.avatar.is_speaking = lambda: False
        auth = {'Authorization': 'Bearer local-test-token'}

        with patch('llm.answer_question_with_trace', return_value=({
            'status': 'ok', 'answer': 'Chuột M220 giá 299.000 đồng.', 'product_ids': ['M220'],
        }, {})):
            response = await self.client.post('/api/comments', json=event('answer'), headers=auth)
            self.assertEqual(response.status, 202)
            request_id = (await response.json())['data']['request_id']
            self.assertTrue(await asyncio.to_thread(delivered.wait, 1))

        auth = {'Authorization': 'Bearer local-test-token'}
        status = await self.client.get(
            f'/api/comments/{request_id}', params={'sessionid': 'http-session'}, headers=auth,
        )
        data = (await status.json())['data']
        self.assertEqual(data['status'], 'enqueued')
        self.assertEqual(data.get('answer'), 'Chuột M220 giá 299.000 đồng.')
        self.assertEqual(data.get('product_ids'), ['M220'])
        self.assertEqual(data.get('agent_status'), 'ok')
        self.assertNotIn('text', data)

        snapshot = await self.client.get(
            '/api/comment-queue', params={'sessionid': 'http-session'}, headers=auth,
        )
        recent = (await snapshot.json())['data']['recent']
        evidence = next(item for item in recent if item['request_id'] == request_id)
        self.assertEqual(evidence['answer'], 'Chuột M220 giá 299.000 đồng.')

    async def test_quynh_cli_reaches_real_http_queue_with_six_unique_answers(self):
        """Real urllib/aiohttp transport; speech is deliberately simulated."""
        finished = threading.Event()
        order = []
        self.avatar.send_msg = lambda msg: None

        def simulated_speech(text, avatar, info):
            order.append(info['_comment_id'])
            BaseAvatar.notify(avatar, dict(info, status='end'))
            if len(order) == 6:
                finished.set()

        self.manager.processor = simulated_speech
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / 'replay.json'
            with contextlib.redirect_stdout(io.StringIO()):
                code = await asyncio.to_thread(replay_comments, [
                    '--base-url', str(self.client.make_url('')).rstrip('/'),
                    '--session-id', 'http-session', '--output', str(report),
                ])
            self.assertEqual(code, 0)
            data = json.loads(report.read_text())
        self.assertTrue(await asyncio.to_thread(finished.wait, 1))
        self.assertEqual([item['status'] for item in data['results']], ['accepted'] * 6 + ['duplicate'])
        self.assertEqual(data['results'][0]['request_id'], data['results'][6]['request_id'])
        self.assertEqual(order, [f'mock-comment-{i:03}' for i in range(1, 7)])
        self.assertTrue(data['success'])

    async def test_quynh_wrapper_maps_platform_and_preserves_original_id(self):
        fixture = dict(source='mock', platform='facebook', live_video_id='mock-live-01',
            comment_id='mock-comment-001', message='Chuột Delux M618 Mini còn hàng không?',
            created_at='2026-11-27T10:00:00Z')
        response = await self.client.post('/api/comments', json={'sessionid':'http-session','event':fixture})
        self.assertEqual(response.status, 202)
        self.assertTrue(await asyncio.to_thread(self.called.wait, 1))
        self.assertEqual(self.received[0]['_comment_live_id'], '["facebook","mock-live-01"]')
        self.assertEqual(self.received[0]['_comment_id'], 'mock-comment-001')

    async def test_invalid_oversized_and_missing_session_never_invoke_processor(self):
        for item in [event() | {'text':' '}, event() | {'text':'x'*501},
                     event() | {'created_at':'2026-12-01T10:00:00'}, event() | {'extra':True}]:
            response = await self.client.post('/api/comments', json=item)
            self.assertEqual(response.status, 400)
        response = await self.client.post('/api/comments', json=event() | {'sessionid':'missing'})
        self.assertEqual(response.status, 404)
        response = await self.client.post('/api/comments', data=b'x'*8193)
        self.assertEqual(response.status, 413)
        async def chunks():
            yield b' ' * 5000
            yield b' ' * 5000
        response = await self.client.post('/api/comments', data=chunks())
        self.assertEqual(response.status, 413)
        self.assertEqual(self.received, [])

    async def test_configured_token_is_required_for_submit_and_status(self):
        self.app['comment_api_token'] = 'local-test-token'
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 401)
        response = await self.client.post('/api/comments', json=event(), headers={'Authorization':'Bearer wrong'})
        self.assertEqual(response.status, 401)
        response = await self.client.post('/api/comments', json=event(), headers={'Authorization':'Bearer local-test-token'})
        self.assertEqual(response.status, 202)
        rid = (await response.json())['data']['request_id']
        response = await self.client.get('/api/comments/'+rid, params={'sessionid':'http-session'})
        self.assertEqual(response.status, 401)

    async def test_lan_without_token_is_refused_before_reading_body(self):
        response = await api_comment(SimpleNamespace(app=self.app, headers={}, remote='192.168.1.20'))
        self.assertEqual(response.status, 403)
        self.assertEqual(self.received, [])

    async def test_manual_human_does_not_interrupt_active_comment(self):
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)
        response = await self.client.post('/human', json={'sessionid':'http-session','type':'echo','text':'Other speech','interrupt':True})
        self.assertEqual(response.status, 409)

    async def test_closed_manager_and_existing_manual_speech_are_explicit_errors(self):
        self.avatar.is_speaking = lambda:True
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 409)
        self.avatar.is_speaking = lambda:False
        self.manager.close()
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 503)

    async def test_manual_echo_owns_avatar_until_actual_audio_end(self):
        manual = []
        self.avatar.put_msg_txt = lambda *args: manual.append(args)
        self.avatar.send_msg = lambda _: None
        response = await self.client.post('/human', json={
            'sessionid':'http-session', 'type':'echo', 'text':'Manual speech',
        })
        self.assertEqual(response.status, 200)
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 409)
        self.assertEqual(self.received, [])
        BaseAvatar.notify(self.avatar, {**manual[0][1], 'status':'end'})
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

    async def test_old_manual_chat_finishes_before_comments_can_start(self):
        started, release, delivered = (threading.Event() for _ in range(3))
        self.addCleanup(release.set)
        manual = []
        def answer(*_, **kwargs):
            started.set()
            release.wait(2)
            return {'status':'ok', 'answer':'Manual answer', 'product_ids':[]}, {}
        def put_msg(*args):
            manual.append(args)
            delivered.set()
        self.avatar.put_msg_txt = put_msg
        self.avatar.send_msg = lambda _: None
        self.app['llm_response'] = llm_response
        with patch('llm.answer_question_with_trace', side_effect=answer):
            response = await self.client.post('/human', json={
                'sessionid':'http-session', 'type':'chat', 'text':'Manual question',
            })
            self.assertEqual(response.status, 200)
            self.assertTrue(await asyncio.to_thread(started.wait, 1))
            response = await self.client.post('/api/comments', json=event())
            self.assertEqual(response.status, 409)
            release.set()
            self.assertTrue(await asyncio.to_thread(delivered.wait, 1))
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 409)
        BaseAvatar.notify(self.avatar, {**manual[0][1], 'status':'end'})
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

    async def test_manual_failure_releases_ownership_and_cancels_queued_frames(self):
        manual = []
        self.avatar.put_msg_txt = lambda *args: manual.append(args)
        await self.client.post('/human', json={
            'sessionid':'http-session', 'type':'echo', 'text':'Manual speech',
        })
        metadata = manual[0][1]
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 409)
        metadata['_on_manual_speech_error']('TTS unavailable')
        self.assertTrue(metadata['_cancel_event'].is_set())
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

    async def test_manual_agent_error_response_keeps_legacy_fallback_speech(self):
        manual, delivered = [], threading.Event()
        self.avatar.put_msg_txt = lambda *args: (manual.append(args), delivered.set())
        self.app['llm_response'] = llm_response
        with patch('llm.answer_question_with_trace', return_value=({
            'status':'error', 'answer':'Vui lòng thử lại.', 'product_ids':[],
        }, {})):
            response = await self.client.post('/human', json={
                'sessionid':'http-session', 'type':'chat', 'text':'Manual question',
            })
            self.assertEqual(response.status, 200)
            self.assertTrue(await asyncio.to_thread(delivered.wait, 1))
        self.assertEqual(manual[0][0], 'Vui lòng thử lại.')
        self.assertIn('_on_manual_speech_end', manual[0][1])
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 409)

    async def test_empty_manual_echo_does_not_leave_ownership_pending(self):
        await self.client.post('/human', json={
            'sessionid':'http-session', 'type':'echo', 'text':'',
        })
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

    async def test_comment_input_requires_supported_playback_transport(self):
        for transport in ('virtualcam', 'rtmp'):
            with self.subTest(transport=transport):
                self.app['opt'] = SimpleNamespace(transport=transport)
                response = await self.client.post('/api/comments', json=event())
                self.assertEqual(response.status, 409)
                self.assertEqual(self.received, [])
        self.app['opt'] = SimpleNamespace(transport='rtcpush')
        response = await self.client.post('/api/comments', json=event())
        self.assertEqual(response.status, 202)

    async def test_excessively_nested_json_is_invalid_without_invoking_processor(self):
        response = await self.client.post('/api/comments', data=b'[' * 4000 + b'0' + b']' * 4000)
        self.assertEqual(response.status, 400)
        self.assertEqual(self.received, [])

    async def test_upload_owns_avatar_until_its_audio_end(self):
        uploaded = []
        self.avatar.put_audio_file = lambda *args:uploaded.append(args)
        self.avatar.send_msg = lambda _:None
        form = FormData()
        form.add_field('sessionid','http-session')
        form.add_field('file',b'test audio',filename='test.wav',content_type='audio/wav')
        response = await self.client.post('/humanaudio',data=form)
        self.assertEqual(response.status,200)
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,409)
        BaseAvatar.notify(self.avatar,{**uploaded[0][1],'status':'end'})
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,202)

    async def test_interrupt_cancels_old_metadata_without_releasing_new_echo(self):
        manual = []
        self.avatar.put_msg_txt = lambda *args:manual.append(args)
        self.avatar.send_msg = lambda _:None
        for text, interrupt in [('old',False),('new',True)]:
            response = await self.client.post('/human',json={
                'sessionid':'http-session','type':'echo','text':text,'interrupt':interrupt,
            })
            self.assertEqual(response.status,200)
        self.assertTrue(manual[0][1]['_cancel_event'].is_set())
        self.assertFalse(manual[1][1]['_cancel_event'].is_set())
        BaseAvatar.notify(self.avatar,{**manual[0][1],'status':'end'})
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,409)
        BaseAvatar.notify(self.avatar,{**manual[1][1],'status':'end'})
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,202)

    async def test_untracked_custom_audio_explicitly_requires_reconnect_for_comments(self):
        self.avatar.set_custom_state = lambda _:None
        response = await self.client.post('/set_audiotype',json={'sessionid':'http-session','audiotype':2})
        self.assertEqual(response.status,200)
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,409)
        self.assertIn('reconnect',(await response.json())['msg'])
        await self.client.post('/interrupt_talk',json={'sessionid':'http-session'})
        response = await self.client.post('/api/comments',json=event())
        self.assertEqual(response.status,409)

    async def test_uncaught_manual_executor_error_releases_ownership(self):
        self.app['llm_response'] = lambda *_: (_ for _ in ()).throw(RuntimeError('manual executor failed'))
        response = await self.client.post('/human',json={
            'sessionid':'http-session','type':'chat','text':'question',
        })
        self.assertEqual(response.status,200)
        deadline = time.monotonic()+1
        while True:
            response = await self.client.post('/api/comments',json=event())
            if response.status != 409 or time.monotonic() >= deadline:
                break
        self.assertEqual(response.status,202)


if __name__ == '__main__':
    unittest.main()
