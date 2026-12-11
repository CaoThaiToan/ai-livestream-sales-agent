"""Locked delivered definitions; fake provider I/O is not acceptance grading."""
import copy
import csv
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts import evaluate_week9 as ev
from scripts.week9_records import identity

ROOT = Path(__file__).resolve().parents[1]


class LockedSuiteTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.suites = self.root / 'suites'
        shutil.copytree(ROOT / 'tests/week9', self.suites)
        self.addCleanup(patch.stopall)
        patch.object(ev, 'SUITE_DIR', self.suites, create=True).start()

    def run_eval(self, name='run', *flags):
        output = self.root / name
        result = ev.main(['--output-dir', str(output), *flags])
        manifest = json.loads((output / 'manifest.json').read_text())
        rows = list(csv.DictReader(io.StringIO((output / 'results.csv').read_text())))
        summary = json.loads((output / 'summary.json').read_text())
        return output, result, manifest, rows, summary

    def test_offline_preserves_50_definitions_all_rubric_fields_and_pack_bytes(self):
        with patch('socket.socket', side_effect=AssertionError('network forbidden')):
            output, result, manifest, rows, summary = self.run_eval()
        self.assertEqual(result, 0)
        self.assertEqual(len(rows), 50)
        self.assertEqual({s: (v['case_count'], v['content_count']) for s, v in manifest['suites'].items()},
                         {'week8': (30, 21), 'knowledge': (12, 10), 'live': (8, 0)})
        for suite, filename in [('knowledge', 'knowledge_cases.csv'), ('live', 'live_cases.csv')]:
            raw = (self.suites / filename).read_bytes()
            self.assertEqual((output / 'snapshots/suites' / (suite + '.csv')).read_bytes(), raw)
            for original in csv.DictReader(io.StringIO(raw.decode())):
                case = manifest['cases'][suite + ':' + original['case_id']]
                self.assertEqual(case['original_row'], original)
                self.assertEqual(case['case_hash'], identity(original))
                for field, value in original.items():
                    self.assertEqual(case[field], value)
                prepared = next(r for r in rows if r['suite'] == suite and r['case_id'] == original['case_id'])
                for field in ('required_evidence_ids', 'required_relation_or_rule', 'forbidden_claims', 'source_version', 'expected_canonical'):
                    if field in original:
                        self.assertEqual(prepared[field], original[field])
        for source in (ROOT / 'data/week9').iterdir():
            self.assertEqual((output / 'snapshots/definition_pack' / source.name).read_bytes(), source.read_bytes())
        settings = manifest['groups'][manifest['pinned_group']]
        self.assertIsNone(settings['graph_identity'])
        self.assertFalse(settings['runtime']['invoked'])
        self.assertEqual(manifest['review_provenance'], 'not_reviewed')
        self.assertTrue(all(not r['attempt_id'] and not r['attempt_started_at'] and not r['actual_answer'] and
                            r['content_verdict'] == 'not_run' and r['audio_result'] == 'not_observed' for r in rows))
        latest = summary['groups'][manifest['pinned_group']]['latest']
        self.assertEqual((latest['n_planned'], latest['n_attempted'], latest['n_not_run']), (50, 0, 50))
        self.assertEqual(latest['content']['cohort'], 'combined_content')
        self.assertEqual(latest['content']['n_planned'], 31)
        self.assertIsNone(latest['content']['rate'])
        self.assertEqual(latest['by_suite']['week8']['content']['n_planned'], 21)
        self.assertEqual(latest['by_suite']['knowledge']['content']['n_planned'], 10)
        self.assertEqual(latest['by_suite']['live']['content']['n_planned'], 0)
        self.assertEqual(latest['audio']['not_observed'], 0)

    def test_offline_subprocess_does_not_import_runtime_or_read_environment(self):
        code = """import os, sys
from scripts.evaluate_week9 import main
os.getenv = lambda *a, **k: (_ for _ in ()).throw(AssertionError('environment forbidden'))
main(['--output-dir', sys.argv[1]])
assert not any(k in sys.modules for k in ('agent.service','llm','openai','urllib.request','aiortc'))
"""
        result = subprocess.run([sys.executable, '-c', code, str(self.root / 'isolated')], cwd=ROOT,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_missing_optional_suites_preserves_historical_30_case_contract(self):
        for path in self.suites.iterdir():
            path.unlink()
        _, _, manifest, rows, _ = self.run_eval()
        self.assertEqual(len(rows), 30)
        self.assertEqual(manifest['suites']['knowledge']['availability'], 'unavailable')

    def test_malformed_present_suites_fail_closed_before_output_or_service(self):
        for suite in ('knowledge', 'live'):
            path = self.suites / (suite + '_cases.csv')
            original = path.read_text()
            records = list(csv.reader(io.StringIO(original)))
            changes = [records[1:], [records[0] + [records[0][0]], *records[1:]],
                       [records[0][:-1], *[r[:-1] for r in records[1:]]],
                       [records[0], records[1], records[1], *records[3:]], records[:-1],
                       records + [records[1]], [records[0], records[1][:-1], *records[2:]]]
            for index, changed in enumerate(changes):
                stream = io.StringIO(newline='')
                csv.writer(stream).writerows(changed)
                path.write_text(stream.getvalue())
                with self.subTest(suite=suite, index=index), self.assertRaisesRegex(SystemExit, '1'):
                    ev.main(['--output-dir', str(self.root / 'invalid')])
                self.assertFalse((self.root / 'invalid').exists())
            path.write_text(original)

    def test_invalid_knowledge_status_product_evidence_source_and_required_rubric(self):
        path = self.suites / 'knowledge_cases.csv'
        records = list(csv.DictReader(io.StringIO(path.read_text())))
        for field, value in [('case_id', 'K9-99'), ('expected_status', 'technical_validation'),
                             ('expected_product_ids', 'SP999'), ('required_evidence_ids', 'missing:fact'),
                             ('source_version', 'unknown-pack'), ('required_facts', ''),
                             ('required_relation_or_rule', ''), ('forbidden_claims', ''), ('notes', '')]:
            changed = copy.deepcopy(records)
            changed[0][field] = value
            with path.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(changed)
            with self.subTest(field=field), self.assertRaises(SystemExit):
                ev.main(['--output-dir', str(self.root / 'invalid')])
            self.assertFalse((self.root / 'invalid').exists())

    def test_ambiguous_or_repeated_bare_and_qualified_selection_rejects_before_provider(self):
        from scripts.week9_case_suites import content_keys
        cases = {'week8:P01': {'role': 'content'}, 'knowledge:P01': {'role': 'content'}}
        with self.assertRaises(ValueError):
            content_keys(['P01'], cases)
        with self.assertRaises(ValueError):
            content_keys(['P01', 'week8:P01'], {'week8:P01': {'role': 'content'}})
        self.assertEqual(content_keys(['knowledge:P01'], cases), ['knowledge:P01'])

    def test_invalid_live_scope_and_technical_status_fail_closed(self):
        for suite, index, field, value in [('knowledge', 10, 'expected_status', 'ok'),
                                           ('live', 0, 'group', 'consultation'),
                                           ('live', 0, 'input_mode', 'offline'),
                                           ('live', 0, 'platform', 'facebook'),
                                           ('live', 0, 'expected_canonical', '')]:
            path = self.suites / (suite + '_cases.csv')
            raw = path.read_text()
            records = list(csv.DictReader(io.StringIO(raw)))
            records[index][field] = value
            with path.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
            with self.subTest(field=field), self.assertRaises(SystemExit):
                ev.main(['--output-dir', str(self.root / 'invalid')])
            path.write_text(raw)

    def test_technical_live_and_unqualified_knowledge_never_reach_provider_config(self):
        invalid = ['F01', 'E01', 'knowledge:K9-11', 'knowledge:K9-12', 'K9-01', 'unknown:P01',
                   *['live:L9-%02d' % n for n in range(1, 9)]]
        for case in invalid:
            with self.subTest(case=case), patch('agent.service._provider_config', side_effect=AssertionError('provider forbidden')):
                with self.assertRaises(SystemExit):
                    ev.main(['--output-dir', str(self.root / 'invalid'), '--execution-mode', 'services',
                             '--allow-paid-services', '--sid', 'fixture', '--case', case])
                self.assertFalse((self.root / 'invalid').exists())

    def test_content_metrics_keep_core21_knowledge10_and_all_noncontent_outside(self):
        _, _, manifest, rows, _ = self.run_eval()
        attempts = [dict(row, attempt_id=str(n), attempt_started_at='2026-12-12T10:00:00+07:00',
                         recorded_at='2026-12-12T10:01:00+07:00', reviewer='fixture', observation_basis='fixture',
                         actual_answer='fixture', content_verdict='pass', flow_verdict='pass') for n, row in enumerate(rows)]
        knowledge = next(row for row in attempts if row['case_id'] == 'K9-01')
        knowledge.update(content_verdict='fail', actual_answer='', actual_status='error', error='fixture_error')
        retest = dict(knowledge, attempt_id='retest', retest_of=knowledge['attempt_id'],
                      attempt_started_at='2026-12-12T10:02:00+07:00', recorded_at='2026-12-12T10:03:00+07:00',
                      content_verdict='pass', actual_answer='fixture', actual_status='ok', error='')
        summary = ev.summarize(manifest, rows + attempts + [retest])['groups'][manifest['pinned_group']]
        self.assertEqual(summary['first']['content']['denominator'], 31)
        self.assertEqual(summary['first']['content']['numerator'], 30)
        self.assertEqual(summary['all_attempts']['content']['denominator'], 32)
        self.assertEqual(summary['latest']['content']['numerator'], 31)
        self.assertEqual(summary['latest']['by_suite']['week8']['content']['denominator'], 21)
        self.assertEqual(summary['latest']['by_suite']['knowledge']['content']['denominator'], 10)
        self.assertEqual(summary['latest']['by_suite']['live']['content']['denominator'], 0)
        self.assertEqual(summary['latest']['content_verdicts']['pass'], 31)
        self.assertEqual(summary['latest']['by_suite']['live']['content_verdicts']['pass'], 0)
        self.assertEqual(summary['retests']['selected_attempt_ids'], ['retest'])

    def test_qualified_knowledge_fake_io_execution_import_and_retest_preserve_history(self):
        env = {'LLM_PROVIDER': 'gemini', 'GEMINI_API_KEY': 'test-only-key',
               'AGENT_RETRIEVAL_MODE': 'json_baseline', 'AGENT_TRACE_DIR': str(self.root / 'traces')}
        flags = ['--execution-mode', 'services', '--allow-paid-services', '--sid', 'fixture', '--case', 'knowledge:K9-01']
        payload = {'answer': 'M220 giá 299000 đồng, bảo hành 12 tháng.', 'product_ids': ['SP001'], 'status': 'ok'}
        with patch.dict(os.environ, env, clear=True), patch('openai.OpenAI') as client:
            client.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps(payload)
            output, result, manifest, rows, _ = self.run_eval('first', *flags)
            self.assertEqual(result, 0)
            attempted = [row for row in rows if row['attempt_started_at']]
            self.assertEqual([(r['suite'], r['case_id']) for r in attempted], [('knowledge', 'K9-01')])
            self.assertEqual(attempted[0]['actual_answer'], payload['answer'])
            self.assertEqual(attempted[0]['content_verdict'], 'not_run')
            receipt = json.loads((output / attempted[0]['trace_reference']).read_text())
            self.assertEqual(receipt['trace']['request_id'], attempted[0]['request_id'])
            self.assertEqual(receipt['trace']['persistence']['status'], 'written')
            imported, _, imported_manifest, imported_rows, _ = self.run_eval('imported', '--import-run', str(output))
            self.assertEqual(imported_rows, rows)
            self.assertEqual(imported_manifest['cases'], manifest['cases'])
            self.assertEqual((imported / 'snapshots/imports/original-results.csv').read_bytes(), (output / 'results.csv').read_bytes())
            _, result, retest_manifest, retest_rows, _ = self.run_eval('retest', *flags, '--retest-run', str(output),
                                                                     '--retest-of', attempted[0]['attempt_id'])
            self.assertEqual(result, 0)
            self.assertEqual(retest_manifest['cases'], manifest['cases'])
            self.assertEqual(retest_rows[:50], rows)
            repeated = [row for row in retest_rows if row['retest_of']]
            self.assertEqual(len(repeated), 1)
            self.assertEqual(repeated[0]['suite'], 'knowledge')
            self.assertEqual(repeated[0]['case_hash'], attempted[0]['case_hash'])

    def test_import_rejects_changed_rubric_and_snapshot_tamper(self):
        output, _, manifest, rows, _ = self.run_eval()
        compared = ev.compare_runs(manifest, rows, manifest, rows)
        self.assertEqual(compared['coverage']['n_planned'], 50)
        self.assertEqual(compared['counts']['content'], {'incomplete': 31})
        self.assertEqual(compared['coverage']['incomplete']['content'], 31)
        self.assertEqual(len(compared['pairs']), 50)
        for pair in compared['pairs']:
            if manifest['cases'][pair['case']]['role'] != 'content':
                self.assertIsNone(pair['content'])
        path = self.suites / 'knowledge_cases.csv'
        path.write_text(path.read_text().replace('Khoá từ mục 7.1; khớp SP001', 'Reviewed rubric revision'))
        with self.assertRaises(SystemExit):
            ev.main(['--output-dir', str(self.root / 'changed'), '--import-run', str(output)])
        self.assertFalse((self.root / 'changed').exists())
        path.write_bytes((output / 'snapshots/suites/knowledge.csv').read_bytes())
        (output / 'snapshots/suites/knowledge.csv').write_text('tamper')
        with self.assertRaises(SystemExit):
            ev.main(['--output-dir', str(self.root / 'tamper'), '--import-run', str(output)])

    def test_comparison_rejects_changed_definition_pack_even_with_unchanged_rubric(self):
        _, _, manifest, rows, _ = self.run_eval()
        candidate = copy.deepcopy(manifest)
        candidate['groups'][candidate['pinned_group']]['definition_pack_hashes']['definition_pack/policies.json'] = '0' * 64
        before = dict(rows[0], attempt_id='before', attempt_started_at='2026-12-12T10:00:00+07:00',
                      recorded_at='2026-12-12T10:01:00+07:00', actual_answer='fixture',
                      reviewer='fixture', observation_basis='fixture', content_verdict='pass')
        after = dict(before, attempt_id='after')
        compared = ev.compare_runs(manifest, [before], candidate, [after])
        pair = next(p for p in compared['pairs'] if p['case'] == 'week8:P01')
        self.assertEqual(pair['comparability'], 'unmatched')
        self.assertIn('definition_pack_hashes', pair['reasons'])
        self.assertEqual(pair['content'], 'incomplete')

    def test_comparison_ignores_reviewed_noncontent_labels_in_both_directions(self):
        _, _, manifest, rows, _ = self.run_eval()
        for before_verdict, after_verdict, expected in [('fail', 'pass', 'improved'), ('pass', 'fail', 'regressed')]:
            before = [dict(row, attempt_id='before-' + str(n), attempt_started_at='2026-12-12T10:00:00+07:00',
                           recorded_at='2026-12-12T10:01:00+07:00', reviewer='fixture', observation_basis='fixture',
                           actual_answer='fixture', content_verdict=before_verdict,
                           flow_verdict=before_verdict, retrieval_verdict=before_verdict) for n, row in enumerate(rows)]
            after = [dict(row, attempt_id='after-' + str(n), content_verdict=after_verdict,
                          flow_verdict=after_verdict, retrieval_verdict=after_verdict) for n, row in enumerate(before)]
            compared = ev.compare_runs(manifest, before, manifest, after)
            with self.subTest(expected=expected):
                self.assertEqual(len(compared['pairs']), 50)
                self.assertEqual(compared['coverage']['n_both_attempted'], 50)
                self.assertEqual(compared['counts']['content'], {expected: 31})
                self.assertEqual(compared['coverage']['incomplete']['content'], 0)
                self.assertEqual(compared['counts']['flow'], {expected: 50})
                self.assertEqual(compared['counts']['retrieval'], {expected: 50})
                self.assertEqual(compared['counts']['audio'], {'incomplete': 50})
                for pair in compared['pairs']:
                    if manifest['cases'][pair['case']]['role'] != 'content':
                        self.assertIsNone(pair['content'])

    def test_week8_invalid_gold_status_fails_before_output_or_provider(self):
        originals = list(csv.DictReader(io.StringIO((ROOT / 'tests/week8/acceptance_cases.csv').read_text())))
        path = self.root / 'week8.csv'
        changes = [('P01', 'unknown_invalid_status'), ('P01', 'accepted'), ('A01', 'ok / success')]
        changes += [(row['case_id'], 'ok') for row in originals if row['case_id'][0] in 'FE']
        changes += [('F01', 'accepted'), ('E02', 'tts_error'), ('E03', 'failed')]
        for index, (case_id, invalid_status) in enumerate(changes):
            changed = copy.deepcopy(originals)
            next(row for row in changed if row['case_id'] == case_id)['expected_status'] = invalid_status
            with path.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(changed[0]))
                writer.writeheader()
                writer.writerows(changed)
            for execution_mode in ('offline', 'services'):
                output = self.root / f'invalid-{index}-{execution_mode}'
                with self.subTest(case_id=case_id, status=invalid_status, mode=execution_mode), \
                        patch.dict(os.environ, {'AGENT_RETRIEVAL_MODE': 'json_baseline'}, clear=True), \
                        patch('agent.service._provider_config', return_value=()) as provider:
                    with self.assertRaises(SystemExit):
                        ev.main(['--output-dir', str(output), '--cases', str(path),
                                 '--execution-mode', execution_mode, '--allow-paid-services', '--sid', 'fixture', '--case', 'P01'])
                    self.assertFalse(output.exists())
                    provider.assert_not_called()

    def test_week8_authored_and_agent_gold_statuses_survive_without_rewriting(self):
        _, cases, snapshots = ev._suites(ROOT / 'tests/week8/acceptance_cases.csv')
        raw = (ROOT / 'tests/week8/acceptance_cases.csv').read_bytes()
        self.assertEqual(snapshots['suites/week8.csv'], raw)
        for original in csv.DictReader(io.StringIO(raw.decode())):
            case = cases['week8:' + original['case_id']]
            self.assertEqual(case['case_hash'], identity(original))
            self.assertEqual(case['expected_status'], original['expected_status'])
        originals = list(csv.DictReader(io.StringIO(raw.decode())))
        path = self.root / 'week8.csv'
        for status in ('ok', 'no_data', 'need_clarification', 'error', 'ok / no_data'):
            changed = copy.deepcopy(originals)
            changed[0]['expected_status'] = status
            with path.open('w', newline='') as handle:
                writer = csv.DictWriter(handle, fieldnames=list(changed[0]))
                writer.writeheader()
                writer.writerows(changed)
            _, adapted, _ = ev._suites(path)
            self.assertEqual(adapted['week8:P01']['expected_status'], status)
