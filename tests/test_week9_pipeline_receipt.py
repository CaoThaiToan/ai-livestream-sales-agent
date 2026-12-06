"""Real queue -> llm -> agent -> private receipt, fake external provider only."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from agent.knowledge_graph import build_graph
from server.comment_queue import CommentQueueManager

ROOT = Path(__file__).resolve().parents[1]


class PipelineReceiptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        source = self.root / 'source'
        shutil.copytree(ROOT / 'tests/fixtures/week9/technical_fixture', source)
        graph = build_graph(source, self.root / 'graphs', profile='current_catalog')
        self.env = dict(LLM_PROVIDER='gemini', GEMINI_API_KEY='fixture-key', AGENT_RETRIEVAL_MODE='graph',
                        AGENT_GRAPH_SOURCE_ROOT=str(source), AGENT_GRAPH_VERSION=graph.graph_version,
                        AGENT_GRAPH_ARTIFACT_DIR=str(self.root / 'graphs' / graph.graph_version),
                        AGENT_GRAPH_SOURCE_HASHES=json.dumps({k: {n: s[n] for n in ('raw_sha256', 'lf_sha256')} for k, s in graph.sources.items()}),
                        AGENT_TRACE_DIR=str(self.root / 'traces'), AGENT_ACCEPTANCE_RECEIPT_DIR=str(self.root / 'receipts'))
        self.environment = patch.dict(os.environ, self.env, clear=True)
        self.environment.start()
        self.addCleanup(self.environment.stop)
        client = patch('openai.OpenAI')
        self.client = client.start()
        self.addCleanup(client.stop)
        self.client.return_value.chat.completions.create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(dict(answer='Thông tin thực từ fixture', product_ids=['SP001'], status='ok'))))])

    def run_queue(self):
        delivered = threading.Event()
        self.metadata = []
        avatar = SimpleNamespace(sessionid='sid', flush_talk=lambda: None,
                                 put_msg_txt=lambda answer, metadata: (self.metadata.append(metadata), delivered.set()))
        manager = CommentQueueManager(audio_timeout=1)
        self.addCleanup(manager.close)
        manager.register_session('sid', avatar)
        result = manager.submit(dict(sessionid='sid', source='simulated', live_id='technical', comment_id='c1',
                                     text='SP001 giá?', created_at='2026-12-06T10:00:00+07:00'))
        self.assertTrue(delivered.wait(3), 'real pipeline did not reach TTS enqueue boundary')
        return result, manager

    def receipt(self):
        paths = list((self.root / 'receipts').glob('*.json'))
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0].stat().st_mode & 0o777, 0o600)
        return json.loads(paths[0].read_text())

    def test_queue_pipeline_retains_same_request_prior_write_receipt_without_public_fields(self):
        result, manager = self.run_queue()
        retained = self.receipt()
        trace = retained['trace']
        self.assertEqual(trace['request_id'], result['request_id'])
        self.assertEqual(trace['retrieval']['request_id'], result['request_id'])
        self.assertEqual(trace['origin_reference']['comment_id'], 'c1')
        self.assertEqual(trace['persistence']['status'], 'written')
        self.assertTrue(trace['evidence_recorded'])
        self.assertEqual(retained['receipt_kind'], 'prior_trace_write_receipt')
        self.assertNotIn('receipt_persistence', retained)
        ordinary = json.loads((self.root / 'traces/retrieval.jsonl').read_text())
        self.assertEqual(ordinary['persistence']['status'], 'pending')
        self.assertNotIn('trace', manager.get_by_request_id('sid', result['request_id']))
        self.assertFalse(any('receipt' in key or 'trace' in key for key in self.metadata[0]))

    def test_trace_fsync_failure_retained_as_failure_same_request_and_speech_continues(self):
        fsync = os.fsync
        calls = []
        def fail_first(fd):
            calls.append(fd)
            if len(calls) == 1:
                raise OSError('technical disk failure')
            return fsync(fd)
        with patch('os.fsync', side_effect=fail_first):
            result, _ = self.run_queue()
        trace = self.receipt()['trace']
        self.assertEqual(trace['request_id'], result['request_id'])
        self.assertEqual(trace['persistence']['status'], 'failed')
        self.assertFalse(trace['evidence_recorded'])

    def test_default_off_creates_no_acceptance_receipt(self):
        os.environ.pop('AGENT_ACCEPTANCE_RECEIPT_DIR')
        self.run_queue()
        self.assertFalse((self.root / 'receipts').exists())

    def test_receipt_capacity_exact_bound_preserves_existing_bytes(self):
        from agent.trace import retain_acceptance_receipt
        directory = self.root / 'receipts'
        directory.mkdir(mode=0o700)
        old = directory / ('0' * 64 + '.json')
        old.write_bytes(b'original evidence')
        # Only enumeration is synthetic: actual exclusive write/fsync/locking remain real.
        # One lock plus N receipts, without 10,000 costly fsynced fixture writes.
        for count, expected in ((9999, True), (10000, False), (10001, False)):
            entries = [directory / '.receipt-lock'] + [directory / (str(i) + '.json') for i in range(count)]
            with self.subTest(count=count), patch.object(Path, 'iterdir', return_value=iter(entries)):
                result = retain_acceptance_receipt(dict(request_id='cap-' + str(count)))
                self.assertEqual(result, expected)
                new = directory / (hashlib.sha256(('cap-' + str(count)).encode()).hexdigest() + '.json')
                self.assertEqual(new.exists(), expected)
                self.assertEqual(old.read_bytes(), b'original evidence')


    def test_private_sink_is_exclusive_and_never_overwrites_or_follows_links(self):
        from agent.trace import retain_acceptance_receipt
        trace = dict(request_id='r', persistence={'status': 'written'}, evidence_recorded=True)
        self.assertTrue(retain_acceptance_receipt(trace))
        path = next((self.root / 'receipts').glob('*.json'))
        first = path.read_bytes()
        self.assertFalse(retain_acceptance_receipt(dict(trace, evidence_recorded=False)))
        self.assertEqual(path.read_bytes(), first)
        path.unlink()
        target = self.root / 'target'
        target.write_text('untouched')
        path.symlink_to(target)
        self.assertFalse(retain_acceptance_receipt(trace))
        self.assertEqual(target.read_text(), 'untouched')
