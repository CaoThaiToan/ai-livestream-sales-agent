"""TikTok routing and accounting through the real session queue."""

import threading
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from server.comment_queue import CommentQueueManager


def comment(cid, text, **fields):
    return dict(sessionid='s', source='tiktok', live_id='room', comment_id=cid,
                text=text, created_at='2026-12-14T09:34:20+00:00') | fields


class SalesQueueTests(unittest.TestCase):
    def queue(self, processor=None, **kwargs):
        manager = CommentQueueManager(processor=processor, **kwargs)
        self.addCleanup(manager.close)
        manager.register_session('s', SimpleNamespace(), start_worker=processor is not None)
        return manager

    def test_waiting_aliases_share_one_slot_even_when_full_and_keep_their_ids(self):
        manager = self.queue(queue_size=1)
        leader = manager.submit(comment('a', 'M220 giá bao nhiêu?'))
        follower = comment('b', 'Giá SP001?')
        grouped = manager.submit(follower)
        self.assertEqual(grouped['status'], 'grouped')
        self.assertNotEqual(grouped['request_id'], leader['request_id'])
        self.assertEqual(grouped['record']['grouped_into'], leader['request_id'])
        duplicate = manager.submit(follower)
        self.assertEqual(duplicate['status'], 'duplicate')
        self.assertEqual(duplicate['request_id'], grouped['request_id'])
        self.assertEqual(manager.submit(comment('c', 'M220 còn hàng không?'))['status'], 'full')
        snapshot = manager.snapshot('s')
        self.assertEqual(len(snapshot['waiting']), 1)
        self.assertEqual(snapshot['waiting'][0]['group_size'], 2)
        self.assertEqual(snapshot['stats']['received'], 2)
        self.assertEqual(snapshot['stats']['accepted'], 1)
        self.assertEqual(snapshot['stats']['grouped'], 1)
        self.assertEqual(snapshot['recent'][-1]['grouped_into'], leader['request_id'])
        self.assertFalse(manager.mark_audio_end('s', 'tiktok', 'room', 'b', grouped['request_id']))

    def test_grouping_is_scoped_by_session_room_source_and_age_from_leader(self):
        manager = self.queue()
        manager.register_session('other-sid', SimpleNamespace(), start_worker=False)
        with patch('server.comment_queue.time.monotonic', return_value=100) as clock:
            leader = manager.submit(comment('a', 'SP001 còn hàng không?'))
            for changes in ({'sessionid': 'other-sid'}, {'live_id': 'another'},
                            {'source': 'simulated'}, {'source': 'replay'}):
                other = manager.submit(comment('a', 'SP001 còn hàng không?', **changes))
                self.assertEqual(other['status'], 'accepted')
            clock.return_value = 114
            self.assertEqual(manager.submit(comment('b', 'M220 còn hàng không?'))['status'], 'grouped')
            clock.return_value = 116
            new = manager.submit(comment('c', 'M220 còn hàng không?'))
            self.assertEqual(new['status'], 'accepted')
            self.assertEqual(manager.submit(comment('d', 'M220 còn hàng không?'))['record']['grouped_into'], new['request_id'])
        self.assertEqual(manager.snapshot('other-sid')['stats']['received'], 1)
        self.assertEqual(manager.get_by_request_id('s', leader['request_id'])['group_size'], 2)

    def test_spam_and_off_topic_do_not_take_slots_or_displace_waiters_from_history(self):
        manager = self.queue(history_size=1, queue_size=1)
        pending = manager.submit(comment('keep', 'Xin tư vấn chuột'))
        spam = manager.submit(comment('spam', '🔥🔥🔥'))
        self.assertEqual(spam['status'], 'filtered')
        self.assertEqual(spam['record']['skip_reason'], 'spam')
        self.assertEqual(manager.submit(comment('spam', '🔥🔥🔥'))['status'], 'duplicate')
        unrelated = manager.submit(comment('noise', 'Tỷ số bóng đá hôm nay?'))
        self.assertEqual(unrelated['record']['skip_reason'], 'off_topic')
        self.assertIsNone(manager.get_by_request_id('s', spam['request_id']))
        manager.apply_control('s', 'pause_intake')
        self.assertEqual(manager.submit(comment('another', '🔥🔥🔥'))['status'], 'paused')
        manager.apply_control('s', 'cancel_waiting', pending['request_id'])
        stats = manager.snapshot('s')['stats']
        self.assertEqual(stats['received'], 3)
        self.assertEqual(stats['filtered'], 2)
        self.assertEqual(stats['spam'], 1)
        self.assertEqual(stats['off_topic'], 1)
        self.assertEqual(stats['cancelled'], 1)
        self.assertEqual(stats['completed'], 0)
        self.assertFalse(manager.has_pending('s'))

    def test_active_question_groups_once_then_allows_a_fresh_turn_after_audio(self):
        started = threading.Event()
        calls = []

        def process(_text, _avatar, info):
            calls.append(info['_comment_id'])
            started.set()

        manager = self.queue(process)
        leader = manager.submit(comment('a', 'M220 giá bao nhiêu?'))
        self.assertTrue(started.wait(2))
        self.assertEqual(manager.submit(comment('b', 'Giá SP001?'))['status'], 'grouped')
        self.assertEqual(manager.snapshot('s')['active']['group_size'], 2)
        for _ in range(2):
            self.assertTrue(manager.mark_audio_end('s', 'tiktok', 'room', 'a', leader['request_id']))
        started.clear()
        self.assertEqual(manager.submit(comment('c', 'Giá SP001?'))['status'], 'accepted')
        self.assertTrue(started.wait(2))
        self.assertEqual(calls, ['a', 'c'])
        self.assertEqual(manager.snapshot('s')['stats']['completed'], 1)

    def test_worker_resumes_with_orders_then_price_and_stock_then_fifo_normal(self):
        finished = threading.Event()
        calls = []

        def process(_text, _avatar, info):
            cid = info['_comment_id']
            calls.append(cid)
            if cid == 'n1':
                info['_on_speech_error']('tts failed')
            else:
                manager.mark_audio_end('s', info['_comment_source'], 'room', cid, info['_comment_request_id'])
            if len(calls) == 6:
                finished.set()

        manager = self.queue(process, history_size=1)
        manager.apply_control('s', 'pause_processing')
        for event in (comment('n1', 'Bảo hành bao lâu?'), comment('p', 'Giá SP001?'),
                      comment('o1', 'Chốt M220'), comment('n2', '🔥🔥🔥', source='simulated'),
                      comment('s', 'M220 còn hàng không?'), comment('o2', 'Chốt M220')):
            self.assertEqual(manager.submit(event)['status'], 'accepted')
        waiting = manager.snapshot('s')['waiting']
        self.assertEqual([r['priority'] for r in waiting], [2, 2, 1, 1, 0, 0])
        manager.apply_control('s', 'resume_processing')
        self.assertTrue(finished.wait(2))
        self.assertEqual(calls, ['o1', 'o2', 'p', 's', 'n1', 'n2'])
        stats = manager.snapshot('s')['stats']
        self.assertEqual(stats['received'], 6)
        self.assertEqual(stats['completed'], 5)
        self.assertEqual(stats['failed'], 1)
        self.assertEqual(stats['cancelled'], 0)

    def test_continuous_orders_cannot_push_older_questions_back_forever(self):
        manager = self.queue()
        manager.submit(comment('old', 'Bảo hành bao lâu?'))
        for index in range(7):
            manager.submit(comment(str(index), 'Chốt M220'))
        ids = [entry['comment_id'] for entry in manager.snapshot('s')['waiting']]
        self.assertEqual(ids, ['0', '1', '2', '3', '4', 'old', '5', '6'])

    def test_stop_counts_once_after_cleanup_even_if_history_disabled(self):
        active = threading.Event()
        completed = threading.Event()

        def process(_text, _avatar, info):
            if info['_comment_id'] == 'a':
                active.set()
                info['_cancel_event'].wait(2)
                return
            manager.mark_audio_end('s', 'tiktok', 'room', info['_comment_id'], info['_comment_request_id'])
            completed.set()

        manager = self.queue(process, history_size=0)
        leader = manager.submit(comment('a', 'Giá SP001?'))
        self.assertTrue(active.wait(2))
        follower = manager.submit(comment('b', 'M220 giá bao nhiêu?'))
        self.assertEqual(follower['record']['grouped_into'], leader['request_id'])
        self.assertEqual(manager.submit(comment('c', '🔥🔥🔥'))['record']['skip_reason'], 'spam')
        manager.submit(comment('d', 'Chốt M220'))
        self.assertEqual(manager.apply_control('s', 'stop_speaking', leader['request_id'])['status'], 'stopping')
        self.assertTrue(completed.wait(2))
        self.assertFalse(manager.mark_audio_end('s', 'tiktok', 'room', 'a', leader['request_id']))
        snapshot = manager.snapshot('s')
        self.assertEqual(snapshot['recent'], [])
        self.assertEqual(snapshot['stats']['received'], 4)
        self.assertEqual(snapshot['stats']['completed'], 1)
        self.assertEqual(snapshot['stats']['cancelled'], 1)
        self.assertEqual(snapshot['stats']['grouped'], 1)
        self.assertEqual(snapshot['stats']['filtered'], 1)
