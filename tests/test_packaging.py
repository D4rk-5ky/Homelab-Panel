"""Regressions for external paths, frozen worker dispatch and moved shell helpers."""
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared_modules import runtime, control_helpers, mqtt


class PackagingTests(unittest.TestCase):
    def test_source_paths_ignore_frozen_environment(self):
        """Existing Python callers still resolve their own project directory."""
        with patch.dict(os.environ, {'HOMELAB_ROOT': '/unused'}):
            self.assertEqual(runtime.project_root(ROOT / 'homelab-panel/app.py'), ROOT)
            self.assertEqual(runtime.resource_root(ROOT / 'homelab-panel/app.py'), ROOT)

    def test_frozen_resources_and_writable_root_are_separate(self):
        """Config/state stay external while assets stay in the unpacked bundle."""
        with patch.object(sys, 'frozen', True, create=True), \
             patch.object(sys, '_MEIPASS', '/tmp/bundle', create=True), \
             patch.dict(os.environ, {'HOMELAB_ROOT': '/opt/homelab'}):
            self.assertEqual(runtime.project_root('app.py'), Path('/opt/homelab'))
            self.assertEqual(runtime.resource_root('app.py'), Path('/tmp/bundle'))

    def test_frozen_publish_dispatch_and_secret_stdin(self):
        """Use the same executable worker and preserve timeout/private stdin."""
        with patch.object(sys, 'frozen', True, create=True), \
             patch.object(mqtt.subprocess, 'run', return_value=Mock(returncode=0, stdout='[true,"sent"]')) as run:
            self.assertEqual(mqtt.publish_message({'host': 'localhost', 'pass': 'test-only'},
                'test/topic', 'payload', qos=1, retain=False, timeout=3), (True, 'sent'))
        argv, = run.call_args.args
        self.assertEqual(argv, [sys.executable, 'mqtt', '--request-stdin'])
        self.assertNotIn('test-only', ' '.join(argv))
        self.assertEqual(run.call_args.kwargs['timeout'], 3)

    def test_moved_helpers_preserve_history_and_json(self):
        """Retain corruption fallback, limits, classification and exact Unicode."""
        with tempfile.TemporaryDirectory() as directory:
            history = Path(directory) / 'history.json'
            lock = Path(directory) / 'history.lock'
            history.write_text('broken')
            for command, result in [('shutdown', 'success'), ('backup', 'failure'), ('update', 'success')]:
                control_helpers.append_history(str(history), str(lock), '2', command, result, 'æ\n message ', 'test-time')
            events = json.loads(history.read_text())
            self.assertEqual([x['category'] for x in events], ['backup', 'maintenance'])
            self.assertEqual(events[0]['severity'], 'error')
            self.assertEqual(events[1]['message'], 'æ\n message ')
            with contextlib.redirect_stdout(io.StringIO()) as output:
                control_helpers.history_payload(history)
            self.assertEqual(json.loads(output.getvalue()), events)
            config = Path(directory) / 'config.json'
            config.write_text('{"topics":{"state":"test/state"}}')
            with contextlib.redirect_stdout(io.StringIO()) as output:
                control_helpers.json_get(config, 'topics.state')
            self.assertEqual(output.getvalue(), 'test/state\n')


if __name__ == '__main__':
    unittest.main()
