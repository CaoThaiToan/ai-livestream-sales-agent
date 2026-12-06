"""Technical simulated fixtures: engineering checks, not reviewed gold answers."""
import csv
import hashlib
import json
from dataclasses import replace
from pathlib import Path
import shutil
import tempfile
from types import MappingProxyType
import unittest

from agent.knowledge_graph import build_graph
from agent.graph_retriever import GraphRetriever

ROOT = Path(__file__).resolve().parents[1]


class GraphRetrieverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = build_graph(ROOT / 'tests/fixtures/week9/technical_fixture',
                                ROOT / '.week9-build/task4', profile='current_catalog')

    def retrieve(self, query, **kwargs):
        result = GraphRetriever(self.graph).retrieve(query, 'test-request', **kwargs)
        self.assertEqual(result.context_sha256, hashlib.sha256(result.context.encode()).hexdigest())
        context = json.loads(result.context)
        for item in context['evidence']:
            fact = self.graph.facts[item['fact_id']]
            self.assertEqual(item['subject_id'], fact['subject_id'])
            self.assertEqual(item['source_id'], fact['source_id'])
            self.assertEqual(item['source_selector'], dict(fact['source_selector']))
        for sub in result.subqueries:
            self.assertEqual(set(sub.evidence_ids), {e['fact_id'] for e in sub.evidence})
            for step in sub.traversal:
                fact = self.graph.facts[step['evidence_id']]
                if step['derived']:
                    self.assertEqual(step['from_id'], 'source:' + fact['source_id'])
                    self.assertEqual(step['to_id'], fact['subject_id'])
                else:
                    self.assertEqual({step['from_id'], step['to_id']},
                                     {fact['subject_id'], fact['object_id']})
        return result

    def test_named_facts_and_feature_are_source_backed(self):
        result = self.retrieve('SP001 giá kho DPI và bảo hành?')
        sub = result.subqueries[0]
        self.assertEqual(result.outcome, 'matched')
        self.assertEqual(sub.final_ids, ('SP001',))
        values = {read['predicate']: read['value'] for read in sub.literal_reads}
        self.assertEqual((values['price_vnd'], values['stock'], values['warranty_months']), (299000, 15, 12))
        dpi = [step for step in sub.traversal if step['relation'] == 'HAS_FEATURE'
               and self.graph.entities[step['to_id']]['label'] == 'Độ phân giải 1000 DPI']
        self.assertEqual(len(dpi), 1)
        self.assertEqual(self.graph.facts[dpi[0]['evidence_id']]['source_selector']['index'], 3)
        self.assertNotIn('dpi', values)

    def test_alias_and_named_sold_out_remain_available(self):
        for query, expected in [('M220 giá?', ('SP001',)), ('SP003 còn hàng?', ('SP003',)),
                                ('SP012 giá?', ('SP012',))]:
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.subqueries[0].final_ids, expected)
                self.assertEqual(result.outcome, 'matched')

    def test_budget_boundaries_keep_all_matches_and_rejection_evidence(self):
        for query, expected, op in [('Tất cả chuột dưới 299k', (), 'lt'),
                                    ('Chuột tối đa 299k', ('SP001',), 'lte'),
                                    ('Tất cả chuột dưới 600k', ('SP001', 'SP002'), 'lt')]:
            with self.subTest(query=query):
                result = self.retrieve(query)
                sub = result.subqueries[0]
                self.assertEqual(sub.final_ids, expected)
                self.assertEqual(sub.outcome, 'matched' if expected else 'no_matches')
                self.assertEqual(sub.constraints[0]['op'], op)
                self.assertEqual(set(sub.candidate_ids), {'SP001', 'SP002', 'SP003'})
                self.assertEqual({c['subject_id'] for c in sub.checks if c['field'] == 'price_vnd'},
                                 {'SP001', 'SP002', 'SP003'})
                self.assertTrue(any(s['relation'] == 'IN_CATEGORY' for s in sub.traversal))

    def test_two_budgets_are_independent_even_without_repeated_category(self):
        result = self.retrieve('Chuột dưới 299k so với tối đa 299k?')
        self.assertEqual(len(result.subqueries), 2)
        left, right = result.subqueries
        self.assertEqual((left.constraints[0]['op'], right.constraints[0]['op']), ('lt', 'lte'))
        self.assertEqual((left.final_ids, right.final_ids), ((), ('SP001',)))
        self.assertEqual(left.outcome, 'no_matches')

    def test_mousepad_does_not_match_mouse_and_all_is_not_top_k(self):
        self.assertEqual(self.retrieve('Lót chuột còn hàng').subqueries[0].final_ids, ('SP014',))
        result = self.retrieve('Tất cả sản phẩm dưới 3 triệu')
        self.assertEqual(len(result.subqueries[0].final_ids), 13)
        self.assertNotIn('SP003', result.subqueries[0].final_ids)
        self.assertNotIn('SP012', result.subqueries[0].final_ids)

    def test_unknown_id_and_ambiguous_alias_do_not_choose_first(self):
        self.assertEqual(self.retrieve('SP999 giá?').outcome, 'no_data')
        graph = replace(self.graph, alias_index=MappingProxyType({**self.graph.alias_index, 'chuột': ('SP001', 'SP002')}))
        result = GraphRetriever(graph).retrieve('chuột giá?', 'ambiguous')
        self.assertEqual(result.outcome, 'need_clarification')
        self.assertEqual(result.subqueries[0].resolved_entity_ids, ('SP001', 'SP002'))
        self.assertEqual(GraphRetriever(graph).retrieve('SP001 chuột giá?', 'explicit').subqueries[0].final_ids, ('SP001',))

    def test_missing_color_is_unknown_not_negative_or_color_stock(self):
        result = self.retrieve('SP001 màu đen còn bao nhiêu?')
        self.assertEqual(result.outcome, 'missing_facts')
        sub = result.subqueries[0]
        self.assertIn('SP001:color', sub.missing_facts)
        self.assertIn('SP001:color_stock', sub.missing_facts)
        self.assertFalse(any(e['predicate'] in ('color', 'color_stock') for e in sub.evidence))

    def test_generic_missing_price_is_distinct_from_no_matches(self):
        # A real generic import omits the fact, not just its validated index.
        with tempfile.TemporaryDirectory(dir=ROOT / '.week9-build/task4') as temp:
            pack = Path(temp) / 'pack'
            shutil.copytree(ROOT / 'tests/fixtures/week9/technical_fixture', pack)
            with (pack / 'facts.csv').open(newline='', encoding='utf-8') as stream:
                reader = csv.DictReader(stream)
                headers = reader.fieldnames
                rows = [r for r in reader if not (r['subject_id'] == 'SP001' and r['predicate'] == 'price_vnd')]
            with (pack / 'facts.csv').open('w', newline='', encoding='utf-8') as stream:
                writer = csv.DictWriter(stream, fieldnames=headers)
                writer.writeheader()
                writer.writerows(rows)
            graph = build_graph(pack, Path(temp) / 'artifacts', profile='generic')
            self.assertNotIn('price_vnd', graph.literals['SP001'])
            result = GraphRetriever(graph).retrieve('Chuột tối đa 299k', 'partial')
        self.assertEqual(result.outcome, 'missing_facts')
        self.assertIn('SP001:price_vnd', result.subqueries[0].missing_facts)
        self.assertEqual(result.subqueries[0].final_ids, ())

    def test_feature_and_use_case_require_relation_evidence(self):
        result = self.retrieve('Chuột không dây dưới 600k cho văn phòng')
        self.assertEqual(result.subqueries[0].final_ids, ('SP001',))
        sub = result.subqueries[0]
        for field in ('HAS_FEATURE', 'SUITABLE_FOR'):
            self.assertTrue(any(c['field'] == field and c['outcome'] == 'pass' for c in sub.checks))
        unknown = self.retrieve('Chuột tương thích PS5 dưới 600k')
        self.assertEqual(unknown.outcome, 'missing_facts')
        self.assertFalse(unknown.subqueries[0].final_ids)

    def test_supported_recommendation_ignores_only_excluded_candidate_unknowns(self):
        for query in ('Chuột không dây dưới 600k', 'Chuột không dây dưới 600k cho văn phòng'):
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.outcome, 'matched')
                sub = result.subqueries[0]
                self.assertEqual(sub.final_ids, ('SP001',))
                self.assertFalse(sub.missing_facts)
                self.assertTrue(any(c['subject_id'] == 'SP002' and c['outcome'] == 'unknown' for c in sub.checks))
        for query in ('Tất cả chuột không dây dưới 600k', 'SP002 không dây?',
                      'Chuột chống nước dưới 600k', 'Chuột bluetooth dưới 100k'):
            with self.subTest(query=query):
                self.assertEqual(self.retrieve(query).outcome, 'missing_facts')

    def test_negated_features_never_become_positive_constraints(self):
        for phrase, expected in (('có dây', ('SP002',)), ('không dây', ('SP001',)),
                                 ('không có dây', ('SP001',))):
            with self.subTest(phrase=phrase):
                result = self.retrieve('Chuột ' + phrase + ' dưới 600k')
                self.assertEqual(result.subqueries[0].final_ids, expected)
                self.assertEqual(result.outcome, 'matched')
        for phrase in ('không bluetooth', 'chưa có dây', 'không cần chống ồn', 'không phải không dây', 'không 1000 dpi'):
            with self.subTest(phrase=phrase):
                result = self.retrieve('Chuột ' + phrase + ' dưới 600k')
                self.assertEqual(result.outcome, 'missing_facts')
                self.assertFalse(result.subqueries[0].final_ids)
        for query in ('Chuột không có dây dưới 600k so với tối đa 500k',
                      'Chuột có dây dưới 600k so với không có dây tối đa 500k'):
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.subqueries[1].final_ids, ('SP001',))
                self.assertEqual(result.outcome, 'matched')
        result = self.retrieve('Chuột bluetooth dưới 600k so với không bluetooth tối đa 500k')
        self.assertEqual(result.subqueries[1].outcome, 'missing_facts')
        self.assertFalse(result.subqueries[1].final_ids)


    def test_shipping_thresholds_preserve_complete_rules_and_membership(self):
        for context, kind, fee in [({'order_total_vnd':300000, 'delivery_type':'standard'}, 'free_shipping', 0),
                                   ({'order_total_vnd':300000, 'delivery_type':'express', 'destination_zone':'inner_hn_hcm'}, 'express_shipping_inner', 40000),
                                   ({'order_total_vnd':299000, 'delivery_type':'standard', 'destination_zone':'inner_hn_hcm'}, 'standard_shipping_inner', 20000)]:
            with self.subTest(context=context):
                result = self.retrieve('Phí giao hàng?', policy_context=context)
                sub = result.subqueries[0]
                applicable = [p for p in sub.policy_evaluations if p['outcome'] == 'applicable']
                self.assertEqual([p['kind'] for p in applicable], [kind])
                self.assertEqual(applicable[0]['rule']['then']['shipping_fee_vnd'], fee)
                self.assertGreaterEqual(len(applicable[0]['rule']['when']['all']), 2)
                self.assertTrue(any(step['derived'] for step in sub.traversal))
                self.assertEqual(result.outcome, 'matched')

    def test_policy_query_text_conservative_extraction(self):
        result = self.retrieve('Đơn 300k giao tiêu chuẩn phí ship bao nhiêu?')
        self.assertEqual([p['kind'] for p in result.subqueries[0].policy_evaluations if p['outcome'] == 'applicable'], ['free_shipping'])
        result = self.retrieve('Đơn 299k giao tiêu chuẩn ở Hà Nội phí ship?')
        self.assertEqual(result.outcome, 'need_clarification')
        self.assertFalse(any(p['outcome'] == 'applicable' for p in result.subqueries[0].policy_evaluations))
        result = self.retrieve('Đơn 300k hỏa tốc nội thành Hà Nội phí ship?')
        self.assertEqual([p['kind'] for p in result.subqueries[0].policy_evaluations if p['outcome'] == 'applicable'], ['express_shipping_inner'])
        # Exact guide-shaped natural query: retain a conditional 40k rule even
        # though bare 'nội thành' does not identify the supported city zone.
        result = self.retrieve('Đơn đúng 300 nghìn giao hỏa tốc nội thành có miễn phí không?')
        express = next(p for p in result.subqueries[0].policy_evaluations if p['kind'] == 'express_shipping_inner')
        self.assertEqual(express['rule']['then']['shipping_fee_vnd'], 40000)
        self.assertEqual(express['outcome'], 'need_more_context')
        self.assertIn('destination_zone', express['missing_fields'])
        self.assertEqual(len(express['rule']['when']['all']), 2)

    def test_return_rule_descriptive_query_does_not_assert_eligibility(self):
        result = self.retrieve('Chính sách đổi trả 7 ngày điều kiện gì?')
        self.assertEqual(result.outcome, 'matched')
        policy = result.subqueries[0].policy_evaluations[0]
        self.assertEqual(policy['outcome'], 'need_more_context')
        self.assertEqual(len(policy['rule']['when']['all']), 8)
        self.assertIn('has_excluded_damage', policy['missing_fields'])

    def test_return_eligibility_all_conditions_unknown_and_exclusions(self):
        complete = dict(days_since_receipt=7, manufacturer_fault=True, box_present=True,
                        accessories_complete=True, manual_present=True,
                        gift_state='all_supplied_present', has_excluded_damage=False)
        result = self.retrieve('Tôi có được đổi trả không?', policy_context=complete)
        self.assertEqual(result.subqueries[0].policy_evaluations[0]['outcome'], 'applicable')
        self.assertEqual(result.outcome, 'matched')
        result = self.retrieve('Tôi có được đổi trả không?', policy_context={'days_since_receipt':7})
        self.assertEqual(result.outcome, 'need_clarification')
        result = self.retrieve('Tôi có được đổi trả không?', policy_context={'has_excluded_damage':True})
        self.assertEqual(result.subqueries[0].policy_evaluations[0]['outcome'], 'inapplicable')
        self.assertEqual(result.outcome, 'no_matches')

    def test_negated_fault_damage_and_bare_days_are_not_positive_context(self):
        result = self.retrieve('Tôi không bị rơi vỡ, không lỗi nhà sản xuất, nhận 7 ngày, được đổi trả không?')
        policy = result.subqueries[0].policy_evaluations[0]
        self.assertEqual(policy['outcome'], 'need_more_context')
        self.assertIn('manufacturer_fault', policy['missing_fields'])
        self.assertIn('has_excluded_damage', policy['missing_fields'])
        # Natural positive damage is also deliberately not interpreted as a
        # reviewed typed exclusion mapping. It still retrieves the full rule.
        result = self.retrieve('Máy bị rơi vỡ, nhận 3 ngày thì có được đổi theo lỗi nhà sản xuất không?')
        policy = result.subqueries[0].policy_evaluations[0]
        self.assertEqual(policy['outcome'], 'need_more_context')
        self.assertIn('days_since_receipt', policy['missing_fields'])
        self.assertIn('has_excluded_damage', policy['missing_fields'])
        self.assertEqual(len(policy['rule']['when']['all']), 8)
        exclusion = next(c for c in policy['rule']['when']['all'] if c['field'] == 'has_excluded_damage')
        self.assertIs(exclusion['value'], False)

    def test_context_is_request_scoped_and_immutable(self):
        first = self.retrieve('SP001 giá?')
        second = self.retrieve('SP012 giá?')
        self.assertNotEqual(first.context_sha256, second.context_sha256)
        self.assertTrue(all(e['subject_id'] == 'SP001' for e in json.loads(first.context)['evidence']))
        with self.assertRaises(TypeError):
            first.subqueries[0].evidence[0]['subject_id'] = 'SP999'

    def test_broken_edge_reference_is_error_without_context_success(self):
        incoming = dict(self.graph.incoming)
        cat = next(k for k,v in self.graph.entities.items() if v['entity_type'] == 'Category' and v['label'] == 'Chuột máy tính')
        incoming[cat] = ('not-a-fact',)
        result = GraphRetriever(replace(self.graph, incoming=incoming)).retrieve('Chuột dưới 600k', 'broken')
        self.assertEqual(result.outcome, 'error')
        self.assertFalse(result.subqueries)

    def test_different_category_budgets_keep_local_scope(self):
        result = self.retrieve('Chuột dưới 600k và bàn phím tối đa 650k')
        self.assertEqual([s.final_ids for s in result.subqueries], [('SP001', 'SP002'), ('SP004', 'SP005')])
        self.assertEqual([s.constraints[0]['value'] for s in result.subqueries], [600000, 650000])

    def test_known_alias_does_not_hide_unknown_model(self):
        result = self.retrieve('So sánh M220 và M999 có kết nối 2.4GHz không?')
        self.assertEqual(result.outcome, 'no_data')
        self.assertFalse(result.subqueries[0].final_ids)

    def test_legacy_named_specification_questions_remain_factual(self):
        for query, pid in [('Đèn Baseus i-wok 3 dùng nguồn 5V không?', 'SP015'),
                            ('Sony WH-CH720N có chip V1 không?', 'SP009'),
                            ('Hub Ugreen 70411 giá bao nhiêu?', 'SP012')]:
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.subqueries[0].final_ids, (pid,))
                self.assertEqual(result.outcome, 'matched')

    def test_graph_category_index_drives_results(self):
        cat = next(k for k,v in self.graph.entities.items() if v['entity_type'] == 'Category' and v['label'] == 'Chuột máy tính')
        incoming = dict(self.graph.incoming)
        incoming[cat] = ()
        result = GraphRetriever(replace(self.graph, incoming=incoming)).retrieve('Chuột dưới 600k', 'no-edges')
        self.assertEqual(result.outcome, 'no_matches')
        self.assertFalse(result.subqueries[0].candidate_ids)

    def test_named_over_budget_is_retained_with_failed_check(self):
        result = self.retrieve('M220 có dưới 200 nghìn không?')
        self.assertEqual(result.subqueries[0].final_ids, ('SP001',))
        check = next(c for c in result.subqueries[0].checks if c['field'] == 'price_vnd')
        self.assertEqual((check['op'], check['expected'], check['actual'], check['outcome']), ('lt', 200000, 299000, 'fail'))

    def test_order_exact_amount_and_return_eligibility_stay_separate(self):
        result = self.retrieve('Đơn đúng 300 nghìn giao tiêu chuẩn phí ship?')
        self.assertEqual([p['kind'] for p in result.subqueries[0].policy_evaluations if p['outcome'] == 'applicable'], ['free_shipping'])
        result = self.retrieve('Đơn 300k giao tiêu chuẩn phí ship và tôi có được đổi trả không?')
        self.assertEqual(result.outcome, 'need_clarification')

    def test_unrecognized_request_feature_is_not_satisfied(self):
        result = self.retrieve('Chuột chống nước dưới 600k')
        self.assertEqual(result.outcome, 'missing_facts')
        self.assertFalse(result.subqueries[0].final_ids)

    def test_shipping_negation_does_not_assert_delivery_type(self):
        result = self.retrieve('Đơn 300k không giao tiêu chuẩn phí ship bao nhiêu?')
        self.assertFalse(any(p['outcome'] == 'applicable' for p in result.subqueries[0].policy_evaluations))
        self.assertEqual(result.outcome, 'need_clarification')

    def test_trace_copy_is_json_safe_detached_and_contains_versions(self):
        result = self.retrieve('SP001 giá?')
        trace = result.to_dict()
        json.dumps(trace, ensure_ascii=False)
        trace['subqueries'][0]['evidence'][0]['subject_id'] = 'changed'
        self.assertNotEqual(result.subqueries[0].evidence[0]['subject_id'], 'changed')
        self.assertEqual(json.loads(result.context)['graph_metadata']['versions']['build_version'], 'week9-builder-v1')

    def test_policy_condition_trace_has_actual_pass_fail_unknown(self):
        result = self.retrieve('Phí ship?', policy_context={'delivery_type':'express', 'order_total_vnd':300000})
        sub = result.subqueries[0]
        free_delivery = next(c for c in sub.checks if c['subject_id'] == 'TEST-POLICY-FREE' and c['field'] == 'delivery_type')
        self.assertEqual(free_delivery['outcome'], 'fail')
        self.assertEqual(next(c for c in sub.checks if c['subject_id'] == 'TEST-POLICY-FREE' and c['field'] == 'order_total_vnd')['outcome'], 'pass')
        self.assertEqual(next(c for c in sub.checks if c['subject_id'] == 'TEST-POLICY-EXPRESS' and c['field'] == 'destination_zone')['outcome'], 'unknown')

    def test_context_stores_evidence_once_and_keeps_subquery_references(self):
        context = json.loads(self.retrieve('SP001 giá?').context)
        self.assertNotIn('evidence', context['subqueries'][0])
        self.assertEqual(set(context['subqueries'][0]['evidence_ids']), {e['fact_id'] for e in context['evidence']})

    def test_comparison_inherits_feature_use_case_and_unknown_attributes(self):
        for query, field in [
            ('Chuột không dây dưới 600k so với tối đa 600k', 'HAS_FEATURE'),
            ('Chuột cho văn phòng dưới 600k so với tối đa 600k', 'SUITABLE_FOR'),
        ]:
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual([sub.final_ids for sub in result.subqueries], [('SP001',), ('SP001',)])
                for sub in result.subqueries:
                    checks = [c for c in sub.checks if c['field'] == field and c['subject_id'] == 'SP001']
                    self.assertEqual(len(checks), 1)
                    self.assertEqual(checks[0]['outcome'], 'pass')
                    self.assertTrue(checks[0]['evidence_ids'])
        result = self.retrieve('Chuột màu hồng dưới 600k so với tối đa 600k')
        for sub in result.subqueries:
            self.assertEqual(sub.outcome, 'missing_facts')
            self.assertFalse(sub.final_ids)
            self.assertIn('SP001:color', sub.missing_facts)

    def test_comparison_explicit_category_or_requirement_overrides_inheritance(self):
        for query, expected in [
            ('Chuột không dây cho văn phòng dưới 600k so với bàn phím có dây tối đa 650k', ('SP004',)),
            ('Chuột không dây dưới 600k so với có dây tối đa 600k', ('SP002',)),
            ('Chuột cho văn phòng dưới 600k so với chơi game tối đa 600k', ('SP002',)),
        ]:
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.subqueries[1].final_ids, expected)
                self.assertTrue(any(c['outcome'] == 'pass' and c['evidence_ids']
                                    for c in result.subqueries[1].checks
                                    if c['field'] in ('HAS_FEATURE', 'SUITABLE_FOR')))

    def test_negated_or_alternative_destination_remains_unknown(self):
        for query in (
            'Đơn 299k giao tiêu chuẩn không ở nội thành Hà Nội phí ship?',
            'Đơn 299k giao tiêu chuẩn nội thành Hà Nội hay tỉnh khác phí ship?',
        ):
            with self.subTest(query=query):
                result = self.retrieve(query)
                self.assertEqual(result.outcome, 'need_clarification')
                evaluations = result.subqueries[0].policy_evaluations
                self.assertFalse(any(p['outcome'] == 'applicable' for p in evaluations))
                inner = next(p for p in evaluations if p['kind'] == 'standard_shipping_inner')
                self.assertEqual(inner['outcome'], 'need_more_context')
                self.assertIsNone(inner['context'].get('destination_zone'))
                self.assertIn('destination_zone', inner['missing_fields'])
                self.assertEqual(inner['rule']['then']['shipping_fee_vnd'], 20000)
                self.assertEqual(len(inner['rule']['when']['all']), 3)
        positive = self.retrieve('Đơn 299k giao tiêu chuẩn nội thành Hà Nội phí ship?')
        self.assertEqual(positive.outcome, 'matched')
        self.assertEqual([p['kind'] for p in positive.subqueries[0].policy_evaluations
                          if p['outcome'] == 'applicable'], ['standard_shipping_inner'])


if __name__ == '__main__':
    unittest.main()
