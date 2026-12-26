"""Verify launch arguments and credential handling without opening ports or models."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import call, patch

from scripts import launch_studio as launcher


class LaunchStudioTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        assets = self.root / 'data/avatars/wav2lip256_avatar1'
        collector = self.root / '.venv-collector/bin/python'
        for asset in (self.root / 'models/wav2lip.pth', assets / 'coords.pkl', collector):
            asset.parent.mkdir(parents=True, exist_ok=True)
            asset.touch()
        for name in ('full_imgs', 'face_imgs'):
            (assets / name).mkdir()
        self.enterContext(patch.multiple(launcher, ROOT=self.root, PRIVATE=self.root / '.week9-private',
                                         COLLECTOR=collector, AST=assets))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(os, 'umask'))
        self.enterContext(contextlib.chdir(self.root))
        self.stdout = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.port = self.enterContext(patch.object(launcher.socket, 'socket')).return_value.__enter__.return_value
        self.port.connect_ex.return_value = 1
        self.launch = self.enterContext(patch.object(launcher.os, 'execve'))
        self.prompt = self.enterContext(patch.object(launcher, 'secret', side_effect=['demo-gemini', 'demo-tts']))
        self.graph = self.enterContext(patch.object(launcher, 'graph_context', return_value={'AGENT_RETRIEVAL_MODE':'graph'}))

    def test_default_runs_studio_and_asks_only_for_missing_provider_keys(self):
        launcher.main([])
        self.assertEqual(self.prompt.call_args_list, [call('Gemini API key'), call('Viettel TTS token')])
        _, args, settings = self.launch.call_args.args
        self.assertEqual(settings['KOL_STUDIO'], '1')
        self.assertEqual(settings['AGENT_RETRIEVAL_MODE'], 'graph')
        self.assertEqual(settings['LLM_MODEL'], 'gemini-3.5-flash-lite')
        self.assertIn('hn-leyen', args)
        self.assertIn('wav2lip256_avatar1', args)
        self.assertIn('studio.html', self.stdout.getvalue())
        for name in ('GEMINI_API_KEY', 'VIETTEL_TTS_TOKEN', 'COMMENT_API_TOKEN'):
            self.assertTrue(settings[name])
            self.assertNotIn(settings[name], str(args) + self.stdout.getvalue())

    def test_environment_overrides_dotenv_and_token_changes_for_every_launch(self):
        (self.root / '.env').write_text('GEMINI_API_KEY=from-file\nVIETTEL_TTS_TOKEN=demo-file-tts\n'
                                        'LLM_MODEL=demo-model\nCOMMENT_API_TOKEN=ignored\n')
        os.environ.update(GEMINI_API_KEY='from-env', COMMENT_API_TOKEN='ignored')
        launcher.main(['studio'])
        first = self.launch.call_args.args[-1]['COMMENT_API_TOKEN']
        launcher.main(['studio'])
        _, args, settings = self.launch.call_args.args
        self.assertEqual(settings['GEMINI_API_KEY'], 'from-env')
        self.assertEqual(settings['VIETTEL_TTS_TOKEN'], 'demo-file-tts')
        self.assertEqual(settings['LLM_MODEL'], 'demo-model')
        self.assertIn('demo-model', args)
        self.assertNotIn(settings['COMMENT_API_TOKEN'], ('ignored', first))
        self.prompt.assert_not_called()

    def test_occupied_port_stops_before_graph_or_credential_prompt(self):
        self.port.connect_ex.return_value = 0
        with self.assertRaisesRegex(SystemExit, '8010'):
            launcher.main(['studio'])
        self.prompt.assert_not_called()
        self.graph.assert_not_called()
        self.launch.assert_not_called()

    def test_old_avatar_mode_retains_manual_authentication(self):
        os.environ['KOL_STUDIO'] = '1'
        self.prompt.side_effect = ['demo-gemini', 'demo-tts', 'manual']
        with patch('builtins.input', return_value=''):
            launcher.main(['avatar'])
        _, _, settings = self.launch.call_args.args
        self.assertEqual(settings['KOL_STUDIO'], '0')
        self.assertEqual(settings['COMMENT_API_TOKEN'], 'manual')
        self.assertIn('webrtcapi.html', self.stdout.getvalue())
