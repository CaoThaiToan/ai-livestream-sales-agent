"""Offline Studio regressions using a verified catalogue and a stub provider."""
import json
import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import threading
import unittest
from unittest.mock import patch

from agent.service import answer_question_with_trace
from scripts.launch_studio import graph_context
from server.comment_queue import CommentQueueManager


def completion(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


class StudioAnswers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = tempfile.TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.env = dict(graph_context(Path(root.name)), KOL_STUDIO='1',
                       LLM_PROVIDER='gemini', GEMINI_API_KEY='unit-test')

    def setUp(self):
        self.enterContext(patch.dict(os.environ, self.env, clear=True))
        client = self.enterContext(patch('openai.OpenAI'))
        self.create = client.return_value.chat.completions.create

    def ask(self, text):
        return answer_question_with_trace('room', text, request_id='offline')

    def test_greeting_and_acknowledgement_match_the_spoken_gesture_without_provider(self):
        from avatars.studio_motion import studio_label

        del os.environ['GEMINI_API_KEY']
        for text, fragment, label in (
            ('Xin chào shop!', 'chào', 'greet'),
            ('Chào cả nhà 👋', 'chào', 'greet'),
            ('Hello shop', 'chào', 'greet'),
            ('hi ad', 'chào', 'greet'),
            ('ok rồi shop', 'cảm ơn', 'thanks'),
        ):
            with self.subTest(text=text):
                reply, trace = self.ask(text)
                self.assertFalse(trace['provider']['call_attempted'])
                self.assertEqual(reply['product_ids'], [])
                self.assertIn(fragment, reply['answer'].lower())
                self.assertNotIn('mã sản phẩm', reply['answer'])
                self.assertEqual(studio_label(text, reply['answer'], reply['status']), label)
        self.create.assert_not_called()

    def test_greeting_never_hides_a_product_question(self):
        for text in ('Xin chào shop, M220 giá bao nhiêu?', 'Ok rồi shop, M220 còn hàng không?'):
            self.create.side_effect = TimeoutError()
            _, trace = self.ask(text)
            self.assertTrue(trace['provider']['call_attempted'], text)

    def test_identity_works_locally_even_without_provider(self):
        del os.environ['GEMINI_API_KEY']
        for q in ('bạn là ai', 'Bạn là ai?', 'Ban la ai ạ?', 'Em là ai vậy?'):
            reply, trace = self.ask(q)
            self.assertIn('trợ lý AI', reply['answer'])
            self.assertNotEqual(reply['status'], 'error')
            self.assertFalse(trace['provider']['call_attempted'])
            self.assertFalse(trace['evidence_recorded'])
        self.create.assert_not_called()

    def test_catalog_examples_are_actual_graph_matches(self):
        for q in ('bên bạn có các sản phẩm nào?', 'hạn hãy giới thiệu cho tôi 1 vài sản phẩm của bạn',
                  'Giới thiệu vài sản phẩm đi shop'):
            reply, trace = self.ask(q)
            ids = reply['product_ids']
            self.assertEqual(len(ids), 3, q)
            sub = trace['retrieval']['subqueries'][0]
            self.assertTrue(set(ids) <= set(sub['final_ids']))
            for pid in ids:
                facts = {f['predicate']: f['literal_value'] for f in sub['evidence'] if f['subject_id'] == pid}
                self.assertIn(facts['name'], reply['answer'])
                self.assertGreater(int(facts['stock']), 0)
        self.create.assert_not_called()

    def test_bad_reply_is_retried_once_without_bypassing_evidence(self):
        valid = dict(answer='Dạ, chuột M220 có giá 299 nghìn đồng.', status='ok', product_ids=['SP001'])
        self.create.side_effect = [completion('{'), completion(json.dumps(valid))]
        reply, trace = self.ask('M220 giá bao nhiêu?')
        self.assertEqual(reply, valid)
        self.assertEqual(trace['provider']['attempts'], 2)
        self.assertEqual(trace['provider']['first_failure'], 'invalid_json')
        self.assertEqual(self.create.call_count, 2)

    def test_unverified_reply_is_not_used_or_called_maintenance(self):
        self.create.return_value = completion(json.dumps(
            dict(answer='PRIVATE', status='ok', product_ids=['SP999'])))
        reply, trace = self.ask('Bạn là ai, M220 giá bao nhiêu?')
        self.assertEqual(reply['status'], 'error')
        self.assertNotIn('bảo trì', reply['answer'])
        self.assertNotIn('PRIVATE', json.dumps(trace))
        self.assertEqual(self.create.call_count, 2)
        self.assertEqual(trace['reason'], 'invalid_provider_response')

    def test_incomplete_evidence_and_timeouts_stay_separate(self):
        self.create.return_value = completion(json.dumps(dict(answer='Có', status='ok', product_ids=[])))
        reply, trace = self.ask('Mẫu này còn không?')
        self.assertEqual(reply['status'], 'error')
        self.assertEqual(trace['provider']['failure'], 'incomplete_evidence')
        self.create.side_effect = TimeoutError('PRIVATE')
        reply, trace = self.ask('M220 giá bao nhiêu?')
        self.assertEqual(trace['provider']['failure'], 'timeout')
        self.assertEqual(trace['provider']['attempts'], 1)
        self.assertNotIn('PRIVATE', json.dumps(trace))
        self.assertNotIn('bảo trì', reply['answer'])

    def test_unmatched_appliances_room_size_and_generic_consult_are_local(self):
        for text, expected in [
            ('Máy lọc ko khí', 'no_data'),
            ('loại nào lọc bụi sợi vải hiệu quả ạ', 'no_data'),
            ('Máy sưởi đi bạn zai, cái loại gì mà 500k ấy', 'no_data'),
            ('phòng trong aj cũng tầm 12-15m2 thôi', 'need_clarification'),
            ('20m²', 'need_clarification'),
            ('Tư vấn cho mình', 'need_clarification'),
        ]:
            with self.subTest(text=text):
                reply, trace = self.ask(text)
                self.assertEqual(reply['status'], expected)
                self.assertEqual(reply['product_ids'], [])
                self.assertFalse(trace['provider']['call_attempted'])
                self.assertFalse(trace['evidence_recorded'])
        self.create.assert_not_called()

    def test_outage_clarifies_policy_instead_of_asking_for_sku(self):
        self.create.side_effect = TimeoutError()
        for question, hint in [('Đơn đúng 300 nghìn giao hỏa tốc nội thành có miễn phí không?', 'giao'),
                               ('Máy bị rơi vỡ, nhận 3 ngày thì có được đổi theo lỗi nhà sản xuất?', 'đổi')]:
            reply, trace = self.ask(question)
            self.assertEqual(trace['reason'], 'studio_local_fallback')
            self.assertEqual(reply['status'], 'need_clarification')
            self.assertIn(hint, reply['answer'])

    def test_transient_outage_uses_only_verified_single_sku_or_clarification(self):
        outage = RuntimeError('PRIVATE')
        outage.status_code = 503
        self.create.side_effect = outage
        for text, expected, snippet in [
            ('M220 giá bao nhiêu?', 'ok', '299.000'),
            ('M220 còn hàng không?', 'ok', '15'),
            ('M618 Mini còn hàng không?', 'ok', 'hết hàng'),
            ('Tìm phụ kiện cho phòng trọ', 'need_clarification', 'sản phẩm'),
        ]:
            with self.subTest(text=text):
                reply, trace = self.ask(text)
                self.assertEqual(trace['provider']['failure'], 'http_503')
                self.assertEqual(trace['reason'], 'studio_local_fallback')
                self.assertEqual(reply['status'], expected)
                self.assertIn(snippet, reply['answer'])
                self.assertNotIn('PRIVATE', json.dumps(trace))
                self.assertEqual(bool(reply['product_ids']), expected == 'ok')
        self.create.side_effect = TimeoutError()
        reply, trace = self.ask('M220 giá bao nhiêu?')
        self.assertEqual(reply['status'], 'ok')
        self.assertEqual(trace['provider']['failure'], 'timeout')
        self.assertEqual(self.ask('M220 giá và bảo hành bao lâu?')[0]['status'], 'error')

    def test_purchase_acknowledgement_is_not_an_order_confirmation(self):
        for text in ('mua r', 'Mua 4 con r', 'Ok đã đặt nha bro', 'Mình mua rồi'):
            reply, trace = self.ask(text)
            self.assertIn('cảm ơn', reply['answer'])
            self.assertNotIn('xác nhận', reply['answer'])
            self.assertEqual(reply['status'], 'need_clarification')
            self.assertFalse(trace['provider']['call_attempted'])
        self.assertNotIn('cảm ơn', self.ask('Chưa mua nữa')[0]['answer'])
        self.create.assert_not_called()
        self.create.side_effect = TimeoutError()
        reply, trace = self.ask('Mình mua rồi mà bị lỗi, có được đổi không?')
        self.assertTrue(trace['provider']['call_attempted'])
        self.assertNotIn('cảm ơn', reply['answer'])

    def test_local_routing_does_not_mask_auth_errors_or_mix_other_questions(self):
        auth = RuntimeError('PRIVATE')
        auth.status_code = 401
        self.create.side_effect = auth
        for text in ('M220 giá bao nhiêu?', 'Máy lọc không khí và giá M220?', 'Mẫu này còn không?'):
            reply, trace = self.ask(text)
            self.assertEqual(reply['status'], 'error')
            self.assertEqual(trace['provider']['failure'], 'http_401')
        self.assertEqual(self.create.call_count, 3)

    def test_no_local_sales_claims_if_graph_invalid(self):
        with patch.dict(os.environ, {'AGENT_GRAPH_VERSION': 'invalid'}):
            for text in ('Máy lọc ko khí', 'M220 giá?', 'Tư vấn cho mình'):
                reply, trace = self.ask(text)
                self.assertEqual((reply['status'], trace['reason']), ('error', 'retrieval_error'))
        self.create.assert_not_called()

    def test_tiktok_queue_recovers_from_fast_503_and_timeout_without_duplicate_speech(self):
        outage = RuntimeError('PRIVATE')
        outage.status_code = 503
        self.create.side_effect = [outage, outage, TimeoutError('PRIVATE')]
        self.enterContext(patch('agent.service.time.sleep'))
        manager = CommentQueueManager()
        self.addCleanup(manager.close)
        spoken = []
        done = threading.Event()

        def play(answer, info):
            spoken.append((info['_comment_id'], answer))
            manager.mark_audio_end('room', 'tiktok', 'live', info['_comment_id'], info['_comment_request_id'])
            if len(spoken) == 3:
                done.set()

        manager.register_session('room', SimpleNamespace(sessionid='room', put_msg_txt=play))
        for cid, text in [('a', 'M220 giá?'), ('b', 'M618 còn hàng không?'), ('c', 'Máy lọc ko khí')]:
            result = manager.submit(dict(sessionid='room', source='tiktok', live_id='live',
                                         comment_id=cid, text=text, created_at='2026-12-17T12:00:00Z'))
            self.assertEqual(result['status'], 'accepted')
        self.assertTrue(done.wait(5))
        snapshot = manager.snapshot('room')
        self.assertEqual(snapshot['stats']['completed'], 3)
        self.assertEqual(snapshot['stats']['failed'], 0)
        self.assertEqual([cid for cid, answer in spoken], ['a', 'b', 'c'])
        self.assertEqual(self.create.call_count, 3)
        self.assertNotIn('PRIVATE', json.dumps(snapshot))
        self.assertNotIn('provider', json.dumps(snapshot))
