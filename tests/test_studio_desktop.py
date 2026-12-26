"""Desktop launcher tests without a display, model or service provider."""
import os
import unittest
from unittest.mock import MagicMock, patch

from scripts import studio_desktop as desktop


class StudioDesktopTests(unittest.TestCase):
    def test_only_missing_fields_prompted_and_cancel_does_not_start(self):
        settings = dict(GEMINI_API_KEY='configured', VIETTEL_TTS_TOKEN='')
        with (patch.object(desktop, 'studio_configuration', return_value=settings),
              patch.object(desktop.subprocess, 'run') as form):
            form.return_value.returncode = 1
            self.assertIsNone(desktop.credentials())
            form.return_value.returncode = 0
            form.return_value.stdout = 'local-test\n'
            self.assertEqual(desktop.credentials(), {'VIETTEL_TTS_TOKEN': 'local-test'})
            args = form.call_args.args[0]
            self.assertEqual([s for s in args if s.startswith('--add-password')],
                             ['--add-password=Viettel TTS token'])
            self.assertNotIn('configured', str(args))
            settings['VIETTEL_TTS_TOKEN'] = 'configured'
            self.assertEqual(desktop.credentials(), {})
            self.assertEqual(form.call_count, 2)

    def test_window_owns_server_and_receives_no_provider_keys(self):
        server, progress, browser = MagicMock(), MagicMock(), MagicMock()
        server.poll.return_value = progress.poll.return_value = None
        browser.__enter__.return_value = browser
        browser.poll.return_value = browser.returncode = 0
        with (patch.dict(os.environ, {'GEMINI_API_KEY': 'local-test'}, clear=True),
              patch.object(desktop, 'listening', return_value=True),
              patch.object(desktop.subprocess, 'Popen', side_effect=[server, progress, browser]) as start):
            desktop.run_window({'VIETTEL_TTS_TOKEN': 'offline'})
        launch, _, window = start.call_args_list
        self.assertEqual(launch.kwargs['env']['KOL_STUDIO_NO_BROWSER'], '1')
        self.assertEqual(launch.kwargs['env']['VIETTEL_TTS_TOKEN'], 'offline')
        self.assertIn('--app=' + desktop.BASE + '/studio.html', window.args[0])
        self.assertFalse(set(desktop.FIELDS).intersection(window.kwargs['env']))
        progress.terminate.assert_called_once()
        server.terminate.assert_called_once()
        server.wait.assert_called_once()

    def test_cancelling_progress_stops_server_without_opening_browser(self):
        server, progress = MagicMock(), MagicMock()
        server.poll.return_value = None
        progress.poll.return_value = 1
        with (patch.object(desktop, 'listening', return_value=False),
              patch.object(desktop.subprocess, 'Popen', side_effect=[server, progress]) as start):
            desktop.run_window({})
        self.assertEqual(start.call_count, 2)
        server.terminate.assert_called_once()
