"""Execute the real operator script against a dependency-free DOM/network harness."""
from html.parser import HTMLParser
from urllib.parse import urlencode
import pathlib
import shutil
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('node'), 'Node.js is required for operator UI behavior tests')
class CommentUITests(unittest.TestCase):
    def test_operator_browser_behaviors(self):
        result = subprocess.run(['node', str(ROOT / 'tests/comment_ui_test.js')],
                                cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CommentUIFormSafetyTests(unittest.TestCase):
    def test_native_connection_form_does_not_submit_password_without_javascript(self):
        class ConnectionForm(HTMLParser):
            def __init__(self):
                super().__init__()
                self.in_connection = False
                self.controls = []

            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'form':
                    self.in_connection = attrs.get('id') == 'connection-form'
                if self.in_connection and tag == 'input':
                    self.controls.append(attrs)

            def handle_endtag(self, tag):
                if tag == 'form':
                    self.in_connection = False

        form = ConnectionForm()
        form.feed((ROOT / 'web/comments.html').read_text())
        values = {'sessionid': 'sid-A', 'token': 'secret-test-password'}
        native_fields = {control['name']: values.get(control.get('id'), '')
                         for control in form.controls
                         if control.get('name') and 'disabled' not in control}
        self.assertIn('token', {control.get('id') for control in form.controls})
        self.assertNotIn('secret-test-password', urlencode(native_fields))
