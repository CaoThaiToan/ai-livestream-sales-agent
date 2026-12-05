"""Modes must be explicit; a failed graph never reports JSON success."""
from pathlib import Path
import unittest
from agent.catalog import default_catalog
from agent.knowledge_graph import build_graph
from agent.retrieval import retrieve

ROOT = Path(__file__).resolve().parents[1]


class RetrievalModeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = build_graph(ROOT / 'tests/fixtures/week9/technical_fixture', ROOT / '.week9-build/task4')

    def test_graph_dispatcher_preserves_request_and_provenance(self):
        result = retrieve('SP001 giá?', 'request-1', graph=self.graph)
        self.assertEqual((result.mode, result.outcome, result.request_id), ('graph', 'matched', 'request-1'))
        self.assertEqual(result.graph_version, self.graph.graph_version)
        self.assertEqual(set(result.source_versions), {'catalog', 'policy'})
        self.assertTrue(result.subqueries[0].evidence_ids)
        self.assertIn('human_review_unverified', result.context)

    def test_json_baseline_is_old_selector_with_no_graph_evidence_claim(self):
        result = retrieve('Chuột dưới 600k', 'baseline', mode='json_baseline', catalog=default_catalog)
        self.assertEqual((result.mode, result.outcome), ('json_baseline', 'matched'))
        self.assertEqual(result.subqueries[0].final_ids, ('SP001', 'SP002'))
        self.assertFalse(result.graph_version)
        self.assertFalse(result.subqueries[0].evidence_ids)

    def test_graph_failure_missing_graph_and_bad_mode_never_fallback(self):
        for kwargs in ({}, {'graph_error':'stale source mismatch'}, {'mode':'typo'}):
            with self.subTest(kwargs=kwargs):
                result = retrieve('Chuột dưới 600k', 'failure', catalog=default_catalog, **kwargs)
                self.assertEqual(result.outcome, 'error')
                self.assertFalse(result.subqueries)
        result = retrieve('SP001', 'stale', graph=self.graph, graph_error='stale source mismatch')
        self.assertEqual(result.outcome, 'error')
        self.assertIn('stale', result.reason)

    def test_invalid_policy_context_is_error(self):
        for context in ({'order_total_vnd':True}, {'destination_zone':'Hà Nội'}, {'typo':True}):
            result = retrieve('Phí ship?', 'invalid', graph=self.graph, policy_context=context)
            self.assertEqual(result.outcome, 'error')
