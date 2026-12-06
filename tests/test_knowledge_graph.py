"""Technical importer tests, not Quỳnh-reviewed knowledge or acceptance cases."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

FIXTURE = Path(__file__).parent / 'fixtures' / 'week9' / 'technical_fixture'


class KnowledgeGraphTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pack = self.root / 'pack'
        shutil.copytree(FIXTURE, self.pack)
        from agent.knowledge_graph import build_graph, load_graph, GraphValidationError
        self.build = build_graph
        self.load = load_graph
        self.error = GraphValidationError

    def rows(self, name):
        with (self.pack / (name + '.csv')).open(newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))

    def write_rows(self, name, rows):
        with (self.pack / (name + '.csv')).open('w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def graph(self, **kwargs):
        return self.build(self.pack, self.root / 'artifacts', **kwargs)

    def artifact(self, graph):
        return self.root / 'artifacts' / graph.graph_version

    def rehash(self, path='products.json'):
        rows = self.rows('knowledge_sources')
        raw = (self.pack / path).read_bytes()
        for row in rows:
            if row['path'] == path:
                row['raw_sha256'] = hashlib.sha256(raw).hexdigest()
                row['lf_sha256'] = hashlib.sha256(raw.decode().replace('\r\n', '\n').replace('\r', '\n').encode()).hexdigest()
                row['snapshot'] = 'sha256:' + row['raw_sha256']
        self.write_rows('knowledge_sources', rows)

    def test_implementation_exists(self):
        self.assertIsNotNone(importlib.util.find_spec('agent.knowledge_graph'))

    def test_deterministic_load_and_immutable_adjacency(self):
        graph = self.graph(profile='current_catalog')
        first = (self.artifact(graph) / 'graph.json').read_bytes()
        again = self.graph(profile='current_catalog')
        self.assertEqual(graph.graph_version, again.graph_version)
        self.assertEqual(first, (self.artifact(again) / 'graph.json').read_bytes())
        loaded = self.load(self.artifact(graph), source_root=self.pack, expected_graph_version=graph.graph_version)
        self.assertEqual(len([e for e in loaded.entities.values() if e['entity_type'] == 'Product']), 15)
        self.assertEqual(loaded.resolve_alias('  m220 '), ('SP001',))
        self.assertEqual(loaded.facts[loaded.literals['SP003']['stock'][0]]['literal_value'], 0)
        edge = next(loaded.facts[eid] for eid in loaded.outgoing['SP001'] if loaded.facts[eid]['predicate'] == 'HAS_FEATURE')
        self.assertIn(edge['fact_id'], loaded.incoming[edge['object_id']])
        with self.assertRaises(TypeError):
            loaded.entities['SP001']['label'] = 'changed'
        rule = next(f['literal_value'] for f in loaded.facts.values() if f['predicate'] == 'policy_rule')
        with self.assertRaises(TypeError):
            rule['scope']['kind'] = 'product'
        self.assertFalse(any(f['predicate'] == 'color' for f in loaded.facts.values()))

    def test_row_and_policy_condition_order_do_not_change_identity(self):
        first=self.graph()
        for name in ('knowledge_sources','entities','facts','aliases'):
            rows=self.rows(name)
            if name=='facts':
                for row in rows:
                    if row['predicate']=='policy_rule':
                        rule=json.loads(row['literal_value']); rule['when']['all'].reverse()
                        row['literal_value']=json.dumps(rule,ensure_ascii=False,sort_keys=True,separators=(',',':'))
            self.write_rows(name,list(reversed(rows)))
        self.assertEqual(self.graph().graph_version,first.graph_version)

    def test_wrong_subject_even_equal_price_is_rejected(self):
        data = json.loads((self.pack / 'products.json').read_text())
        data[1]['price_vnd'] = data[0]['price_vnd']
        (self.pack / 'products.json').write_text(json.dumps(data, ensure_ascii=False))
        self.rehash()
        rows = self.rows('facts')
        for row in rows:
            if row['subject_id'] == 'SP002' and row['predicate'] == 'price_vnd':
                row['literal_value'] = str(data[0]['price_vnd'])
            if row['subject_id'] == 'SP001' and row['predicate'] == 'price_vnd':
                row['source_selector'] = '{"kind":"product_field","product_id":"SP002","field":"price_vnd"}'
        self.write_rows('facts', rows)
        with self.assertRaises(self.error):
            self.graph()

    def test_wrong_field_and_value_are_independently_rejected(self):
        original = self.rows('facts')
        for change in ('field', 'value'):
            rows = [dict(r) for r in original]
            row = next(r for r in rows if r['subject_id'] == 'SP001' and r['predicate'] == 'price_vnd')
            if change == 'field':
                selector = json.loads(row['source_selector']); selector['field'] = 'stock'
                row['source_selector'] = json.dumps(selector)
            else:
                row['literal_value'] = '450000'
            self.write_rows('facts', rows)
            with self.subTest(change=change), self.assertRaises(self.error):
                self.graph()

    def test_rejects_bad_rows(self):
        cases = ('duplicate_entity', 'dangling', 'bad_hash', 'bool', 'negative', 'float', 'missing_source', 'duplicate_function', 'bad_target', 'bad_predicate', 'missing_selector')
        for case in cases:
            with self.subTest(case=case):
                shutil.rmtree(self.pack); shutil.copytree(FIXTURE, self.pack)
                name = 'entities' if case == 'duplicate_entity' else 'knowledge_sources' if case == 'bad_hash' else 'facts'
                rows = self.rows(name)
                price = next((r for r in rows if r.get('predicate') == 'price_vnd'), rows[0])
                if case == 'duplicate_entity': rows.append(dict(rows[0]))
                elif case == 'bad_hash': rows[0]['raw_sha256'] = '0' * 64
                elif case == 'duplicate_function':
                    r = dict(price); r['fact_id'] += '-duplicate'; rows.append(r)
                elif case == 'dangling': next(r for r in rows if r['object_id'])['object_id'] = 'MISSING'
                elif case == 'bad_target': next(r for r in rows if r['object_id'])['object_id'] = 'SP002'
                elif case == 'missing_source': price['source_id'] = ''
                elif case == 'missing_selector': price['source_selector'] = ''
                elif case == 'bad_predicate': price['predicate'] = 'color'
                else: price['literal_value'] = {'bool':'true', 'negative':'-1', 'float':'299000.0'}[case]
                self.write_rows(name, rows)
                with self.assertRaises(self.error): self.graph()

    def test_alias_ambiguity_is_explicit_and_unsupported_alias_rejected(self):
        rows = self.rows('aliases')
        # Both source names contain Chuột; preserve ambiguity rather than first match.
        for pid in ('SP001', 'SP002'):
            rows.append(dict(alias='Chuột', entity_id=pid, source_id='catalog', source_selector=json.dumps(dict(kind='product_field', product_id=pid, field='name')), notes='technical ambiguity'))
        self.write_rows('aliases', rows)
        self.assertEqual(self.graph().resolve_alias('chuột'), ('SP001', 'SP002'))
        rows[-1]['alias'] = 'Unsupported invented nickname'
        self.write_rows('aliases', rows)
        with self.assertRaises(self.error): self.graph()

    def test_each_removed_policy_condition_comparator_or_outcome_fails(self):
        original = self.rows('facts')
        for i, fact in enumerate(original):
            if fact['predicate'] != 'policy_rule': continue
            rule = json.loads(fact['literal_value'])
            for j in range(len(rule['when']['all'])):
                rows = [dict(r) for r in original]
                changed = json.loads(fact['literal_value']); changed['when']['all'].pop(j)
                rows[i]['literal_value'] = json.dumps(changed, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
                self.write_rows('facts', rows)
                with self.subTest(rule=rule['kind'], missing=j), self.assertRaises(self.error): self.graph()
        for key in ('op', 'outcome'):
            rows = [dict(r) for r in original]; row = next(r for r in rows if r['predicate'] == 'policy_rule')
            rule = json.loads(row['literal_value'])
            if key == 'op': rule['when']['all'][0]['op'] = 'lt'
            else: rule['then']['shipping_fee_vnd'] = 10
            row['literal_value'] = json.dumps(rule, sort_keys=True, separators=(',', ':'))
            self.write_rows('facts', rows)
            with self.assertRaises(self.error): self.graph()

    def test_structured_source_itself_must_contain_complete_typed_policy(self):
        data = json.loads((self.pack / 'policies.json').read_text())
        data[0]['rule']['when']['all'].pop()
        (self.pack / 'policies.json').write_text(json.dumps(data))
        self.rehash('policies.json')
        with self.assertRaises(self.error): self.graph()

    def test_policy_three_valued_logic(self):
        from agent.policy_rules import evaluate_rule
        graph = self.graph()
        rule = next(f['literal_value'] for f in graph.facts.values() if f['predicate'] == 'policy_rule' and f['literal_value']['kind'] == 'manufacturer_return')
        self.assertEqual(evaluate_rule(rule, {'days_since_receipt': 3}), 'need_more_context')
        self.assertEqual(evaluate_rule(rule, {'days_since_receipt': 3, 'has_excluded_damage': True}), 'inapplicable')
        context = {'days_since_receipt': 7, 'manufacturer_fault': True, 'box_present': True, 'accessories_complete': True, 'manual_present': True, 'gift_state': 'not_supplied', 'has_excluded_damage': False}
        self.assertEqual(evaluate_rule(rule, context), 'applicable')
        context['manufacturer_fault'] = 1
        with self.assertRaises(ValueError): evaluate_rule(rule, context)

    def test_explicit_lf_transport_preserves_declared_hashes(self):
        path = self.pack / 'products.json'; path.write_bytes(path.read_bytes().replace(b'\n', b'\r\n'))
        with self.assertRaises(self.error): self.graph()
        graph = self.graph(transport_mode='lf_equivalent')
        source = graph.sources['catalog']
        observation = graph.manifest['source_observations']['catalog']
        self.assertNotEqual(source['raw_sha256'], observation['observed_raw_sha256'])
        self.assertTrue(observation['raw_mismatch'])
        self.assertEqual(graph.graph_version, self.build(FIXTURE, self.root/'other').graph_version)

    def test_load_rejects_corruption_staleness_incomplete_and_indexes(self):
        graph = self.graph(); directory = self.artifact(graph)
        with self.assertRaises(self.error): self.load(directory, source_root=self.pack, expected_graph_version='0'*64)
        with self.assertRaises(self.error): self.load(directory, source_root=self.pack, expected_source_hashes={'catalog': {'raw_sha256':'0'*64, 'lf_sha256':'0'*64}})
        original = (directory/'graph.json').read_bytes()
        (directory/'graph.json').write_bytes(original + b' ')
        with self.assertRaises(self.error): self.load(directory, source_root=self.pack)
        (directory/'graph.json').write_bytes(original)
        (self.pack/'products.json').write_bytes(b'[]')
        with self.assertRaises(self.error): self.load(directory, source_root=self.pack)
        shutil.copyfile(FIXTURE/'products.json', self.pack/'products.json')
        payload = json.loads(original); payload['indexes']['outgoing']['SP001'] = []
        altered = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
        version = hashlib.sha256(altered).hexdigest(); forged = directory.parent/version; shutil.copytree(directory, forged)
        manifest = json.loads((forged/'manifest.json').read_text()); manifest['graph_version'] = version
        (forged/'manifest.json').write_text(json.dumps(manifest)); (forged/'graph.json').write_bytes(altered)
        with self.assertRaises(self.error): self.load(forged, source_root=self.pack)
        (directory/'manifest.json').unlink()
        with self.assertRaises(self.error): self.load(directory, source_root=self.pack)

    def test_rejects_path_escape_schema_damage_duplicate_headers_and_incomplete_catalog(self):
        original = self.rows('knowledge_sources')
        for path in ('../outside.json', '/etc/passwd'):
            rows = [dict(r) for r in original]; rows[0]['path'] = path; self.write_rows('knowledge_sources', rows)
            with self.assertRaises(self.error): self.graph()
        self.write_rows('knowledge_sources', original)
        rows = self.rows('facts'); self.write_rows('facts', [r for r in rows if not (r['subject_id']=='SP001' and r['predicate']=='stock')])
        self.graph()  # generic omission stays missing
        with self.assertRaises(self.error): self.graph(profile='current_catalog')
        with (self.pack/'entities.csv').open('a') as f: f.write('bad,row\n')
        with self.assertRaises(self.error): self.graph()


    def test_wrong_field_rejected_even_when_value_matches(self):
        data = json.loads((self.pack/'products.json').read_text())
        data[0]['stock'] = 299000
        (self.pack/'products.json').write_text(json.dumps(data)); self.rehash()
        rows = self.rows('facts')
        for row in rows:
            if row['subject_id']=='SP001' and row['predicate']=='stock': row['literal_value']='299000'
            if row['subject_id']=='SP001' and row['predicate']=='price_vnd':
                row['source_selector']='{"kind":"product_field","product_id":"SP001","field":"stock"}'
        self.write_rows('facts',rows)
        with self.assertRaises(self.error): self.graph()

    def test_negative_and_boolean_source_integers_rejected(self):
        original = (self.pack/'products.json').read_text()
        for field in ('price_vnd','stock','warranty_months'):
            for value in (-1, True, 1.0):
                data = json.loads(original); data[0][field] = value
                (self.pack/'products.json').write_text(json.dumps(data)); self.rehash()
                with self.subTest(field=field,value=value), self.assertRaises(self.error): self.graph()

    def test_csv_extra_columns_duplicate_headers_invalid_utf8_and_json(self):
        original=(self.pack/'entities.csv').read_bytes()
        header, rest=original.split(b'\n',1)
        for bad in (header+b',entity_id\n'+rest, header+b',unexpected\n'+rest, original+b'\xff', original+b'\n'):
            (self.pack/'entities.csv').write_bytes(bad)
            with self.subTest(bad=bad[-10:]), self.assertRaises(self.error): self.graph()
        (self.pack/'entities.csv').write_bytes(original)
        rows=self.rows('facts'); rows[0]['source_selector']='{"kind":'
        self.write_rows('facts',rows)
        with self.assertRaises(self.error): self.graph()

    def test_symlink_source_escape_rejected(self):
        outside=self.root/'external.json'; outside.write_bytes((self.pack/'products.json').read_bytes())
        (self.pack/'products.json').unlink(); (self.pack/'products.json').symlink_to(outside)
        with self.assertRaises(self.error): self.graph()

    def test_manifest_tampering_and_unsupported_versions_rejected(self):
        graph=self.graph(); directory=self.artifact(graph)
        manifest=json.loads((directory/'manifest.json').read_text())
        for key in ('built_at','source_observations'):
            altered=dict(manifest); altered.pop(key)
            (directory/'manifest.json').write_text(json.dumps(altered))
            with self.subTest(key=key), self.assertRaises(self.error): self.load(directory,source_root=self.pack)
        (directory/'manifest.json').write_text(json.dumps(manifest))
        for key in ('schema_version','build_version','normalization_version','policy_version'):
            payload=json.loads((directory/'graph.json').read_text()); payload[key]='unsupported-v999'
            raw=json.dumps(payload,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
            version=hashlib.sha256(raw).hexdigest(); target=directory.parent/version; shutil.copytree(directory,target)
            changed=dict(manifest); changed['graph_version']=version
            (target/'graph.json').write_bytes(raw); (target/'manifest.json').write_text(json.dumps(changed))
            with self.subTest(version=key), self.assertRaises(self.error): self.load(target,source_root=self.pack)

    def test_load_requires_string_object_ids_in_rehashed_artifacts(self):
        graph = self.graph()
        directory = self.artifact(graph)
        original = json.loads((directory / 'graph.json').read_text())
        manifest = json.loads((directory / 'manifest.json').read_text())
        for predicate in ('name', 'policy_rule', 'HAS_FEATURE'):
            for invalid in (False, None, 0, 1):
                with self.subTest(predicate=predicate, invalid=invalid):
                    payload = json.loads(json.dumps(original))
                    fact = next(f for f in payload['facts'] if f['predicate'] == predicate)
                    fact['object_id'] = invalid
                    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()
                    version = hashlib.sha256(raw).hexdigest()
                    target = directory.parent / version
                    shutil.copytree(directory, target)
                    (target / 'graph.json').write_bytes(raw)
                    (target / 'manifest.json').write_text(json.dumps(dict(manifest, graph_version=version)))
                    with self.assertRaises(self.error):
                        self.load(target, source_root=self.pack)
        loaded = self.load(directory, source_root=self.pack)
        self.assertEqual(loaded.facts[loaded.literals['SP001']['name'][0]]['object_id'], '')
        self.assertTrue(any(f['object_id'] for f in loaded.facts.values()))


    def test_expected_source_hashes_and_current_load_observations(self):
        graph=self.graph()
        expected={sid:{key:row[key] for key in ('raw_sha256','lf_sha256')} for sid,row in graph.sources.items()}
        loaded=self.load(self.artifact(graph),source_root=self.pack,expected_source_hashes=expected)
        self.assertEqual(loaded.graph_version,graph.graph_version)
        expected['catalog']['raw_sha256']='0'*64
        with self.assertRaises(self.error): self.load(self.artifact(graph),source_root=self.pack,expected_source_hashes=expected)
        path=self.pack/'products.json'; path.write_bytes(path.read_bytes().replace(b'\n',b'\r\n'))
        loaded=self.load(self.artifact(graph),source_root=self.pack,transport_mode='lf_equivalent')
        self.assertTrue(loaded.manifest['load_source_observations']['catalog']['raw_mismatch'])

    def test_pack_kind_is_never_human_review_proof(self):
        pack=json.loads((self.pack/'pack.json').read_text()); pack['pack_kind']='reviewed_handoff'
        (self.pack/'pack.json').write_text(json.dumps(pack))
        graph=self.graph()
        self.assertEqual(graph.manifest['review_status'],'provenance_validated_human_review_unverified')
        self.assertEqual(graph.sources['catalog']['review_status'],'pending')

    def test_cli_build_load_and_failure_exit(self):
        import subprocess
        import sys
        script=Path(__file__).resolve().parents[1]/'scripts/build_week9_graph.py'
        args=[sys.executable,str(script),'--pack',str(self.pack),'--artifact-root',str(self.root/'cli'),'--profile','current_catalog']
        run=subprocess.run(args,capture_output=True,text=True,cwd=self.root)
        self.assertEqual(run.returncode,0,run.stderr)
        result=json.loads(run.stdout)
        graph=self.load(Path(result['artifact_dir']),source_root=self.pack)
        self.assertEqual(graph.graph_version,result['graph_version'])
        (self.pack/'products.json').write_bytes(b'[]')
        run=subprocess.run(args,capture_output=True,text=True,cwd=self.root)
        self.assertEqual(run.returncode,2)
        self.assertIn('source hash mismatch',run.stderr)


if __name__ == '__main__':
    unittest.main()
