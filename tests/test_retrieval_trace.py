"""Simulated engineering traces; provider I/O only is replaced, no live acceptance."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent import service
from agent.knowledge_graph import build_graph

ROOT = Path(__file__).resolve().parents[1]


def completion(payload):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])


def reply(pid='SP001', status='ok'):
    return {'answer': 'Thông tin đã tra cứu.', 'product_ids': [pid] if pid else [], 'status': status}


class RetrievalTraceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pack = self.root / 'pack'
        shutil.copytree(ROOT / 'tests/fixtures/week9/technical_fixture', self.pack)
        self.graph = build_graph(self.pack, self.root / 'graphs', profile='current_catalog')
        self.env = {
            'LLM_PROVIDER': 'gemini', 'GEMINI_API_KEY': 'isolated-test-key',
            'AGENT_RETRIEVAL_MODE': 'graph',
            'AGENT_GRAPH_ARTIFACT_DIR': str(self.root / 'graphs' / self.graph.graph_version),
            'AGENT_GRAPH_SOURCE_ROOT': str(self.pack),
            'AGENT_GRAPH_VERSION': self.graph.graph_version,
            'AGENT_GRAPH_SOURCE_HASHES': json.dumps({sid: {k: src[k] for k in ('raw_sha256', 'lf_sha256')}
                                                    for sid, src in self.graph.sources.items()}),
            'AGENT_TRACE_DIR': str(self.root / 'private'),
        }
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, self.env, clear=True).start()
        self.client = patch('openai.OpenAI').start()
        self.create = self.client.return_value.chat.completions.create
        self.create.return_value = completion(reply())

    def answer(self, question='SP001 giá?', request_id='trace-a', **kwargs):
        helper = getattr(service, 'answer_question_with_trace', None)
        self.assertTrue(callable(helper), 'Missing request-scoped answer_question_with_trace')
        return helper('session', question, request_id=request_id, **kwargs)

    def rows(self):
        return [json.loads(line) for path in sorted((self.root / 'private').glob('*.jsonl*'))
                for line in path.read_text().splitlines()]

    def test_legacy_wrapper_exact_shape_and_all_statuses(self):
        for status in ('ok', 'need_clarification', 'no_data', 'error'):
            self.create.return_value = completion(reply(status=status))
            result = service.answer_question('session', 'SP001 giá?')
            self.assertEqual(set(result), {'answer', 'product_ids', 'status'})
            self.assertEqual(result['status'], status)
        self.assertEqual(service.answer_question('session', '   ')['status'], 'need_clarification')

    def test_graph_prompt_and_trace_record_actual_context_and_evidence(self):
        result, trace = self.answer(origin_reference={'source': 'replay', 'comment_id': 'c1', 'token': 'do-not-store'})
        self.assertEqual(result, reply())
        self.assertEqual(trace['request_id'], 'trace-a')
        retrieval = trace['retrieval']
        self.assertEqual(retrieval['request_id'], 'trace-a')
        self.assertEqual(retrieval['mode'], 'graph')
        self.assertEqual(retrieval['graph_version'], self.graph.graph_version)
        self.assertEqual(retrieval['context_sha256'], hashlib.sha256(retrieval['context'].encode()).hexdigest())
        self.assertTrue(retrieval['source_versions'])
        self.assertTrue(retrieval['subqueries'][0]['evidence_ids'])
        self.assertTrue(retrieval['subqueries'][0]['literal_reads'])
        self.assertIn('graph_metadata', json.loads(retrieval['context']))
        self.assertIn(retrieval['context'], self.create.call_args.kwargs['messages'][1]['content'])
        self.assertEqual(trace['response'], result)
        self.assertGreaterEqual(trace['timing']['total_ms'], trace['timing']['provider_ms'])
        self.assertEqual(trace['persistence']['status'], 'written')
        self.assertTrue(trace['evidence_recorded'])
        self.assertEqual(trace['origin_reference'], {'source': 'replay', 'comment_id': 'c1'})
        stored = self.rows()[0]
        self.assertEqual(stored['persistence']['status'], 'pending')
        self.assertFalse(stored['evidence_recorded'])
        self.assertEqual({k: v for k, v in stored.items() if k not in ('persistence', 'evidence_recorded')},
                         {k: v for k, v in trace.items() if k not in ('persistence', 'evidence_recorded')})

    def test_supported_recommendation_passes_real_service_validation(self):
        for query in ('Chuột không dây dưới 600k cho văn phòng', 'Chuột không có dây dưới 600k'):
            with self.subTest(query=query):
                result, trace = self.answer(question=query)
                self.assertEqual(result, reply())
                self.assertEqual(trace['retrieval']['outcome'], 'matched')
                self.assertTrue(trace['evidence_recorded'])
                self.assertEqual(trace['reason'], 'provider_response_validated')
        for query in ('Chuột màu đen dưới 600k', 'Tất cả chuột không dây dưới 600k'):
            with self.subTest(query=query):
                result, trace = self.answer(question=query)
                self.assertEqual(result['status'], 'error')
                self.assertEqual(trace['reason'], 'invalid_provider_response')
                self.assertFalse(trace['evidence_recorded'])


    def test_graph_ids_must_be_retrieved_and_products(self):
        for pid in ('SP002', 'source:products'):
            self.create.return_value = completion(reply(pid))
            response, trace = self.answer()
            self.assertEqual(response['status'], 'error')
            self.assertEqual(trace['reason'], 'invalid_provider_response')
            self.assertFalse(trace['evidence_recorded'])

    def test_graph_validator_does_not_require_membership_in_default_catalog(self):
        # Same verified fixture source, renamed consistently before building.
        for path in self.pack.iterdir():
            if path.name in ('products.json', 'entities.csv', 'facts.csv', 'aliases.csv'):
                path.write_text(path.read_text().replace('SP001', 'SP900'))
        sources = self.pack / 'knowledge_sources.csv'
        import csv
        with sources.open(newline='') as handle:
            reader = csv.DictReader(handle)
            fields, rows = reader.fieldnames, list(reader)
        for row in rows:
            if row['source_id'] == 'catalog':
                digest = hashlib.sha256((self.pack / 'products.json').read_bytes()).hexdigest()
                row.update(raw_sha256=digest, lf_sha256=digest, snapshot='sha256:' + digest)
        with sources.open('w', newline='') as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        graph = build_graph(self.pack, self.root / 'custom')
        os.environ.update(AGENT_GRAPH_ARTIFACT_DIR=str(self.root / 'custom' / graph.graph_version),
                          AGENT_GRAPH_VERSION=graph.graph_version,
                          AGENT_GRAPH_SOURCE_HASHES=json.dumps({sid: {k: s[k] for k in ('raw_sha256', 'lf_sha256')}
                                                               for sid, s in graph.sources.items()}))
        self.create.return_value = completion(reply('SP900'))
        response, trace = self.answer('SP900 giá?')
        self.assertEqual(response['status'], 'ok')
        self.assertEqual(response['product_ids'], ['SP900'])

    def test_missing_invalid_and_stale_graphs_fail_before_provider_without_fallback(self):
        bad_configs = [
            {'AGENT_GRAPH_ARTIFACT_DIR': ''}, {'AGENT_GRAPH_SOURCE_ROOT': ''},
            {'AGENT_GRAPH_VERSION': '0' * 64}, {'AGENT_GRAPH_SOURCE_HASHES': '{}'},
            {'AGENT_GRAPH_SOURCE_HASHES': 'not-json'}, {'AGENT_RETRIEVAL_MODE': 'typo'},
        ]
        for overrides in bad_configs:
            with self.subTest(overrides=overrides), patch.dict(os.environ, overrides):
                response, trace = self.answer()
                self.assertEqual(response['status'], 'error')
                self.assertFalse(trace['evidence_recorded'])
                self.assertEqual(trace['retrieval']['outcome'], 'error')
        self.client.assert_not_called()
        self.answer()  # Valid once, then mutate source: a cache must not hide it.
        self.client.reset_mock()
        with (self.pack / 'products.json').open('a') as handle:
            handle.write('\n')
        response, trace = self.answer(request_id='stale')
        self.assertEqual(response['status'], 'error')
        self.assertEqual(trace['retrieval']['mode'], 'graph')
        self.assertFalse(trace['evidence_recorded'])
        self.client.assert_not_called()

    def test_concurrent_requests_do_not_mix_ids_context_evidence_or_answers(self):
        barrier = threading.Barrier(2)
        def provider(**kwargs):
            prompt = kwargs['messages'][1]['content']
            pid = 'SP001' if 'SP001 giá?' in prompt else 'SP002'
            barrier.wait(2)
            return completion(reply(pid))
        self.create.side_effect = provider
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.answer, f'{pid} giá?', f'req-{pid}') for pid in ('SP001', 'SP002')]
            outputs = [future.result(4) for future in futures]
        evidence_sets = []
        for pid, (response, trace) in zip(('SP001', 'SP002'), outputs):
            self.assertEqual(response['product_ids'], [pid])
            self.assertEqual(trace['request_id'], f'req-{pid}')
            self.assertEqual(trace['retrieval']['query'], f'{pid} giá?')
            self.assertEqual(trace['retrieval']['subqueries'][0]['final_ids'], [pid])
            evidence_sets.append(set(trace['retrieval']['subqueries'][0]['evidence_ids']))
        self.assertTrue(evidence_sets[0].isdisjoint(evidence_sets[1]))
        self.assertEqual({row['request_id'] for row in self.rows()}, {'req-SP001', 'req-SP002'})

    def test_persistence_failure_is_observable_and_does_not_fail_answer_or_claim_evidence(self):
        (self.root / 'private').write_text('not a directory')
        with self.assertLogs('agent.trace', level='WARNING') as logs:
            response, trace = self.answer()
        self.assertEqual(response['status'], 'ok')
        self.assertEqual(trace['persistence']['status'], 'failed')
        self.assertFalse(trace['evidence_recorded'])
        self.assertNotIn(str(self.root), '\n'.join(logs.output))

    def test_storage_is_private_and_rotation_is_bounded(self):
        from agent.trace import write_trace
        directory = self.root / 'private'
        for index in range(15):
            self.assertTrue(write_trace({'request_id': str(index), 'context': 'x' * 120}, directory, max_bytes=512))
        logs = list(directory.glob('*.jsonl*'))
        self.assertLessEqual(len(logs), 2)
        self.assertTrue(logs)
        for path in logs:
            self.assertLessEqual(path.stat().st_size, 512)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        self.assertEqual(json.loads((directory / 'retrieval.jsonl').read_text().splitlines()[-1])['request_id'], '14')

    def test_private_storage_rejects_symlinks_public_directories_and_oversized_records(self):
        from agent.trace import write_trace
        target = self.root / 'untouched'
        target.write_text('private sentinel')
        directory = self.root / 'private'
        directory.mkdir(mode=0o700)
        (directory / 'retrieval.jsonl').symlink_to(target)
        with self.assertLogs('agent.trace', level='WARNING'):
            self.assertFalse(write_trace({'query': 'secret'}, directory))
        self.assertEqual(target.read_text(), 'private sentinel')
        (directory / 'retrieval.jsonl').unlink()
        directory.chmod(0o755)
        with self.assertLogs('agent.trace', level='WARNING'):
            self.assertFalse(write_trace({'query': 'secret'}, directory))
        self.assertFalse((directory / 'retrieval.jsonl').exists())
        directory.chmod(0o700)
        with self.assertLogs('agent.trace', level='WARNING'):
            self.assertFalse(write_trace({'context': 'x' * 200}, directory, max_bytes=128))
        self.assertFalse((directory / 'retrieval.jsonl').exists())

    def test_fsync_failure_is_observable_without_killing_pipeline(self):
        with patch('agent.trace.os.fsync', side_effect=OSError('PRIVATE-PATH-DETAIL')):
            with self.assertLogs('agent.trace', level='WARNING') as logs:
                response, trace = self.answer()
        self.assertEqual(response['status'], 'ok')
        self.assertEqual(trace['persistence']['status'], 'failed')
        self.assertFalse(trace['evidence_recorded'])
        self.assertNotIn('PRIVATE-PATH-DETAIL', json.dumps(trace) + str(logs.output))
        for row in self.rows():
            self.assertNotEqual(row['persistence']['status'], 'written')
            self.assertFalse(row['evidence_recorded'])

    def test_provider_exception_details_never_reach_logs_response_or_trace(self):
        self.create.side_effect = RuntimeError('SECRET-PROVIDER-CREDENTIAL')
        with self.assertLogs('agent.service', level='WARNING') as logs:
            response, trace = self.answer()
        self.assertEqual(response['status'], 'error')
        self.assertNotIn('SECRET-PROVIDER-CREDENTIAL', json.dumps([response, trace]) + '\n'.join(logs.output))

    def test_explicit_baseline_has_no_graph_evidence(self):
        os.environ['AGENT_RETRIEVAL_MODE'] = 'json_baseline'
        response, trace = self.answer()
        self.assertEqual(response['status'], 'ok')
        self.assertEqual(trace['retrieval']['mode'], 'json_baseline')
        self.assertFalse(trace['evidence_recorded'])
        self.assertFalse(trace['retrieval']['graph_version'])

    def test_unknown_policy_inputs_cannot_be_promoted_to_ok(self):
        self.create.return_value = completion(reply(None))
        for query in ('Đơn đúng 300 nghìn giao hỏa tốc nội thành có miễn phí không?',
                      'Máy bị rơi vỡ, nhận 3 ngày thì có được đổi theo lỗi nhà sản xuất không?'):
            response, trace = self.answer(query)
            self.assertEqual(response['status'], 'error')
            self.assertEqual(trace['retrieval']['outcome'], 'need_clarification')
            self.assertEqual(trace['reason'], 'invalid_provider_response')
            rules = trace['retrieval']['subqueries'][0]['policy_evaluations']
            self.assertTrue(rules)
            self.assertTrue(all(item['outcome'] != 'applicable' for item in rules))


class ProcessorTraceTests(unittest.TestCase):
    def test_request_id_crosses_thread_and_late_cancel_suppresses_callbacks_and_speech(self):
        import llm
        started, release, cancel = threading.Event(), threading.Event(), threading.Event()
        delivered, callbacks, observed = [], [], []
        def helper(session_id, question, *, request_id, origin_reference=None):
            observed.append((session_id, question, request_id, origin_reference))
            started.set()
            release.wait(2)
            return reply(), {'request_id': request_id}
        metadata = {'_timing': {'request_id': 'server-owned', 'started_at': __import__('time').perf_counter()},
                    '_cancel_event': cancel, '_on_agent_response': lambda *args: callbacks.append(args),
                    '_comment_source': 'replay', '_comment_id': 'original', '_comment_live_id': 'room'}
        avatar = SimpleNamespace(sessionid='session', put_msg_txt=lambda *args: delivered.append(args))
        helper_target = 'llm.answer_question_with_trace'
        self.assertTrue(hasattr(llm, 'answer_question_with_trace'), 'Processor needs traced helper boundary')
        with patch(helper_target, side_effect=helper):
            thread = threading.Thread(target=llm.llm_response, args=('SP001 giá?', avatar, metadata))
            thread.start()
            self.assertTrue(started.wait(1))
            cancel.set()
            release.set()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(observed, [('session', 'SP001 giá?', 'server-owned',
                                     {'source': 'replay', 'comment_id': 'original', 'live_id': 'room'})])
        self.assertEqual(delivered, [])
        self.assertEqual(callbacks, [])
        self.assertNotIn('retrieval', metadata)
