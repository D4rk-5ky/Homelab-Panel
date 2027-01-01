"""Opt-in real binary checks; temporary configs, loopback peers, no power actions."""
import contextlib
import http.client
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tests'))
import support
import test_mqtt_publish as wire

BINARIES = os.environ.get('HOMELAB_BINARY_DIR')


@unittest.skipUnless(BINARIES, 'set HOMELAB_BINARY_DIR to test built executables')
class ExecutableTests(unittest.TestCase):
    def setUp(self):
        """Use a disposable installation without Python project source modules."""
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.server = Path(BINARIES).resolve() / 'homelab-panel-server'
        self.client = Path(BINARIES).resolve() / 'homelab-control-client'
        support.allowed_programs |= {str(self.server), str(self.client)}
        self.env = {**os.environ, 'PATH': '/usr/bin:/bin'}
        self.env.pop('HOMELAB_HELPER_EXECUTABLE', None)

    def run_binary(self, binary, *args, **kwargs):
        """Bound every CLI probe and keep its cwd outside the source checkout."""
        return subprocess.run([str(binary), *map(str, args)], cwd=self.root, env=self.env,
                              text=True, capture_output=True, timeout=15, **kwargs)

    def test_inspection_missing_config_and_helper_dispatch(self):
        """Help/version/errors work without configs; helpers need no system Python."""
        for binary in (self.server, self.client):
            for args in (['--help'], ['--version'], ['mqtt', '--help'], ['control-helper', '--help']):
                result = self.run_binary(binary, *args)
                self.assertEqual(result.returncode, 0, result.stderr)
            result = self.run_binary(binary, '--root', self.root, *(['listener'] if binary == self.client else []))
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn('missing configuration', result.stderr)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_real_bounded_mqtt_transport(self):
        """Exercise both binaries' worker subprocesses against existing wire tests."""
        config = self.root / 'config.json'
        for binary in (self.server, self.client):
            def publish(settings, topic, payload, *, qos, retain, timeout):
                config.write_text(json.dumps({'mqtt': settings}))
                result = self.run_binary(binary, 'mqtt', '--config', config, '--topic', topic,
                    '--qos', qos, '--timeout', timeout, *(['--retain'] if retain else []), input=payload)
                return result.returncode == 0, result.stdout + result.stderr
            with self.subTest(binary=binary.name), patch.object(wire.publisher, 'publish_message', side_effect=publish):
                peer = wire.WireTests()
                try:
                    peer.test_real_paho_qos_zero_one_two_and_retention()
                    peer.test_real_paho_rejected_connection_sends_no_command()
                    peer.test_real_paho_missing_ack_times_out_and_closes()
                finally:
                    peer.doCleanups()

    def test_outdated_settings_stop_the_server(self):
        """The executable names the setting, does not print its value and opens no port."""
        configs = self.root / 'homelab-panel/configs'
        configs.mkdir(parents=True)
        examples = ROOT / 'homelab-panel/configs'
        (configs / 'config.py').write_text((examples / 'config.example.py').read_text() + "PANEL_TOKEN = 'private-value'\n")
        shutil.copyfile(examples / 'devices.example.py', configs / 'devices.py')
        result = self.run_binary(self.server, '--root', self.root)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('config.py: PANEL_TOKEN is not used by this version', result.stderr)
        self.assertNotIn('private-value', result.stdout + result.stderr)
        self.assertFalse((self.root / 'homelab-panel/state').exists())

    @staticmethod
    def publish_packet(topic, payload, retain):
        """One MQTT 3.1.1 PUBLISH packet with QoS 0."""
        body = len(topic).to_bytes(2, 'big') + topic.encode() + payload.encode()
        size, length = len(body), b''
        while True:
            size, digit = divmod(size, 128)
            length += bytes([digit | (128 if size else 0)])
            if not size:
                return bytes([0x30 | retain]) + length + body

    @contextlib.contextmanager
    def broker(self, messages=()):
        """A loopback MQTT peer acknowledges traffic and sends only the given packets."""
        listener = socket.socket()
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        listener.settimeout(.2)
        stop = threading.Event()
        connected = threading.Event()
        published = threading.Event()
        def serve():
            while not stop.is_set():
                try:
                    conn, _ = listener.accept()
                except socket.timeout:
                    continue
                with conn:
                    conn.settimeout(.2)
                    while not stop.is_set():
                        try:
                            header, body = wire.WireTests.read_packet(conn)
                        except socket.timeout:
                            continue
                        except (EOFError, OSError):
                            break
                        kind = header >> 4
                        if kind == 1:
                            conn.sendall(b'\x20\x02\x00\x00')
                            connected.set()
                        elif kind == 8:
                            conn.sendall(b'\x90\x03' + body[:2] + b'\x01' + b''.join(messages))
                        elif kind == 3:
                            published.set()
                            if (header >> 1) & 3 == 1:
                                size = int.from_bytes(body[:2], 'big')
                                conn.sendall(b'\x40\x02' + body[2+size:4+size])
                        elif kind == 12:
                            conn.sendall(b'\xd0\x00')
        thread = threading.Thread(target=serve, daemon=True)
        thread.start()
        try:
            yield listener.getsockname()[1], connected, published
        finally:
            stop.set()
            thread.join(3)
            listener.close()
            self.assertFalse(thread.is_alive())

    @contextlib.contextmanager
    def service(self, binary, *args):
        """Always terminate the temporary service, including on assertion failure."""
        with tempfile.TemporaryFile(mode='w+') as output:
            process = subprocess.Popen([str(binary), '--root', str(self.root), *args],
                cwd=self.root, env=self.env, stdout=output, stderr=output)
            try:
                yield process
                self.assertIsNone(process.poll(), 'service exited unexpectedly')
            finally:
                process.terminate()
                try:
                    process.wait(8)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(3)
                output.seek(0)
                process.log = output.read()
                self.assertNotIn('Traceback', process.log)

    def test_server_templates_static_auth_and_external_state(self):
        """Start real Waitress from only external configs and bundled assets."""
        configs = self.root / 'homelab-panel/configs'
        configs.mkdir(parents=True)
        (configs / '__init__.py').touch()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        with self.broker() as (mqtt_port, connected, published):
            source = (ROOT / 'homelab-panel/configs/config.example.py').read_text()
            source += f'\nMQTT_CONFIG.update(host="127.0.0.1", port={mqtt_port}, user="", **{{"pass":""}})\n'
            source += f'WEB_SERVER_CONFIG.update(host="127.0.0.1", port={port})\n'
            source += 'WEB_AUTH_CONFIG.update(enabled=True, username="test", password="fixture-password", secret_key="fixture-secret")\n'
            (configs / 'config.py').write_text(source)
            (configs / 'devices.py').write_text('REMOTE_DEVICES = {}\nLOCAL_SERVER = {"name":"Test", "title":"Test controls", "buttons": []}\n')
            with self.service(self.server):
                self.assertTrue(connected.wait(10), 'server did not connect to test broker')
                conn = http.client.HTTPConnection('127.0.0.1', port, timeout=3)
                self.addCleanup(conn.close)
                response = support.get_when_ready(conn, '/login')
                self.assertEqual(response.status, 200)
                self.assertIn(b'<form', response.read())
                conn.request('GET', '/static/dashboard.js')
                response = conn.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(response.read(), (ROOT / 'homelab-panel/static/dashboard.js').read_bytes())
                conn.request('GET', '/api/dashboard')
                response = conn.getresponse()
                self.assertEqual(response.status, 401)
                response.read()
                conn.request('POST', '/login', 'username=test&password=fixture-password',
                             {'Content-Type': 'application/x-www-form-urlencoded'})
                response = conn.getresponse()
                self.assertEqual(response.status, 302)
                cookie = response.getheader('Set-Cookie').split(';', 1)[0]
                response.read()
                for path in ('/', '/api/dashboard', '/mqtt-diagnostics'):
                    conn.request('GET', path, headers={'Cookie': cookie})
                    response = conn.getresponse()
                    self.assertEqual(response.status, 200, path)
                    self.assertTrue(response.read())
        self.assertFalse((self.root / 'shared_modules').exists())

    def test_client_refuses_a_retained_command(self):
        """A stored command is reported and not run; the same command runs when it is live."""
        configs = self.root / 'homelab-control/configs'
        configs.mkdir(parents=True)
        config = json.loads((ROOT / 'homelab-control/configs/config.example.json').read_text())
        config['commands'] = {'probe': {'script': 'probe.sh'}}
        script = self.root / 'probe.sh'
        script.write_text('#!/bin/sh\necho run >>"${0%/*}/runs"\n')
        script.chmod(0o755)
        topic, sent_at = config['topics']['control_power'], '2026-12-30T23:15:00+01:00'
        stored, live = (json.dumps({'command': 'probe', 'job_id': job, 'source': 'test', 'sent_at': sent_at})
                        for job in ('stored', 'live'))
        state = self.root / 'homelab-control/state'
        with self.broker([self.publish_packet(topic, stored, True), self.publish_packet(topic, live, False)]) as (port, *_):
            config['mqtt'].update(host='127.0.0.1', port=port)
            (configs / 'config.json').write_text(json.dumps(config))
            with self.service(self.client, 'listener') as process:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline and not (
                        (state / 'jobs.json').exists() and '"success"' in (state / 'jobs.json').read_text()):
                    time.sleep(.1)
        self.assertEqual((self.root / 'runs').read_text(), 'run\n')
        self.assertEqual([job['job_id'] for job in json.loads((state / 'jobs.json').read_text())], ['live'])
        event, = json.loads((state / 'history.json').read_text())
        self.assertEqual((event['result'], event['severity']), ('rejected', 'warning'))
        for text in (event['message'], process.log):
            self.assertIn('Retained command was not run', text)
            self.assertIn('Job: stored. Sent: ' + sent_at, text)

    def test_client_services_and_frozen_shell_bridge(self):
        """Start both client modes and use real shell helpers with Python trapped."""
        configs = self.root / 'homelab-control/configs'
        configs.mkdir(parents=True)
        shutil.copytree(ROOT / 'homelab-control/modules', self.root / 'homelab-control/modules')
        config = json.loads((ROOT / 'homelab-control/configs/config.example.json').read_text())
        config['commands'] = {}
        for mode in ('listener', 'status'):
            with self.broker() as (port, connected, published):
                config['mqtt'].update(host='127.0.0.1', port=port)
                (configs / 'config.json').write_text(json.dumps(config))
                with self.service(self.client, mode):
                    self.assertTrue(connected.wait(10), mode + ' did not connect')
                    self.assertTrue(published.wait(8), mode + ' did not publish state')
        self.assertTrue((self.root / 'homelab-control/state').is_dir())
        commands = self.root / 'bin'
        commands.mkdir()
        trap = commands / 'python3'
        trap.write_text('#!/bin/sh\nexit 99\n')
        trap.chmod(0o755)
        env = {**self.env, 'PATH': str(commands) + ':' + self.env['PATH'],
               'HOMELAB_HELPER_EXECUTABLE': str(self.client)}
        result = subprocess.run(['bash', '-c', 'source "$1"; append_command_history backup success "test message" test-time; history_payload',
            'test', str(self.root / 'homelab-control/modules/homelab_control_lib.sh')],
            env=env, cwd=self.root, text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)[-1]['command'], 'backup')


if __name__ == '__main__':
    unittest.main()
