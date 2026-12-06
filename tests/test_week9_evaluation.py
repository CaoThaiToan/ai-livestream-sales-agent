"""Offline technical evidence only; never Quynh acceptance or paid I/O."""
import copy
import csv
import json
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.output = Path(self.tmp.name) / 'run'

    def api(self):
        from scripts import evaluate_week9 as ev
        return ev

    def prepared(self):
        ev = self.api()
        ev.main(['--output-dir', str(self.output)])
        return json.loads((self.output / 'manifest.json').read_text()), list(csv.DictReader(io.StringIO((self.output / 'results.csv').read_text())))

    def attempted(self, row, aid, verdict='pass', **extra):
        return dict(row, attempt_id=aid, attempt_started_at='2026-12-06T10:00:00+07:00',
                    recorded_at='2026-12-06T10:01:00+07:00', content_verdict=verdict,
                    actual_answer='Actual test response', reviewer='technical fixture',
                    observation_basis='technical_fixture', **extra)

    def test_offline_prepares_exclusive_unrun_snapshots_without_importing_network_or_agent(self):
        ev = self.api()
        with patch('socket.socket', side_effect=AssertionError('network forbidden')):
            manifest, rows = self.prepared()
        self.assertEqual(len(rows), 30)
        self.assertEqual(manifest['suites']['week8']['content_count'], 21)
        self.assertEqual(manifest['suites']['knowledge']['availability'], 'unavailable')
        self.assertEqual(manifest['suites']['live']['availability'], 'unavailable')
        self.assertTrue(all(not r['attempt_started_at'] and r['audio_result'] == 'not_observed' for r in rows))
        summary = json.loads((self.output / 'summary.json').read_text())
        self.assertIsNone(summary['groups'][manifest['pinned_group']]['latest']['content']['rate'])
        self.assertEqual(summary['groups'][manifest['pinned_group']]['latest']['n_not_run'], 30)
        with self.assertRaises(SystemExit):
            ev.main(['--output-dir', str(self.output)])
        code = "import sys; from scripts.evaluate_week9 import main; main(['--output-dir',sys.argv[1]]); assert not any(k in sys.modules for k in ('agent.service','llm','openai','urllib.request','aiortc'))"
        result = subprocess.run([sys.executable, '-c', code, str(self.output.parent / 'isolated')], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_summary_retains_error_retest_unknown_audio_and_exact_denominators(self):
        ev = self.api()
        manifest, rows = self.prepared()
        failed = self.attempted(rows[0], 'first', 'blocked', error='transport_error',
                                assessment_reason='delivery unknown', flow_verdict='blocked')
        retest = self.attempted(rows[0], 'retest', retest_of='first', flow_verdict='pass', actual_status='completed')
        action = self.attempted(next(r for r in rows if r['case_id'] == 'E01'), 'error-case',
                                error='literal injected LLM failure', flow_verdict='pass')
        summary = ev.summarize(manifest, rows + [failed, retest, action])
        group = summary['groups'][manifest['pinned_group']]
        self.assertEqual(group['all_attempts']['n_attempted'], 3)
        self.assertEqual(group['all_attempts']['content']['denominator'], 2)
        self.assertEqual(group['all_attempts']['content']['numerator'], 1)
        self.assertEqual(group['first']['content']['denominator'], 1)
        self.assertEqual(group['first']['content']['numerator'], 0)
        self.assertEqual(group['retests']['selected_attempt_ids'], ['retest'])
        self.assertEqual(group['latest']['n_attempted'], 2)
        self.assertEqual(group['latest']['n_not_run'], 28)
        self.assertEqual(group['latest']['audio']['not_observed'], 2)
        self.assertEqual(group['latest']['end_to_end']['scope'], 'unavailable_text_only')
        self.assertEqual(summary['legacy_observations'], 0)

    def test_validation_rejects_duplicate_ids_wrong_cases_and_invalid_assessment(self):
        ev = self.api()
        manifest, rows = self.prepared()
        attempt = self.attempted(rows[0], 'one')
        for bad in ([attempt, attempt], [dict(attempt, case_id='UNKNOWN')],
                    [dict(attempt, audio_result='full', observation_basis='')],
                    [dict(attempt, content_verdict='blocked', assessment_reason='')],
                    [dict(attempt, version_group='unknown')],
                    [dict(attempt, attempt_started_at='2026-12-06T10:00:00')],
                    [dict(attempt, retest_of='missing')]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ev.summarize(manifest, bad)

    def test_group_pinning_does_not_inherit_pass_at_old_version_and_legacy_unknown(self):
        ev = self.api()
        manifest, rows = self.prepared()
        old = copy.deepcopy(manifest['groups'][manifest['pinned_group']])
        old['code']['commit'] = 'older'
        manifest['groups']['older'] = old
        attempt = self.attempted(rows[0], 'old', version_group='older')
        legacy = dict(rows[1], actual_answer='historical report', content_verdict='pass')
        summary = ev.summarize(manifest, rows + [attempt, legacy])
        self.assertEqual(summary['groups'][manifest['pinned_group']]['latest']['n_attempted'], 0)
        self.assertEqual(summary['legacy_observations'], 1)

    def test_comparison_requires_pins_and_keeps_incomplete_unpaired(self):
        ev = self.api()
        manifest, rows = self.prepared()
        before = self.attempted(rows[0], 'before', 'fail', flow_verdict='pass')
        after = self.attempted(rows[0], 'after', 'pass', flow_verdict='pass')
        baseline = copy.deepcopy(manifest)
        baseline['variant'] = 'baseline'
        candidate = copy.deepcopy(manifest)
        candidate['variant'] = 'candidate'
        candidate['groups'][candidate['pinned_group']]['prompt_identity'] = 'changed'
        compared = ev.compare_runs(baseline, [before], candidate, [after])
        self.assertEqual(compared['attribution'], 'whole_system_before_after')
        self.assertEqual(compared['pairs'][0]['content'], 'improved')
        self.assertEqual(compared['pairs'][0]['audio'], 'incomplete')
        self.assertEqual(compared['pairs'][0]['baseline_attempt_id'], 'before')
        candidate['groups'][candidate['pinned_group']]['model'] = 'different'
        compared = ev.compare_runs(baseline, [before], candidate, [after])
        self.assertEqual(compared['pairs'][0]['comparability'], 'unmatched')

    def test_service_authorization_fails_before_output_or_dispatch(self):
        ev = self.api()
        for flags in ([], ['--allow-paid-services']):
            with self.subTest(flags=flags), self.assertRaises(SystemExit):
                ev.main(['--output-dir', str(self.output), '--execution-mode', 'services', *flags])
            self.assertFalse(self.output.exists())

    def test_legacy_import_retains_not_run_and_observation_basis_without_relabeling(self):
        ev = self.api()
        ev.main(['--output-dir', str(self.output), '--observations', str(ROOT / 'reports/week8/results.csv')])
        rows = list(csv.DictReader(io.StringIO((self.output / 'results.csv').read_text())))
        self.assertEqual(len(rows), 30)
        self.assertTrue(all(r['audio_result'] == 'not_observed' and not r['attempt_started_at'] for r in rows))
        original = list(csv.DictReader(io.StringIO((ROOT / 'reports/week8/results.csv').read_text(encoding='utf-8-sig'))))
        self.assertEqual([r['data_sha256'] for r in rows], [r['data_sha256'] for r in original])

    def test_authorized_direct_agent_failure_and_explicit_retest_preserve_original(self):
        ev = self.api()
        from types import SimpleNamespace
        env = dict(LLM_PROVIDER='gemini', GEMINI_API_KEY='fixture-key', AGENT_RETRIEVAL_MODE='json_baseline',
                   AGENT_TRACE_DIR=str(self.output.parent / 'traces'))
        flags = ['--execution-mode', 'services', '--allow-paid-services', '--sid', 'technical-fresh-sid',
                 '--case', 'P01', '--case', 'P02', '--interval', '1']
        with patch.dict(os.environ, env, clear=True), patch('openai.OpenAI') as client:
            create = client.return_value.chat.completions.create
            create.side_effect = RuntimeError('secret must not escape')
            self.assertEqual(ev.main(['--output-dir', str(self.output), *flags]), 1)
            first = list(csv.DictReader(io.StringIO((self.output / 'results.csv').read_text())))
            failed = next(r for r in first if r['case_id'] == 'P01')
            self.assertTrue(failed['attempt_started_at'])
            self.assertTrue(failed['error'])
            self.assertEqual(create.call_count, 1)
            self.assertFalse(next(r for r in first if r['case_id'] == 'P02')['attempt_started_at'])
            self.assertNotIn('secret must not escape', (self.output / 'results.csv').read_text())
            create.side_effect = None
            create.return_value = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(dict(answer='fixture', product_ids=['SP001'], status='ok'))))])
            retest = self.output.parent / 'retest'
            flags = flags[:-4]  # selected only P01, default pacing
            self.assertEqual(ev.main(['--output-dir', str(retest), *flags, '--retest-run', str(self.output), '--retest-of', failed['attempt_id']]), 0)
            rows = list(csv.DictReader(io.StringIO((retest / 'results.csv').read_text())))
            attempts = [r for r in rows if r['attempt_started_at']]
            self.assertEqual(len(attempts), 2)
            self.assertEqual(attempts[0], failed)
            self.assertEqual(attempts[1]['retest_of'], failed['attempt_id'])
            self.assertEqual(attempts[1]['audio_result'], 'not_observed')
            self.assertEqual(attempts[1]['content_verdict'], 'not_run')

    def test_actions_unknown_cases_and_missing_config_fail_before_provider(self):
        ev = self.api()
        with patch.dict(os.environ, {}, clear=True), patch('openai.OpenAI') as client:
            for case in ('E01', 'UNKNOWN', 'P01'):
                with self.assertRaises(SystemExit):
                    ev.main(['--output-dir', str(self.output), '--execution-mode', 'services', '--allow-paid-services', '--sid', 'sid', '--case', case])
                self.assertFalse(self.output.exists())
            client.assert_not_called()

    def test_technical_knowledge_and_service_errors_never_inflate_content_or_audio_success(self):
        ev = self.api()
        manifest, rows = self.prepared()
        technical = dict(manifest['cases']['week8:P01'], case_id='K9-11', role='technical', case_hash='technical-fixture-only')
        manifest['cases']['knowledge:K9-11'] = technical
        action = self.attempted(dict(rows[0], suite='knowledge', case_id='K9-11', case_hash='technical-fixture-only'), 'validator', flow_verdict='pass')
        no_answer = self.attempted(rows[0], 'outage', actual_status='error', error='provider_error')
        no_answer['actual_answer'] = ''
        summary = ev.summarize(manifest, [action, no_answer])
        latest = summary['groups'][manifest['pinned_group']]['latest']
        self.assertEqual(latest['content']['denominator'], 1)
        self.assertEqual(latest['content']['numerator'], 0)
        self.assertEqual(len(latest['behavior']), 1)
        self.assertEqual(latest['system_errors'], 1)
        self.assertEqual(latest['content']['system_or_no_answer'], 1)

    def test_manifest_snapshots_include_evaluator_and_actual_uninvoked_runtime_config(self):
        manifest, _ = self.prepared()
        self.assertIn('code/scripts/evaluate_week9.py', manifest['snapshots'])
        group = manifest['groups'][manifest['pinned_group']]
        self.assertEqual(group['runtime']['invoked'], False)
        self.assertNotIn('voice', group['runtime'])

    def test_spoken_scope_keeps_errors_unknown_audio_and_unassessed_in_denominator(self):
        ev = self.api()
        manifest, rows = self.prepared()
        manifest['groups'][manifest['pinned_group']]['speech_scope'] = 'independently_observed'
        full = self.attempted(rows[0], 'heard', flow_verdict='pass', audio_result='full', evidence_path='private/recording.wav')
        unknown = self.attempted(rows[1], 'unknown', flow_verdict='pass', actual_status='completed')
        outage = self.attempted(rows[2], 'error', 'blocked', flow_verdict='blocked', error='LLM timeout', assessment_reason='no answer')
        summary = ev.summarize(manifest, [full, unknown, outage])
        latest = summary['groups'][manifest['pinned_group']]['latest']
        self.assertEqual(latest['end_to_end']['numerator'], 1)
        self.assertEqual(latest['end_to_end']['denominator'], 3)
        self.assertEqual(latest['audio']['full'], 1)
        self.assertEqual(latest['audio']['not_observed'], 2)
        self.assertEqual(latest['content']['denominator'], 3)

    def test_imported_snapshot_tamper_fails_closed_and_original_attempt_csv_is_retained(self):
        ev = self.api()
        manifest, _ = self.prepared()
        imported = self.output.parent / 'imported'
        self.assertEqual(ev.main(['--output-dir', str(imported), '--import-run', str(self.output)]), 0)
        self.assertEqual((imported / 'snapshots/imports/original-results.csv').read_bytes(), (self.output / 'results.csv').read_bytes())
        snapshot = next(iter(manifest['snapshots']))
        (self.output / 'snapshots' / snapshot).write_text('tampered')
        with self.assertRaises(SystemExit):
            ev.main(['--output-dir', str(self.output.parent / 'tampered'), '--import-run', str(self.output)])

    def test_legacy_output_can_be_reimported_without_losing_unknown_metadata(self):
        ev = self.api()
        ev.main(['--output-dir', str(self.output), '--observations', str(ROOT / 'reports/week8/results.csv')])
        target = self.output.parent / 'roundtrip'
        self.assertEqual(ev.main(['--output-dir', str(target), '--import-run', str(self.output)]), 0)
        summary = json.loads((target / 'summary.json').read_text())
        self.assertEqual(summary['groups'][json.loads((target / 'manifest.json').read_text())['pinned_group']]['latest']['n_attempted'], 0)
