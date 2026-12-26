"""The operator sees only the most recent collector's live, bounded counters."""

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from server.collector_status import read_status, record_status


def heartbeat(**changes):
    return dict(sessionid='sid', run_id='a' * 32, state='connected',
                received=13, not_sent=6, buffered=1, unknown_delivery=0,
                remaining_seconds=60, stop_reason=None) | changes


class CollectorStatusTests(unittest.TestCase):
    def setUp(self):
        self.avatar = SimpleNamespace()

    def test_private_ids_do_not_reach_dashboard_or_leak_across_avatars(self):
        original = heartbeat()
        self.assertTrue(record_status(self.avatar, original))
        original['received'] = 0
        current = read_status(self.avatar)
        self.assertEqual(current, dict(state='connected', received=13, not_sent=6, buffered=1,
                                       unknown_delivery=0, remaining_seconds=60, stop_reason=None))
        current['state'] = 'stopped'
        self.assertEqual(read_status(self.avatar)['state'], 'connected')
        self.assertIsNone(read_status(SimpleNamespace()))

    @patch('server.collector_status.time.monotonic')
    def test_stale_signal_and_remaining_time_follow_monotonic_clock(self, clock):
        clock.return_value = 100
        self.assertTrue(record_status(self.avatar, heartbeat(state='backpressure')))
        clock.return_value = 110
        self.assertEqual(read_status(self.avatar)['state'], 'backpressure')
        self.assertEqual(read_status(self.avatar)['remaining_seconds'], 50)
        clock.return_value = 110.1
        self.assertEqual(read_status(self.avatar)['state'], 'stale')
        clock.return_value = 200
        self.assertEqual(read_status(self.avatar)['remaining_seconds'], 0)
        self.assertTrue(record_status(self.avatar, heartbeat(remaining_seconds=30)))
        self.assertEqual(read_status(self.avatar)['state'], 'connected')
        self.assertTrue(record_status(self.avatar, heartbeat(state='stopped', stop_reason='duration')))
        clock.return_value = 400
        status = read_status(self.avatar)
        self.assertEqual(status['state'], 'stopped')
        self.assertEqual(status['stop_reason'], 'duration')
        self.assertEqual(status['remaining_seconds'], 0)

    @patch('server.collector_status.time.monotonic')
    def test_elapsed_time_crosses_one_hour_and_freezes_after_stop(self, clock):
        clock.return_value = 100
        data = heartbeat(elapsed_seconds=3599, state='backpressure')
        del data['remaining_seconds']
        self.assertTrue(record_status(self.avatar, data))
        clock.return_value = 102
        self.assertEqual(read_status(self.avatar)['elapsed_seconds'], 3601)
        self.assertNotIn('remaining_seconds', read_status(self.avatar))
        self.assertTrue(record_status(self.avatar, data | dict(state='stopped',
                        stop_reason='operator_stop', elapsed_seconds=3601)))
        clock.return_value = 200
        self.assertEqual(read_status(self.avatar)['elapsed_seconds'], 3601)
        for bad in (-1, True, 1.5, 2**31):
            self.assertFalse(record_status(self.avatar, data | dict(run_id='b'*32, elapsed_seconds=bad)))

    def test_old_final_update_cannot_stop_the_new_run_or_revive_a_finished_one(self):
        self.assertTrue(record_status(self.avatar, heartbeat()))
        self.assertTrue(record_status(self.avatar, heartbeat(run_id='b' * 32, received=1)))
        self.assertFalse(record_status(self.avatar, heartbeat(state='stopped', stop_reason='cancelled')))
        self.assertEqual(read_status(self.avatar)['received'], 1)
        self.assertTrue(record_status(self.avatar, heartbeat(run_id='b' * 32, state='stopped',
                                                            stop_reason='disconnected')))
        self.assertFalse(record_status(self.avatar, heartbeat(run_id='b' * 32)))
        self.assertEqual(read_status(self.avatar)['state'], 'stopped')

    def test_malformed_updates_do_not_replace_good_data(self):
        self.assertTrue(record_status(self.avatar, heartbeat()))
        previous = read_status(self.avatar)
        missing = heartbeat()
        del missing['received']
        for invalid in (None, [], missing, heartbeat(text='private'), heartbeat(sessionid=' sid'),
                        heartbeat(sessionid=''), heartbeat(sessionid='a'*129), heartbeat(run_id='F'*32),
                        heartbeat(run_id='a'*33), heartbeat(state=[]), heartbeat(state='stale'),
                        heartbeat(received=True), heartbeat(not_sent=-1), heartbeat(unknown_delivery=2**63),
                        heartbeat(buffered=51), heartbeat(remaining_seconds=1.5), heartbeat(remaining_seconds=3601),
                        heartbeat(stop_reason='duration'), heartbeat(state='stopped'),
                        heartbeat(state='stopped', stop_reason=[]), heartbeat(state='stopped', stop_reason='raw text')):
            with self.subTest(invalid=invalid):
                self.assertFalse(record_status(self.avatar, invalid))
                self.assertEqual(read_status(self.avatar), previous)
