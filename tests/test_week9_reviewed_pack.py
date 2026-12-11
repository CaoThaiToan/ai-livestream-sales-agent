"""Fresh offline engineering regression on delivered 8f019d5 bytes.

Source declarations and fake provider answers establish no human/audio acceptance.
K9-05/09 and L9-08 retain their original, unresolved rubric conflicts.
"""
import csv
from dataclasses import replace
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from agent.knowledge_graph import build_graph, load_graph, GraphValidationError
from agent.graph_retriever import GraphRetriever
from collectors.contracts import CaptureEvent
from collectors.normalize import canonicalize
from scripts import evaluate_week9 as ev
from scripts.week9_case_suites import optional_suites

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'data/week9'
VERSION = '4fd24de8cfb200507490c4a178571b96855f636b15bf8a7e9250c24f93c7d36e'
PINS = {source: dict(raw_sha256=hashed, lf_sha256=hashed) for source, hashed in {
    'catalog': '2527f5b27af187c530cb0fbe1a41a668a984def5873eb823747f1899a1454b3f',
    'policy': 'eca2d3fe7729a2979a1e1a691bb3131196e6a745557c56dabd9bf4dd204d0323',
}.items()}


class ReviewedPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root = Path(cls.temporary.name)
        cls.graph = build_graph(PACK, cls.root / 'graphs', source_root=PACK,
                                transport_mode='strict', profile='current_catalog')
        cls.artifact = cls.root / 'graphs' / cls.graph.graph_version
        cls.retriever = GraphRetriever(cls.graph)
        cls.knowledge = {row['case_id']: row for row in csv.DictReader(io.StringIO(
            (ROOT / 'tests/week9/knowledge_cases.csv').read_text()))}

    def retrieve(self, question, **kwargs):
        return self.retriever.retrieve(question, 'offline-reviewed-pack', **kwargs)

    def test_exact_build_identity_counts_sources_and_catalog_preservation(self):
        self.assertEqual(self.graph.graph_version, VERSION)
        self.assertEqual((len(self.graph.entities), len(self.graph.facts), len(self.graph.aliases)), (131, 200, 51))
        self.assertEqual(self.graph.manifest['review_status'], 'provenance_validated_human_review_unverified')
        loaded = load_graph(self.artifact, source_root=PACK, expected_graph_version=VERSION,
                            expected_source_hashes=PINS, transport_mode='strict')
        self.assertEqual(loaded.graph_version, VERSION)
        self.assertEqual(json.loads((PACK / 'products.json').read_text()), json.loads((ROOT / 'data/products.json').read_text()))
        self.assertEqual({key: {pin: source[pin] for pin in ('raw_sha256', 'lf_sha256')}
                          for key, source in loaded.sources.items()}, PINS)
        for pid in ('SP003', 'SP012'):
            fact = loaded.facts[loaded.literals[pid]['stock'][0]]
            self.assertEqual(fact['literal_value'], 0)

    def test_stale_graph_source_pin_and_partial_pin_reject(self):
        for version, pins in [('0' * 64, PINS), (VERSION, {'catalog': PINS['catalog']}),
                              (VERSION, {**PINS, 'policy': dict(raw_sha256='0' * 64, lf_sha256='0' * 64)})]:
            with self.subTest(version=version, pins=pins), self.assertRaises(GraphValidationError):
                load_graph(self.artifact, source_root=PACK, expected_graph_version=version, expected_source_hashes=pins)

    def test_real_fact_bindings_and_aliases_are_not_fixture_assumptions(self):
        self.assertEqual(self.graph.resolve_alias('  M220 '), ('SP001',))
        for alias, expected in [('LOGITECH', ('SP001', 'SP005')), (' baseus ', ('SP008', 'SP013', 'SP015'))]:
            self.assertEqual(self.graph.resolve_alias(alias), expected)
            result = self.retrieve(alias.strip() + ' giá?')
            self.assertEqual(result.outcome, 'need_clarification')
            self.assertEqual(result.subqueries[0].resolved_entity_ids, expected)
        for cid in ('K9-01', 'K9-02'):
            result = self.retrieve(self.knowledge[cid]['question'])
            self.assertEqual(result.outcome, 'matched')
            self.assertEqual(result.subqueries[0].final_ids, ('SP001',))
            facts = {e['fact_id']: e for e in result.subqueries[0].evidence}
            self.assertTrue(set(self.knowledge[cid]['required_evidence_ids'].split(';')) <= set(facts))
            self.assertTrue(all(fact['subject_id'] == 'SP001' for fact in facts.values()))

    def test_k9_12_wrong_subject_source_selector_rejects_actual_pack_copy(self):
        with tempfile.TemporaryDirectory() as temporary:
            pack = Path(temporary) / 'pack'
            shutil.copytree(PACK, pack)
            rows = list(csv.DictReader(io.StringIO((pack / 'facts.csv').read_text())))
            price = next(row for row in rows if row['fact_id'] == 'SP001:price_vnd:0002')
            price['source_selector'] = '{"kind":"product_field","product_id":"SP002","field":"price_vnd"}'
            price['literal_value'] = '450000'
            with (pack / 'facts.csv').open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            with self.assertRaisesRegex(GraphValidationError, 'fact subject'):
                build_graph(pack, Path(temporary) / 'artifacts', profile='current_catalog')

    def test_stdlib_definition_provenance_rejects_unknown_pack_and_stale_source(self):
        for name, replacement in [('pack.json', '{"schema_version":"future","pack_kind":"reviewed_handoff","pack_id":"other"}'),
                                   ('products.json', '[]')]:
            with tempfile.TemporaryDirectory() as temporary:
                pack = Path(temporary) / 'pack'
                shutil.copytree(PACK, pack)
                (pack / name).write_text(replacement)
                with self.assertRaises(ValueError):
                    optional_suites(ROOT / 'tests/week9', pack)

    def test_thresholds_stock_filter_and_missing_attribute_remain_distinct(self):
        under = self.retrieve('Chuột dưới 299k')
        inclusive = self.retrieve('Chuột tối đa 299k')
        self.assertEqual(under.subqueries[0].final_ids, ())
        self.assertEqual(inclusive.subqueries[0].final_ids, ('SP001',))
        self.assertEqual(self.retrieve(self.knowledge['K9-03']['question']).subqueries[0].final_ids, ('SP001', 'SP002'))
        compared = self.retrieve(self.knowledge['K9-04']['question'])
        self.assertEqual([row.final_ids for row in compared.subqueries], [(), ('SP001',)])
        missing = self.retrieve(self.knowledge['K9-07']['question'])
        self.assertEqual(missing.outcome, 'missing_facts')
        self.assertIn('SP001:color', missing.subqueries[0].missing_facts)
        self.assertEqual(self.retrieve(self.knowledge['K9-08']['question']).outcome, 'no_data')

    def test_shipping_boundaries_and_k9_05_conditional_rubric_stay_honest(self):
        for amount in (299999, 300000, 300001):
            for delivery in ('standard', 'express'):
                for zone in ('inner_hn_hcm', 'outer_or_other'):
                    result = self.retrieve('Phí giao hàng?', policy_context=dict(
                        order_total_vnd=amount, delivery_type=delivery, destination_zone=zone))
                    applicable = [p for p in result.subqueries[0].policy_evaluations if p['outcome'] == 'applicable']
                    expected = ('free_shipping' if amount >= 300000 else
                                'standard_shipping_inner' if zone == 'inner_hn_hcm' else 'standard_shipping_other') if delivery == 'standard' else (
                                    'express_shipping_inner' if zone == 'inner_hn_hcm' else None)
                    self.assertEqual([p['kind'] for p in applicable], [expected] if expected else [])
        result = self.retrieve(self.knowledge['K9-05']['question'])
        self.assertEqual(self.knowledge['K9-05']['expected_status'], 'ok')
        self.assertEqual(result.outcome, 'need_clarification')
        express = next(p for p in result.subqueries[0].policy_evaluations if p['kind'] == 'express_shipping_inner')
        self.assertEqual(express['outcome'], 'need_more_context')
        self.assertIn('destination_zone', express['missing_fields'])
        self.assertEqual(express['rule']['then']['shipping_fee_vnd'], 40000)

    def test_return_typed_conditions_never_close_k9_09_natural_prose_conflict(self):
        complete = dict(days_since_receipt=7, manufacturer_fault=True, box_present=True,
                        accessories_complete=True, manual_present=True,
                        gift_state='all_supplied_present', has_excluded_damage=False)
        result = self.retrieve('Tôi có được đổi trả không?', policy_context=complete)
        self.assertEqual(result.subqueries[0].policy_evaluations[0]['outcome'], 'applicable')
        for field in complete:
            context = dict(complete)
            context.pop(field)
            result = self.retrieve('Tôi có được đổi trả không?', policy_context=context)
            self.assertEqual(result.outcome, 'need_clarification')
            self.assertIn(field, result.subqueries[0].policy_evaluations[0]['missing_fields'])
        result = self.retrieve('Tôi có được đổi trả không?', policy_context={**complete, 'has_excluded_damage': True})
        self.assertEqual(result.subqueries[0].policy_evaluations[0]['outcome'], 'inapplicable')
        natural = self.retrieve(self.knowledge['K9-09']['question'])
        self.assertEqual(self.knowledge['K9-09']['expected_status'], 'ok')
        self.assertEqual(natural.outcome, 'need_clarification')
        policy = natural.subqueries[0].policy_evaluations[0]
        self.assertEqual(len(policy['rule']['when']['all']), 8)
        self.assertIn('has_excluded_damage', policy['missing_fields'])

    def test_l9_08_preserved_gold_conflict_received_at_fallback_and_bad_timestamps(self):
        capture = CaptureEvent('capture', 'tiktok', 'room', 'comment', 'M220?',
                               '2026-12-12T10:00:00+07:00', None, 'fixture')
        self.assertEqual(canonicalize(capture, 'fixture')['created_at'], capture.received_at)
        for invalid in [replace(capture, received_at='invalid'), replace(capture, timestamp_basis='platform_created_at'),
                        replace(capture, platform_created_at='invalid', timestamp_basis='platform_created_at')]:
            with self.assertRaisesRegex(ValueError, 'invalid_timestamp'):
                canonicalize(invalid, 'fixture')
        for invalid in [replace(capture, native_comment_id=''), replace(capture, raw_text=' '),
                        replace(capture, raw_text='a' * 501)]:
            with self.assertRaises(ValueError):
                canonicalize(invalid, 'fixture')

    def test_qualified_content_real_graph_and_fake_provider_keep_exact_runtime_pins(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'run'
            env = dict(AGENT_RETRIEVAL_MODE='graph', AGENT_GRAPH_SOURCE_ROOT=str(PACK),
                       AGENT_GRAPH_ARTIFACT_DIR=str(self.artifact), AGENT_GRAPH_VERSION=VERSION,
                       AGENT_GRAPH_SOURCE_HASHES=json.dumps(PINS), LLM_PROVIDER='gemini',
                       GEMINI_API_KEY='test-only-key', AGENT_TRACE_DIR=str(Path(temporary) / 'trace'))
            with patch.dict(os.environ, env, clear=True), patch('openai.OpenAI') as client:
                client.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps(
                    dict(answer='M220 giá 299000 đồng, bảo hành 12 tháng.', product_ids=['SP001'], status='ok'))
                self.assertEqual(ev.main(['--output-dir', str(output), '--execution-mode', 'services',
                                          '--allow-paid-services', '--sid', 'fixture', '--retrieval-mode', 'graph',
                                          '--case', 'knowledge:K9-01']), 0)
            manifest = json.loads((output / 'manifest.json').read_text())
            settings = manifest['groups'][manifest['pinned_group']]
            self.assertEqual(settings['graph_identity'], VERSION)
            self.assertEqual(settings['source_hashes'], {key: pins['raw_sha256'] for key, pins in PINS.items()})
            rows = list(csv.DictReader(io.StringIO((output / 'results.csv').read_text())))
            attempted = [row for row in rows if row['attempt_started_at']]
            self.assertEqual(len(attempted), 1)
            self.assertEqual(attempted[0]['suite'], 'knowledge')
            receipt = json.loads((output / attempted[0]['trace_reference']).read_text())
            self.assertEqual(receipt['trace']['retrieval']['graph_version'], VERSION)
            self.assertTrue(receipt['trace']['retrieval']['subqueries'][0]['evidence_ids'])
            self.assertEqual(attempted[0]['content_verdict'], 'not_run')
            self.assertEqual(attempted[0]['audio_result'], 'not_observed')
