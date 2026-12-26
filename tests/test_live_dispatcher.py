"""Task 6: real transport/evidence/state, fakes only at provider/HTTP boundary."""
import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import errno
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from collectors.contracts import CaptureEvent
from collectors import dispatcher
from collectors.dispatch_transport import PostTransport, classify_response, validate_base_url
from collectors.dispatch_evidence import EvidenceLedger, EvidenceFailure

NOW = datetime(2026, 12, 6, tzinfo=timezone.utc)

def event(cid='one', seconds=1, **kw):
    return replace(CaptureEvent(cid, 'tiktok', 'room', cid, 'M220 giá bao nhiêu?',
        (NOW + timedelta(seconds=seconds)).isoformat(), (NOW + timedelta(seconds=seconds)).isoformat(),
        'test/1', 'platform_created_at'), **kw)

def payload(cid='one'):
    from collectors.normalize import canonicalize
    return canonicalize(event(cid), 'sid')

def ack(status='accepted', cid='one'):
    return {'code': 0, 'msg': 'ok', 'data': {'status': status, 'request_id': 'request',
        'comment_id': cid, 'record_status': 'waiting'}}

class ResponseTests(unittest.TestCase):
    def classify(self, status, body, media='application/json'):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        return classify_response(status, media, raw, 'one')

    def test_exact_ack_pairs_and_identity(self):
        for status, name in ((202, 'accepted'), (200, 'duplicate')):
            self.assertEqual(self.classify(status, ack(name)).delivery, name)
        for status, body in [(200, ack()), (202, ack('duplicate')), (202, ack(cid='other')),
            (204, {}), (202, ack() | {'code': False}), (202, ack() | {'msg': 'no'})]:
            self.assertEqual(self.classify(status, body).delivery, 'unknown_delivery')
        for field, value in [('request_id', ''), ('request_id', 2), ('record_status', 'completed')]:
            body = ack(); body['data'][field] = value
            self.assertEqual(self.classify(202, body).delivery, 'unknown_delivery')

    def test_rejections_and_malformed_stop_statuses(self):
        for status, state in [(429, 'full'), (409, 'paused'), (409, 'busy'), (409, 'unsupported'), (503, 'unavailable'), (400, 'invalid')]:
            result = self.classify(status, {'code': status, 'msg': 'human', 'data': {'status': state, 'error': 'detail'}})
            self.assertEqual(result.delivery, 'rejected'); self.assertTrue(result.stop_dispatch)
        for status in (400, 401, 403, 404, 413, 503):
            self.assertEqual(self.classify(status, {'code': status, 'msg': 'human'}).delivery, 'rejected')
        for status in (401, 403, 404):
            result = self.classify(status, b'bad')
            self.assertEqual(result.delivery, 'unknown_delivery'); self.assertTrue(result.stop_dispatch)
        for status in (500, 429, 409, 302):
            self.assertEqual(self.classify(status, {}).delivery, 'unknown_delivery')

    def test_queue_full_with_acknowledgment_fields_is_ambiguous(self):
        for extra in ({'request_id':'request'}, {'record_status':'waiting'}, {'comment_id':'one'}):
            body = {'code':429, 'msg':'full', 'data':{'status':'full', **extra}}
            self.assertEqual(self.classify(429, body).delivery, 'unknown_delivery')

    def test_group_and_filter_are_distinct_from_speech_and_require_evidence(self):
        for state, details in [('grouped', {'grouped_into':'leader'}), ('filtered', {'skip_reason':'spam'})]:
            body = ack(state)
            body['data']['record_status'] = state
            self.assertEqual(self.classify(200, body).delivery, 'unknown_delivery')
            body['data'].update(details)
            result = self.classify(200, body)
            self.assertEqual(result.delivery, state)
            self.assertFalse(result.stop_dispatch)
            self.assertEqual(self.classify(202, body).delivery, 'unknown_delivery')
            body['data']['status'] = 'duplicate'
            self.assertEqual(self.classify(200, body).delivery, 'duplicate')

    def test_strict_bounded_json(self):
        for raw, media in [(b'[]','application/json'), (b'{"code":0,"code":0}', 'application/json'),
            (b'{"x":NaN}', 'application/json'), (b'\xff', 'application/json'),
            (b'['*1000+b']'*1000, 'application/json'), (b' '*65537, 'application/json'),
            (json.dumps(ack()).encode(), 'text/plain')]:
            self.assertEqual(self.classify(202, raw, media).delivery, 'unknown_delivery')

    def test_destination_allowlist(self):
        for url in ('http://127.0.0.1:8080', 'http://10.1.2.3', 'https://192.168.1.4/', 'http://[fd00::1]', 'http://localhost:80'):
            self.assertTrue(validate_base_url(url).endswith('/api/comments'))
        for url in ('http://u:p@127.0.0.1', 'http://127.0.0.1?', 'http://127.0.0.1#',
            'http://127.0.0.1/path', 'http://8.8.8.8', 'http://169.254.169.254', 'http://0.0.0.0',
            'http://[::]', 'http://127.0.0.1:bad', 'http://example.com', 'http://127.0.0.1\\x', 'http://127.0.0.1\n'):
            with self.subTest(url=url), self.assertRaises(ValueError): validate_base_url(url)

class LedgerTests(unittest.TestCase):
    def test_studio_compact_segments_preserve_reservations_and_file_limits(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = EvidenceLedger(Path(root)/'events', max_files=3, max_bytes=4096,
                                    row_limit=1024, compact=True)
            self.addCleanup(ledger.close)
            last = ledger.reserve(1024)
            for i in range(100):
                try:
                    ledger.append({'phase': 'capture', 'n': i})
                except EvidenceFailure as exc:
                    self.assertEqual(str(exc), 'evidence_cap')
                    break
            self.assertGreater(i, 12)
            ledger.append({'phase': 'run_stopped'}, reservation=last)
            files = sorted(ledger.directory.glob('*.jsonl'))
            self.assertLessEqual(len(files), 3)
            self.assertTrue(all(f.stat().st_size <= 4096 for f in files))
            rows = [json.loads(line) for f in files for line in f.read_text().splitlines()]
            self.assertEqual([r['n'] for r in rows[:-1]], list(range(i)))
            self.assertEqual(rows[-1]['phase'], 'run_stopped')

    def test_private_append_only_reservations_and_cap(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'run'
            ledger = EvidenceLedger(path, max_files=2, max_bytes=1024, row_limit=512)
            self.assertEqual(path.stat().st_mode & 0o777, 0o700)
            reservation = ledger.reserve(512)
            with self.assertRaises(EvidenceFailure): ledger.reserve(4096)
            ledger.append({'phase': 'terminal'}, reservation=reservation)
            first = next(path.glob('*.jsonl')); old = first.read_bytes()
            while True:
                try: ledger.append({'x':'y'*180})
                except EvidenceFailure: break
            self.assertTrue(first.read_bytes().startswith(old)); self.assertLessEqual(len(list(path.glob('*.jsonl'))), 2)
            ledger.close()
            with self.assertRaises(FileExistsError): EvidenceLedger(path)

    def test_partial_tail_and_fsync_failure_preserve_old_bytes(self):
        for mode in ('partial', 'enospc', 'fsync'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as root:
                ledger = EvidenceLedger(Path(root)/'run')
                ledger.append({'before': True}); first = next(ledger.directory.glob('*.jsonl')); old = first.read_bytes()
                original = os.write
                def broken(fd, data):
                    if mode == 'partial': return original(fd, data[:7])
                    raise OSError(errno.ENOSPC, 'test')
                with patch('collectors.dispatch_evidence.os.fsync', side_effect=OSError(errno.ENOSPC, 'test')) if mode == 'fsync' else patch('collectors.dispatch_evidence.os.write', side_effect=broken):
                    with self.assertRaises(EvidenceFailure): ledger.append({'after': True})
                self.assertTrue(first.read_bytes().startswith(old)); self.assertTrue(ledger.failed)
                with self.assertRaises(EvidenceFailure): ledger.append({'later': True})
                ledger.close()

class FakeTransport:
    def __init__(self, result=None):
        self.calls=[]; self.result=result or dispatcher.SubmissionResult('accepted', 'ack', 202, 'request', 'waiting')
    async def submit_once(self, data): self.calls.append(data); return self.result

class _DispatcherFixture(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.ledger=EvidenceLedger(Path(self.tmp.name)/'run')
        self.transport=FakeTransport(); self.clock=NOW+timedelta(seconds=2)
        self.d=dispatcher.Dispatcher('sid', 'room', NOW, self.transport, self.ledger, now=lambda:self.clock)
    def tearDown(self): self.ledger.close(); self.tmp.cleanup()
    def rows(self): return [json.loads(line) for file in sorted(self.ledger.directory.glob('*.jsonl')) for line in file.read_text().splitlines()]

class DispatcherTests(_DispatcherFixture):
    async def test_capture_intent_terminal_and_exact_six_fields(self):
        self.assertEqual(self.d.try_enqueue(event()).outcome, 'admitted')
        self.assertEqual(len(self.transport.calls),0)
        await self.d.dispatch_one()
        self.assertEqual(set(self.transport.calls[0]),set(payload()))
        phases=[r['phase'] for r in self.rows()]
        self.assertLess(phases.index('submission_started'),phases.index('terminal'))
        self.assertEqual(self.d.status()['counters']['accepted'],1)
        self.assertNotIn('delivered',json.dumps(self.d.status()))

    async def test_missing_invalid_old_future_quarantined_and_buffer_age_rechecked(self):
        for e, reason in [(event('old',-1),'historical'), (event('missing',platform_created_at=None,timestamp_basis='received_at'),'missing_platform_time'),
            (event('invalid',platform_created_at='bad'),'invalid_platform_time'),
            (event('future',platform_created_at=(NOW+timedelta(seconds=9)).isoformat()),'future_platform_time')]:
            self.assertEqual(self.d.try_enqueue(e).reason_code,reason)
        self.d.try_enqueue(event()); self.clock=NOW+timedelta(seconds=32)
        await self.d.dispatch_one(); self.assertEqual(self.transport.calls,[])
        self.assertEqual(self.rows()[-1]['reason_code'],'stale')

    async def test_age_rechecked_after_durable_intent_before_post(self):
        self.assertEqual(self.d.try_enqueue(event()).outcome, 'admitted')
        append = self.ledger.append

        def persist_then_advance(record, **kwargs):
            append(record, **kwargs)
            if record['phase'] == 'submission_started':
                self.clock += timedelta(seconds=40)

        with patch.object(self.ledger, 'append', side_effect=persist_then_advance):
            await self.d.dispatch_one()

        self.assertEqual(self.transport.calls, [])
        intent, terminal = self.rows()[-2:]
        self.assertEqual(intent['phase'], 'submission_started')
        self.assertEqual(intent['outcome'], 'intent')
        self.assertTrue(intent['attempt_id'])
        self.assertEqual(terminal['phase'], 'terminal')
        self.assertEqual(terminal['attempt_id'], intent['attempt_id'])
        self.assertEqual(terminal['canonical'], intent['canonical'])
        self.assertEqual((terminal['outcome'], terminal['reason_code']), ('not_sent', 'stale'))
        self.assertIsNone(terminal['http_status'])
        self.assertIsNone(terminal['request_id'])
        self.assertEqual(self.d.status()['counters'].get('accepted', 0), 0)
        self.assertEqual(self.d.status()['counters']['not_sent'], 1)

    async def test_capacity_conflict_duplicate_stop_and_room_change(self):
        for i in range(50): self.assertEqual(self.d.try_enqueue(event(str(i))).outcome,'admitted')
        self.assertEqual(self.d.try_enqueue(event('overflow')).outcome,'buffer_full')
        self.assertEqual(self.d.try_enqueue(event('0')).outcome,'duplicate')
        self.assertEqual(self.d.try_enqueue(event('0',raw_text='different')).outcome,'conflict')
        self.d.stop('disconnected')
        self.assertEqual(self.d.status()['buffered'],0)
        self.assertEqual(self.d.try_enqueue(event('later')).outcome,'stopped')
        await self.d.dispatch_one(); self.assertEqual(self.transport.calls,[])
        self.assertEqual(sum(r.get('reason_code')=='disconnected' and r['phase']=='terminal' for r in self.rows()),49)

    async def test_other_room_halts_run(self):
        self.d.try_enqueue(event())
        self.assertEqual(self.d.try_enqueue(event('other',native_live_id='elsewhere')).reason_code,'room_changed')
        await self.d.dispatch_one(); self.assertEqual(self.transport.calls,[])

    async def test_full_retries_same_identity_and_resumes_backlog_once(self):
        full = classify_response(429, 'application/json', b'{"code":429,"msg":"full","data":{"status":"full"}}', 'one')
        results = iter([full, full, self.transport.result, self.transport.result])
        async def deliver(data):
            self.transport.calls.append(data)
            return next(results)
        self.transport.submit_once = deliver
        self.d.try_enqueue(event()); self.d.try_enqueue(event('two'))
        with patch.object(dispatcher, 'FULL_DELAY', .01):
            await self.d.dispatch_one()
            self.assertFalse(self.d.stopped)
            self.assertTrue(self.d.status()['backpressure'])
            self.assertEqual(self.d.status()['buffered'], 2)
            for _ in range(3): await self.d.dispatch_one()
        self.assertFalse(self.d.status()['backpressure'])
        self.assertEqual(self.transport.calls, [payload(), payload(), payload(), payload('two')])
        rows = self.rows()
        self.assertEqual([r['outcome'] for r in rows if r['phase']=='terminal'], ['accepted', 'accepted'])
        self.assertEqual([r['http_status'] for r in rows if r['phase']=='attempt_rejected'], [429, 429])
        self.assertEqual(len({r['attempt_id'] for r in rows if r['phase']=='submission_started'}), 4)
        self.assertEqual(self.d.status()['counters']['queue_full'], 2)

    async def test_full_then_expired_or_conflict_cannot_resubmit(self):
        self.transport.result = dispatcher.SubmissionResult('rejected', 'http_rejection', 429, stop_dispatch=True)
        with patch.object(dispatcher, 'FULL_DELAY', .01):
            self.d.try_enqueue(event()); await self.d.dispatch_one()
            self.assertFalse(self.d.stopped)
            self.d.try_enqueue(event(raw_text='conflicting'))
            self.d.try_enqueue(event('next')); await self.d.dispatch_one()
            self.clock += timedelta(seconds=40)
            await self.d.dispatch_one()
        self.assertEqual(self.transport.calls, [payload(), payload('next')])
        self.assertEqual(self.rows()[-1]['reason_code'], 'stale')
        self.assertEqual(self.d.status()['buffered'], 0)

    async def test_burst_preserves_retry_and_gives_orders_precedence_over_chat(self):
        accepted = self.transport.result
        self.transport.result = dispatcher.SubmissionResult('rejected', 'http_rejection', 429, stop_dispatch=True)
        self.d.try_enqueue(event('first', raw_text='Chào shop'))
        with patch.object(dispatcher, 'FULL_DELAY', .01):
            await self.d.dispatch_one()
        self.transport.result = accepted
        for index in range(49):
            self.d.try_enqueue(event(str(index), raw_text='Chào shop'))
        for cid, question in [('stock', 'M220 còn hàng?'), ('order', 'Chốt M220'), ('order2', 'Chốt M220')]:
            self.assertEqual(self.d.try_enqueue(event(cid, raw_text=question)).outcome, 'admitted')
            self.assertEqual(self.d.status()['buffered'], 50)
        for _ in range(50):
            await self.d.dispatch_one()
        ids = [call['comment_id'] for call in self.transport.calls]
        self.assertEqual(ids, ['first', 'first', 'order', 'order2', 'stock'] + list(map(str, range(46))))
        terminal = [r for r in self.rows() if r['phase']=='terminal']
        self.assertEqual(len(set(r['capture_id'] for r in terminal)), 53)
        self.assertEqual([r['capture_id'] for r in terminal if r['reason_code']=='displaced_by_priority'],
                         ['48', '47', '46'])
        self.assertEqual(self.d.status()['counters']['not_sent'], 3)

    async def test_backpressure_prioritizes_new_orders_even_without_overflow(self):
        accepted = self.transport.result
        self.transport.result = dispatcher.SubmissionResult('rejected', 'http_rejection', 429, stop_dispatch=True)
        self.d.try_enqueue(event('first'))
        with patch.object(dispatcher, 'FULL_DELAY', .01):
            await self.d.dispatch_one()
        self.transport.result = accepted
        self.d.try_enqueue(event('normal', raw_text='Chào shop'))
        self.d.try_enqueue(event('order', raw_text='Chốt SP001'))
        for _ in range(3): await self.d.dispatch_one()
        self.assertEqual([c['comment_id'] for c in self.transport.calls], ['first', 'first', 'order', 'normal'])

    async def test_invalid_429_never_retries_and_stops(self):
        self.transport.result = classify_response(429, 'application/json', b'{}', 'one')
        self.d.try_enqueue(event()); await self.d.dispatch_one()
        self.assertTrue(self.d.stopped)
        self.assertEqual(self.d.status()['counters']['unknown_delivery'], 1)

    async def test_rejection_unknown_never_retry_or_drain(self):
        for name in ('rejected','unknown_delivery'):
            with self.subTest(name=name):
                if self.d.stopped: break
                self.transport.result=dispatcher.SubmissionResult(name,'test',429,stop_dispatch=True)
                self.d.try_enqueue(event()); self.d.try_enqueue(event('two'))
                await self.d.dispatch_one(); await self.d.dispatch_one()
                self.assertEqual(len(self.transport.calls),1); self.assertEqual(self.d.status()['buffered'],0)

    async def test_storage_intent_failure_prevents_post(self):
        self.d.try_enqueue(event())
        with patch('collectors.dispatch_evidence.os.fsync',side_effect=OSError(errno.ENOSPC,'full')):
            await self.d.dispatch_one()
        self.assertEqual(self.transport.calls,[]); self.assertTrue(self.d.status()['evidence_failed'])

    async def test_terminal_failure_no_retry_and_safe_fatal_status(self):
        async def submit(data):
            self.transport.calls.append(data); self.ledger.failed=True
            return dispatcher.SubmissionResult('accepted','ack',202,'request','waiting')
        self.transport.submit_once=submit
        self.d.try_enqueue(event()); await self.d.dispatch_one(); await self.d.dispatch_one()
        self.assertEqual(len(self.transport.calls),1); self.assertTrue(self.d.status()['evidence_failed'])
        self.assertEqual(self.d.status()['counters'].get('accepted',0),0)

class _SocketFixture(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self): self.servers=[]; self.tasks=set(); self.calls=[]
    async def asyncTearDown(self):
        for s in self.servers: s.close(); await s.wait_closed()
        for t in list(self.tasks): t.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
    async def server(self, response, slow=False):
        async def handle(reader,writer):
            task=asyncio.current_task(); self.tasks.add(task)
            try:
                head=await reader.readuntil(b'\r\n\r\n')
                length=int(next(x.split(b':')[1] for x in head.split(b'\r\n') if x.lower().startswith(b'content-length:')))
                await reader.readexactly(length); self.calls.append(head)
                if slow:
                    for byte in response:
                        writer.write(bytes([byte])); await writer.drain(); await asyncio.sleep(.01)
                else: writer.write(response); await writer.drain()
            except (ConnectionError, asyncio.CancelledError): pass
            finally: writer.close(); self.tasks.discard(task)
        s=await asyncio.start_server(handle,'127.0.0.1',0); self.servers.append(s)
        return 'http://127.0.0.1:'+str(s.sockets[0].getsockname()[1])
    async def post(self,wire,**kw):
        url=await self.server(wire,kw.pop('slow',False))
        return await PostTransport(url,'nonsecret',**kw).submit_once(payload())
class SocketTests(_SocketFixture):
    async def test_real_ack_and_truncation_disconnect(self):
        body=json.dumps(ack()).encode()
        for extra, delivery in [(0,'accepted'),(10,'unknown_delivery')]:
            result=await self.post(b'HTTP/1.1 202 Accepted\r\nContent-Type: application/json\r\nContent-Length: '+str(len(body)+extra).encode()+b'\r\n\r\n'+body)
            self.assertEqual(result.delivery,delivery)
        result=await self.post(b''); self.assertEqual(result.delivery,'unknown_delivery'); self.assertEqual(len(self.calls),3)
    async def test_redirects_never_forward_credentials(self):
        destination=await self.server(b'')
        for code in (301,302,303,307,308):
            before=len(self.calls)
            result=await self.post(f'HTTP/1.1 {code} Redirect\r\nLocation: {destination}\r\nContent-Length: 0\r\n\r\n'.encode())
            self.assertEqual(result.delivery,'unknown_delivery'); self.assertEqual(len(self.calls),before+1)
    async def test_exact_cap_overflow_and_chunk_truncation(self):
        for size in (65536,65537):
            body=json.dumps(ack()).encode(); body+=b' '*(size-len(body))
            for framed in (True,False):
                header=b'Content-Length: '+str(size).encode()+b'\r\n' if framed else b'Connection: close\r\n'
                result=await self.post(b'HTTP/1.1 202 OK\r\nContent-Type: application/json\r\n'+header+b'\r\n'+body)
                self.assertEqual(result.delivery,'accepted' if size==65536 else 'unknown_delivery')
        result=await self.post(b'HTTP/1.1 202 OK\r\nContent-Type: application/json\r\nTransfer-Encoding: chunked\r\n\r\n5\r\n{}')
        self.assertEqual(result.delivery,'unknown_delivery')
    async def test_slow_headers_and_body_absolute_deadline(self):
        body=json.dumps(ack()).encode()
        for wire in (b'HTTP/1.1 202 OK\r\n', b'HTTP/1.1 202 OK\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n\r\n'+body):
            start=asyncio.get_running_loop().time()
            result=await self.post(wire,slow=True,deadline=.08)
            self.assertEqual(result.delivery,'unknown_delivery'); self.assertLess(asyncio.get_running_loop().time()-start,.4)

class RuntimeTests(unittest.IsolatedAsyncioTestCase):
    async def test_studio_retries_only_before_connect_and_only_network_failures(self):
        from scripts import run_tiktok_collector as cli
        from collectors.tiktok import ProviderEvent, ProviderUnavailable

        for failure, after_connect, attempts, reason in (
            (TimeoutError(), False, 2, 'provider_ended'),
            (TimeoutError(), True, 1, 'provider_error'),
            (ProviderUnavailable('not_live'), False, 1, 'not_live'),
            (ProviderUnavailable('target_not_found'), False, 1, 'target_not_found'),
        ):
            closed = []

            class Fake:
                version = 'simulation'

                def __init__(self, handle):
                    self.number = len(closed)

                async def listen(self, emit):
                    if after_connect or self.number:
                        emit(ProviderEvent('connected', 'room'))
                    if not self.number:
                        raise failure

                async def close(self):
                    closed.append(self.number)

            with tempfile.TemporaryDirectory() as root, patch.object(cli, 'TikTokProvider', Fake), \
                    patch.object(cli, 'CONNECT_DELAY', 0, create=True):
                report = await cli.run_collector('test', 'http://127.0.0.1', 'sid', Path(root)/'run',
                                                 'TEST_TOKEN', duration=2, connect_attempts=2,
                                                 environ={'TEST_TOKEN': 'nonsecret'})
            self.assertEqual(closed, list(range(attempts)))
            self.assertEqual(report['stop_reason'], reason)

    async def test_status_outage_does_not_interrupt_comments_or_lose_early_counts(self):
        from scripts.run_tiktok_collector import run_collector
        from collectors.tiktok import ProviderEvent
        delivered = asyncio.Event()

        class Transport(FakeTransport):
            async def send_status(self, data):
                raise OSError('unavailable')

            async def submit_once(self, data):
                delivered.set()
                return await super().submit_once(data)

        class Provider:
            version = 'local-test'

            async def listen(self, emit):
                emit(ProviderEvent('comment', 'room', 'early', 'M220', None))
                emit(ProviderEvent('connected', 'room'))
                emit(ProviderEvent('comment', 'room', 'valid', 'M220', datetime.now(timezone.utc).isoformat()))
                await delivered.wait()

            async def close(self): pass

        with tempfile.TemporaryDirectory() as temp:
            report = await run_collector('test', 'http://127.0.0.1', 'sid', Path(temp)/'run',
                'TEST_TOKEN', duration=1, provider=Provider(), transport=Transport(),
                environ={'TEST_TOKEN': 'nonsecret'})
        self.assertEqual(report['stop_reason'], 'provider_ended')
        self.assertEqual(report['counters']['received'], 2)
        self.assertEqual(report['counters']['not_sent'], 1)
        self.assertEqual(report['counters']['accepted'], 1)

    async def test_provider_timeout_before_deadline_is_not_a_normal_expiry(self):
        from scripts.run_tiktok_collector import run_collector
        from collectors.tiktok import ProviderEvent

        class Provider:
            version = 'local-test'

            async def listen(self, emit):
                emit(ProviderEvent('connected', 'room'))
                raise TimeoutError('upstream timeout')

            async def close(self):
                pass

        with tempfile.TemporaryDirectory() as root:
            report = await run_collector('test', 'http://127.0.0.1', 'sid', Path(root)/'run',
                                         'TEST_TOKEN', duration=600, provider=Provider(),
                                         environ={'TEST_TOKEN': 'nonsecret'})
        self.assertEqual(report['stop_reason'], 'provider_error')

    async def test_run_reuses_provider_maps_real_ids_and_stops_on_reconnect(self):
        from scripts.run_tiktok_collector import run_collector
        from collectors.tiktok import ProviderEvent
        class Provider:
            version='test-native'
            closed=False
            async def listen(self,emit):
                emit(ProviderEvent('connected','room'))
                stamp=datetime.now(timezone.utc).isoformat()
                emit(ProviderEvent('comment','room','new','M220',stamp))
                await asyncio.sleep(.01)
                emit(ProviderEvent('connected','room'))
                emit(ProviderEvent('comment','room','old','M220',stamp))
                await asyncio.Event().wait()
            async def close(self): self.closed=True
        with tempfile.TemporaryDirectory() as root:
            p=Provider(); transport=FakeTransport()
            result=await run_collector('@test', 'http://127.0.0.1:8080', 'sid', Path(root)/'run', 'TEST_TOKEN',
                duration=1, provider=p, transport=transport, environ={'TEST_TOKEN':'nonsecret'})
            self.assertTrue(p.closed); self.assertEqual(len(transport.calls),1)
            self.assertEqual(result['stop_reason'],'reconnected'); self.assertEqual(result['acceptance'],'not_verified')
            self.assertNotIn('nonsecret',json.dumps(result))

    async def test_duration_bounds_cleanup_separate_deadline_and_missing_time_quarantine(self):
        from scripts.run_tiktok_collector import run_collector
        from collectors.tiktok import ProviderEvent
        class Provider:
            version='test-native'
            closed=False
            async def listen(self,emit):
                emit(ProviderEvent('connected','room'))
                emit(ProviderEvent('comment','room','missing','M220'))
                await asyncio.Event().wait()
            async def close(self): await asyncio.sleep(.03); self.closed=True
        with tempfile.TemporaryDirectory() as root:
            p=Provider(); transport=FakeTransport()
            result=await run_collector('test','http://127.0.0.1:8080','sid',Path(root)/'run','TEST_TOKEN',
                duration=.02,provider=p,transport=transport,environ={'TEST_TOKEN':'nonsecret'})
            self.assertTrue(p.closed); self.assertEqual(transport.calls,[])
            self.assertEqual(result['stop_reason'],'duration')

    async def test_new_run_new_sid_and_same_identity_is_explicit(self):
        with tempfile.TemporaryDirectory() as root:
            ledger=EvidenceLedger(Path(root)/'second')
            second=dispatcher.Dispatcher('sid-two','room',NOW,self.transport if hasattr(self,'transport') else FakeTransport(),ledger,now=lambda:NOW+timedelta(seconds=2))
            self.assertEqual(second.try_enqueue(event()).outcome,'admitted')
            await second.dispatch_one(); self.assertEqual(second.transport.calls[0]['sessionid'],'sid-two')
            with self.assertRaises(Exception): second.config.sessionid='sid-three'
            second.stop(); ledger.close()

class RealQueueBoundaryTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_http_native_accept_duplicate_full_pause_busy_missing(self):
        import threading
        from types import SimpleNamespace
        from aiohttp import web
        from aiohttp.test_utils import TestServer
        from server.comment_queue import CommentQueueManager
        from server.routes import api_comment
        avatar=SimpleNamespace(sessionid='sid',is_speaking=lambda:False,flush_talk=lambda:None)
        received=[]; called=threading.Event()
        def process(text,avatar,info): received.append(info); called.set()
        manager=CommentQueueManager(processor=process,audio_timeout=1)
        app=web.Application(); app['comment_api_token']='nonsecret'; app['comment_queue_manager']=manager
        app['opt']=SimpleNamespace(transport='webrtc')
        app.router.add_post('/api/comments',api_comment)
        server=TestServer(app); await server.start_server()
        transport=PostTransport(str(server.make_url('')).rstrip('/'),'nonsecret')
        try:
            with patch('server.routes.get_session',side_effect=lambda req,sid:avatar if sid=='sid' else None):
                first=await transport.submit_once(payload()); self.assertEqual(first.delivery,'accepted')
                self.assertTrue(await asyncio.to_thread(called.wait,1))
                duplicate=await transport.submit_once(payload()); self.assertEqual(duplicate.delivery,'duplicate')
                self.assertEqual(first.request_id,duplicate.request_id); self.assertEqual(len(received),1)
                manager.apply_control('sid','pause_intake')
                self.assertEqual((await transport.submit_once(payload())).delivery,'duplicate')
                self.assertEqual((await transport.submit_once(payload('pause'))).http_status,409)
                manager.apply_control('sid','resume_intake'); manager.apply_control('sid','pause_processing')
                grouped = await transport.submit_once(payload('group') | {'text': 'Giá SP001?'})
                self.assertEqual(grouped.delivery, 'grouped')
                self.assertEqual(grouped.grouped_into, first.request_id)
                for i in range(10):
                    order = payload(str(i)) | {'text': f'Chốt {i + 1} M220'}
                    self.assertEqual((await transport.submit_once(order)).delivery,'accepted')
                full=await transport.submit_once(payload('full') | {'text': 'Chốt M220'})
                self.assertEqual(full.delivery,'rejected'); self.assertEqual(full.http_status,429)
                filtered = await transport.submit_once(payload('skip') | {'text': '🔥🔥🔥'})
                self.assertEqual(filtered.delivery, 'filtered')
                self.assertEqual(filtered.reason_code, 'spam')
                self.assertEqual(manager.snapshot('sid')['stats']['received'], 13)
                missing=await transport.submit_once(payload('missing')|{'sessionid':'missing'}); self.assertEqual(missing.http_status,404)
                app['opt'].transport='bad'
                self.assertEqual((await transport.submit_once(payload('unsupported'))).http_status,409)
                app['opt'].transport='webrtc'
                denied=await PostTransport(str(server.make_url('')).rstrip('/'),'wrong').submit_once(payload())
                self.assertEqual(denied.http_status,401)
        finally:
            manager.close(); await server.close()

class AdditionalStateTests(_DispatcherFixture):
    async def test_in_flight_counts_toward_50_and_stop_does_not_drain(self):
        started=asyncio.Event(); release=asyncio.Event()
        async def held(data):
            self.transport.calls.append(data); started.set(); await release.wait()
            return dispatcher.SubmissionResult('accepted','ack',202,'request','waiting')
        self.transport.submit_once=held
        self.d.try_enqueue(event('active')); task=asyncio.create_task(self.d.dispatch_one()); await started.wait()
        for i in range(49): self.assertEqual(self.d.try_enqueue(event(str(i))).outcome,'admitted')
        self.assertEqual(self.d.try_enqueue(event('51')).outcome,'buffer_full')
        self.d.stop('operator_stop'); release.set(); await task
        self.assertEqual(len(self.transport.calls),1); self.assertEqual(self.d.status()['buffered'],0)
        self.assertEqual(self.rows()[-1]['outcome'],'accepted')

    async def test_unknown_attempt_stops_and_has_no_second_post(self):
        self.transport.result=dispatcher.SubmissionResult('unknown_delivery','transport_incomplete',stop_dispatch=True)
        self.d.try_enqueue(event()); self.d.try_enqueue(event('two'))
        await self.d.dispatch_one(); await self.d.dispatch_one()
        self.assertEqual(len(self.transport.calls),1)
        self.assertEqual([r['outcome'] for r in self.rows() if r['phase']=='terminal'],['unknown_delivery','not_sent'])

    async def test_registry_full_stops_without_eviction(self):
        from collectors.normalize import IdentityRegistry
        self.d._registry=IdentityRegistry(max_entries=1)
        self.d.try_enqueue(event()); self.assertEqual(self.d.try_enqueue(event('two')).reason_code,'identity_registry_full')
        await self.d.dispatch_one(); self.assertEqual(self.transport.calls,[])

    async def test_recent_memory_fixed_and_intent_is_durable_before_invocation(self):
        def check_intent(data):
            self.assertEqual(self.rows()[-1]['phase'],'submission_started')
            return FakeTransport.submit_once(self.transport,data)
        self.transport.submit_once=check_intent
        for i in range(30): self.d.try_enqueue(event(str(i))); await self.d.dispatch_one()
        self.assertEqual(len(self.d.status()['recent']),20)
        self.assertEqual(self.d.status()['counters']['accepted'],30)

    async def test_conflict_quarantines_pending_original(self):
        self.d.try_enqueue(event())
        self.assertEqual(self.d.try_enqueue(event(raw_text='ambiguous text')).outcome,'conflict')
        await self.d.dispatch_one(); self.assertEqual(self.transport.calls,[])

    async def test_oversize_evidence_records_safe_not_sent(self):
        self.d.try_enqueue(event(raw_text='x'*20000))
        self.assertTrue(self.d.stopped)
        self.assertTrue(any(r['phase']=='terminal' and r['outcome']=='not_sent' for r in self.rows()))

class MoreSocketTests(_SocketFixture):
    async def test_error_bodies_caps_malformed_stop_statuses_and_no_proxy(self):
        for status,raw in [(401,b'bad'),(403,b'bad'),(404,b'bad'),(429,json.dumps({'code':429,'msg':'full','data':{'status':'full'}}).encode())]:
            response=f'HTTP/1.1 {status} Error\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n\r\n'.encode()+raw
            with patch.dict(os.environ,{'HTTP_PROXY':'http://127.0.0.1:1','HTTPS_PROXY':'http://127.0.0.1:1','ALL_PROXY':'http://127.0.0.1:1','NO_PROXY':''}):
                result=await self.post(response)
            self.assertEqual(result.http_status,status); self.assertTrue(result.stop_dispatch)
            self.assertEqual(result.delivery,'rejected' if status==429 else 'unknown_delivery')
        raw=b'x'*65537
        result=await self.post(b'HTTP/1.1 401 Error\r\nContent-Type: application/json\r\nContent-Length: 65537\r\n\r\n'+raw)
        self.assertEqual(result.delivery,'unknown_delivery'); self.assertTrue(result.stop_dispatch)

    async def test_body_trickle_exceeds_whole_deadline(self):
        entered=asyncio.Event()
        async def handle(reader,writer):
            t=asyncio.current_task(); self.tasks.add(t)
            try:
                header=await reader.readuntil(b'\r\n\r\n'); self.calls.append(header)
                writer.write(b'HTTP/1.1 202 OK\r\nContent-Type: application/json\r\nContent-Length: 1000\r\n\r\n'); await writer.drain(); entered.set()
                while True:
                    writer.write(b' '); await writer.drain(); await asyncio.sleep(.01)
            except (ConnectionError,asyncio.CancelledError): pass
            finally: writer.close(); self.tasks.discard(t)
        server=await asyncio.start_server(handle,'127.0.0.1',0); self.servers.append(server)
        start=asyncio.get_running_loop().time()
        result=await PostTransport('http://127.0.0.1:'+str(server.sockets[0].getsockname()[1]),'nonsecret',deadline=.08).submit_once(payload())
        self.assertTrue(entered.is_set()); self.assertEqual(result.delivery,'unknown_delivery')
        self.assertLess(asyncio.get_running_loop().time()-start,.4); self.assertEqual(len(self.calls),1)

class EvidenceCapTests(unittest.IsolatedAsyncioTestCase):
    async def test_last_reserved_row_keeps_actual_429_when_no_space_to_retry(self):
        with tempfile.TemporaryDirectory() as root:
            ledger = EvidenceLedger(Path(root)/'run', max_files=1, max_bytes=5*4096, row_limit=4096)
            self.addCleanup(ledger.close)
            transport = FakeTransport(dispatcher.SubmissionResult('rejected','http_rejection',429,stop_dispatch=True))
            d = dispatcher.Dispatcher('sid','room',NOW,transport,ledger,now=lambda: NOW+timedelta(seconds=2))
            d.try_enqueue(event())
            await d.dispatch_one()
            self.assertEqual(d.stop_reason, 'evidence_cap')
            rows = [json.loads(line) for line in (ledger.directory/'evidence-001.jsonl').read_text().splitlines()]
            terminal = next(row for row in rows if row['phase'] == 'terminal')
            self.assertEqual((terminal['outcome'],terminal['http_status']), ('rejected',429))
            self.assertEqual(terminal['attempt_id'], rows[2]['attempt_id'])

    async def test_fifth_segment_cap_reserves_terminal_and_stop_preserves_old_hashes(self):
        with tempfile.TemporaryDirectory() as root:
            ledger=EvidenceLedger(Path(root)/'run',max_files=5,max_bytes=4096,row_limit=2048)
            transport=FakeTransport(); d=dispatcher.Dispatcher('sid','room',NOW,transport,ledger,now=lambda:NOW+timedelta(seconds=2))
            self.assertEqual(d.try_enqueue(event()).outcome,'admitted')
            before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in ledger.directory.glob('*.jsonl') if p.stat().st_size==4096}
            d.try_enqueue(event('two')); d.try_enqueue(event('three'))
            self.assertTrue(d.stopped); self.assertEqual(transport.calls,[])
            for path,digest in before.items(): self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
            rows=[json.loads(line) for p in ledger.directory.glob('*.jsonl') for line in p.read_text().splitlines()]
            self.assertTrue(any(r['phase']=='run_stopped' for r in rows)); self.assertLessEqual(len(list(ledger.directory.glob('*.jsonl'))),5)
            self.assertTrue(all(p.stat().st_size<=4096 for p in ledger.directory.glob('*.jsonl'))); ledger.close()

class CLIValidationTests(unittest.TestCase):
    def run_live_cli(self, result):
        import contextlib
        import io
        from collectors.tiktok import ProviderEvent
        from scripts import run_tiktok_collector as cli

        class Provider:
            version = 'local-test'

            async def listen(self, emit):
                emit(ProviderEvent('connected', 'private-room'))
                old = datetime.now(timezone.utc) - timedelta(minutes=5)
                emit(ProviderEvent('comment', 'private-room', 'old', 'private-text', old.isoformat()))
                emit(ProviderEvent('comment', 'private-room', 'new', 'private-text',
                                   datetime.now(timezone.utc).isoformat()))
                await asyncio.Event().wait()

            async def close(self):
                pass

        out, err = io.StringIO(), io.StringIO()
        with (tempfile.TemporaryDirectory() as root,
              patch.dict(os.environ, {'TEST_TOKEN': 'private-token'}),
              patch.object(cli, 'TikTokProvider', return_value=Provider()),
              patch.object(PostTransport, 'submit_once', return_value=result),
              patch.object(PostTransport, 'send_status', return_value=True),
              patch.object(cli, 'PROGRESS_INTERVAL', .01),
              contextlib.redirect_stdout(out), contextlib.redirect_stderr(err)):
            code = cli.main(['--target', 'test', '--base-url', 'http://127.0.0.1',
                             '--session-id', 'private-sid', '--output-dir', str(Path(root)/'run'),
                             '--token-env', 'TEST_TOKEN', '--duration', '.2'])
        self.assertNotIn('private-', err.getvalue() + out.getvalue())
        return code, json.loads(out.getvalue()), err.getvalue().splitlines()

    def test_live_progress_counts_before_timeout_and_keeps_stdout_json(self):
        code, report, lines = self.run_live_cli(dispatcher.SubmissionResult('accepted', 'ack', 202, 'req', 'waiting'))
        self.assertEqual(code, 0)
        self.assertEqual(report['stop_reason'], 'duration')
        self.assertTrue(any('Đã kết nối' in s for s in lines))
        self.assertTrue(any('còn' in s and 'máy chủ nhận 1' in s and 'không gửi 1' in s for s in lines))
        self.assertIn('hết thời gian', lines[-1])

    def test_live_progress_reports_backpressure_until_timeout(self):
        code, report, lines = self.run_live_cli(dispatcher.SubmissionResult('rejected', 'http_rejection', 429, stop_dispatch=True))
        self.assertEqual(code, 0)
        self.assertEqual(report['stop_reason'], 'duration')
        self.assertTrue(any('429' in s and 'hàng đợi' in s for s in lines))
        self.assertEqual(report['counters']['not_sent'], 2)
        self.assertEqual(report['counters'].get('unknown_delivery', 0), 0)

    def test_cli_redacts_invalid_arguments_and_token_errors(self):
        import contextlib
        import io
        from scripts.run_tiktok_collector import main
        for argv in (['--secret-argument=never-print-this'],
            ['--target','test','--base-url','http://127.0.0.1','--session-id','sid','--output-dir','unused','--token-env','TOKEN']):
            out=io.StringIO(); err=io.StringIO()
            with patch.dict(os.environ,{'TOKEN':'invalid token never-print-this'}),contextlib.redirect_stdout(out),contextlib.redirect_stderr(err):
                try: result=main(argv)
                except SystemExit as exc: result=exc.code
            self.assertEqual(result,2); self.assertNotIn('never-print-this',out.getvalue()+err.getvalue())

class LocalQueueErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_busy_503_and_paused_ack_pair(self):
        from types import SimpleNamespace
        from aiohttp import web
        from aiohttp.test_utils import TestServer
        from server.comment_queue import CommentQueueManager
        from server.routes import api_comment
        avatar=SimpleNamespace(sessionid='sid',is_speaking=lambda:True,flush_talk=lambda:None)
        manager=CommentQueueManager(processor=lambda *args:None)
        app=web.Application(); app['comment_api_token']='nonsecret'; app['comment_queue_manager']=manager
        app.router.add_post('/api/comments',api_comment)
        server=TestServer(app); await server.start_server()
        try:
            transport=PostTransport(str(server.make_url('')).rstrip('/'),'nonsecret')
            with patch('server.routes.get_session',return_value=avatar):
                busy=await transport.submit_once(payload())
                self.assertEqual((busy.http_status,busy.delivery),(409,'rejected'))
                manager.close()
                unavailable=await transport.submit_once(payload())
                self.assertEqual((unavailable.http_status,unavailable.delivery),(503,'rejected'))
        finally: manager.close(); await server.close()

class LedgerEnvelopeTests(unittest.TestCase):
    def test_every_row_has_run_reference_and_monotonic_sequence(self):
        with tempfile.TemporaryDirectory() as root:
            ledger=EvidenceLedger(Path(root)/'run')
            ledger.append({'phase':'summary'}); ledger.append({'phase':'terminal','outcome':'not_sent'})
            rows=[json.loads(line) for path in ledger.directory.glob('*.jsonl') for line in path.read_text().splitlines()]
            for row in rows:
                self.assertTrue({'schema_version','run_id','sequence','capture_id','canonical','attempt_id','timestamp','phase','outcome','reason_code','http_status','request_id'}<=set(row))
            self.assertEqual([r['sequence'] for r in rows],[1,2]); ledger.close()

class CredentialEchoTests(_SocketFixture):
    async def test_even_validated_request_id_must_not_echo_bearer(self):
        body=ack(); body['data']['request_id']='nonsecret'
        raw=json.dumps(body).encode()
        result=await self.post(f'HTTP/1.1 202 OK\r\nContent-Type: application/json\r\nContent-Length: {len(raw)}\r\n\r\n'.encode()+raw)
        self.assertEqual(result.delivery,'unknown_delivery'); self.assertIsNone(result.request_id)

class InterruptedAttemptTests(_DispatcherFixture):
    async def test_cancelled_in_flight_keeps_terminal_uncertainty(self):
        entered=asyncio.Event()
        async def blocked(data): self.transport.calls.append(data); entered.set(); await asyncio.Event().wait()
        self.transport.submit_once=blocked
        self.d.try_enqueue(event()); task=asyncio.create_task(self.d.dispatch_one()); await entered.wait()
        self.d.stop('operator_stop'); task.cancel(); await asyncio.gather(task,return_exceptions=True)
        self.assertEqual(self.rows()[-1]['outcome'],'unknown_delivery')
        self.assertEqual(len(self.transport.calls),1)

    async def test_unexpected_transport_exception_does_not_escape_or_expose_raw(self):
        async def broken(data): raise RuntimeError('private upstream content')
        self.transport.submit_once=broken
        self.d.try_enqueue(event()); await self.d.dispatch_one()
        self.assertEqual(self.rows()[-2]['outcome'],'unknown_delivery')
        self.assertNotIn('private upstream content',json.dumps(self.rows()))
