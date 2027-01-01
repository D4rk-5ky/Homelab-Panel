"""The guard must stop everything outside tests/.work, and the stand-ins must not hide gaps."""
import http.client
import io
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from support import REAL, TESTS, GuardError, get_when_ready

PROJECT = TESTS.parent


class GuardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_writes_outside_are_stopped(self):
        outside = PROJECT / "must-not-exist"
        link = self.folder / "link"
        link.symlink_to(PROJECT)
        folder = os.open(PROJECT, os.O_RDONLY)
        self.addCleanup(os.close, folder)
        for action in (
            lambda: outside.write_text("x"),
            lambda: outside.mkdir(),
            lambda: os.rename(self.folder, outside),
            lambda: os.remove(PROJECT / "VERSION"),
            lambda: os.remove("VERSION", dir_fd=folder),
            lambda: shutil.copyfile(PROJECT / "VERSION", outside),
            lambda: (link / "must-not-exist").write_text("x"),
        ):
            with self.assertRaises(GuardError):
                action()
        self.assertFalse(outside.exists())
        self.assertTrue((PROJECT / "VERSION").exists())

    def test_programs_and_network_are_stopped(self):
        for program in ("shutdown", "sudo", "wakeonlan", "true"):
            with self.assertRaises(GuardError):
                subprocess.run([program, "--help"])
        with self.assertRaises(GuardError):
            os.system("true")
        with self.assertRaises(GuardError), socket.socket() as connection:
            connection.connect(("192.0.2.10", 80))

    def test_work_folder_is_allowed(self):
        (self.folder / "file").write_text("x")
        self.assertEqual((self.folder / "file").read_text(), "x")


class HelperTests(unittest.TestCase):
    def test_waiting_for_a_server_survives_refused_connections(self):
        """A server that starts a little later must not fail the test that waits for it."""
        server = Mock()
        server.makefile.return_value = io.BytesIO(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
        connection = http.client.HTTPConnection("127.0.0.1", 1)
        connection._create_connection = Mock(side_effect=[ConnectionRefusedError, ConnectionRefusedError, server])
        with patch("support.time.sleep"):
            self.assertEqual(get_when_ready(connection, "/").read(), b"ok")
            connection.close()
            connection._create_connection = Mock(side_effect=ConnectionRefusedError)
            with self.assertRaises(AssertionError):
                get_when_ready(connection, "/", attempts=3)


@unittest.skipIf(REAL, "tests the stand-ins")
class SimulatedTests(unittest.TestCase):
    def test_templates_behave_like_jinja(self):
        """Expected results from the Jinja 3.1 documentation."""
        from simulated import Names, Template
        names = {"text": "<b>'\"&", "items": [("a", 1), ("b", 2)], "row": {"key": "v", "empty": None}}
        for source, expected in (
            ("{{ text }}", "&lt;b&gt;&#39;&#34;&amp;"), ("{{ text|safe }}", "<b>'\"&"),
            ("{{ 'it\\'s <b>'|tojson }}", '"it\\u0027s \\u003cb\\u003e"'),
            ("{% for name, value in items %}{{ name }}{{ value * 2 }} {% else %}none{% endfor %}", "a2 b4 "),
            ("{% for name in row.missing or [] %}x{% else %}none{% endfor %}", "none"),
            ("{% if row.key == 'x' %}1{% elif row['key'] == 'v' %}2{% else %}3{% endif %}", "2"),
            ("{{ row.missing }}{{ unknown|default('d') }}{{ 1 if row.empty is none else 2 }}", "d1"),
            ("{% set x = 'y' %}{% with z = x %}{{ z }}{% endwith %}{{ z }}", "y"),
        ):
            with self.subTest(source=source):
                template = Template(source)
                self.assertEqual(template.run(template.nodes, Names(names)), expected)
        for source in ("{% include 'x' %}", "{{ text|upper }}", "{{ unknown.key }}"):
            with self.subTest(source=source), self.assertRaises((AttributeError, LookupError)):
                template = Template(source)
                template.run(template.nodes, Names(names))


if __name__ == "__main__":
    unittest.main()
