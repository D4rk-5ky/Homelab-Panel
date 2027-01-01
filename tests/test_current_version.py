"""Only the current version is supported: settings, stored data, services and documents.

The classes marked "regression" fail with the source code of 0.0.29. The others are safety tests.
"""
import ast
import contextlib
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from support import ROOT, example_configs, load_agent, load_panel


class SettingsTests(unittest.TestCase):
    """Regression: a setting that is missing or not used must stop the panel with a clear error."""

    def setUp(self):
        self.configs = example_configs()
        self.config = self.configs["configs.config"]
        self.devices = self.configs["configs.devices"]

    def refused(self, *expected):
        """Start the panel, and check that nothing ran and that the error names every problem."""
        with patch("threading.Thread.start") as start, self.assertRaises(ValueError) as caught:
            load_panel(self.configs)
        start.assert_not_called()
        for text in (*expected, "Homelab Panel did not start", "example files"):
            self.assertIn(text, str(caught.exception))

    def test_every_setting_is_required(self):
        for name in ("WEB_SERVER_CONFIG", "STATE_CACHE_CONFIG", "DASHBOARD_JOB_PAGE_SIZE", "WEB_AUTH_CONFIG"):
            delattr(self.config, name)
        del self.devices.LOCAL_SERVER
        self.refused("config.py: WEB_SERVER_CONFIG is missing", "config.py: STATE_CACHE_CONFIG is missing",
                     "config.py: DASHBOARD_JOB_PAGE_SIZE is missing", "config.py: WEB_AUTH_CONFIG is missing",
                     "devices.py: LOCAL_SERVER is missing")

    def test_a_removed_protection_cannot_look_active(self):
        """PANEL_TOKEN protected old versions. Ignoring it left a panel without login open."""
        self.config.PANEL_TOKEN = "private-value"
        self.refused("config.py: PANEL_TOKEN is not used by this version")
        with self.assertRaises(ValueError) as caught:
            load_panel(self.configs)
        self.assertNotIn("private-value", str(caught.exception))

    def test_unknown_keys_are_named_at_every_level(self):
        self.config.WEB_AUTH_CONFIG["enable"] = True
        self.config.MQTT_CONFIG["clientid"] = "x"
        self.config.HOME_ASSISTANT_CONFIG["topic"] = "x"
        device = self.devices.REMOTE_DEVICES["example_server"]
        device["mqtt_controls"]["json_jobs"] = True
        device["mqtt_controls"]["buttons"][1]["timeout"] = 60
        device["wol"]["retry"]["attempts"] = 5
        device["status"]["topic"] = "x"
        self.devices.LOCAL_SERVER["buttons"][0]["command"] = "x"
        self.refused("WEB_AUTH_CONFIG['enable']", "MQTT_CONFIG['clientid']", "HOME_ASSISTANT_CONFIG['topic']",
                     "REMOTE_DEVICES['example_server']['mqtt_controls']['json_jobs']",
                     "REMOTE_DEVICES['example_server']['mqtt_controls']['buttons'][1]['timeout']",
                     "REMOTE_DEVICES['example_server']['wol']['retry']['attempts']",
                     "REMOTE_DEVICES['example_server']['status']['topic']",
                     "LOCAL_SERVER['buttons'][0]['command']")


class AllowedSettingsTests(unittest.TestCase):
    """Safety: the check accepts everything that this version documents."""

    def test_optional_keys_helpers_and_empty_groups_are_accepted(self):
        configs = example_configs()
        config, devices = configs["configs.config"], configs["configs.devices"]
        config.helper, config._HELPER, config.os = 1, 2, json
        devices.BASE_TOPIC = "example"
        config.WEB_SERVER_CONFIG, config.STATE_CACHE_CONFIG = {}, {}
        del config.MQTT_CONFIG["log_payloads"]
        devices.REMOTE_DEVICES = {"small": {"title": "Small", "mqtt_controls": None}}
        devices.LOCAL_SERVER["buttons"] = []
        panel = load_panel(configs)
        self.assertEqual((panel.WEB_SERVER_OPTIONS["port"], panel.JSON_FILE_CACHE.max_files), (5000, 3))

    def test_the_known_names_are_those_in_the_examples(self):
        from modules import panel_config
        configs = example_configs()
        config = configs["configs.config"]
        self.assertEqual({name for name in vars(config) if name.isupper()}, panel_config.CONFIG_SETTINGS)
        for name, keys in panel_config.CONFIG_KEYS.items():
            self.assertEqual(getattr(config, name).keys(), keys.keys())
        device = configs["configs.devices"].REMOTE_DEVICES["example_server"]
        known = panel_config.REMOTE_DEVICE_KEYS
        self.assertEqual(device.keys(), known.keys())
        for group in ("wol", "status", "confirmation", "mqtt_controls"):
            self.assertEqual(device[group].keys(), known[group].keys())
        self.assertEqual({key for button in device["mqtt_controls"]["buttons"] for key in button},
                         known["mqtt_controls"]["buttons"][0].keys())
        local = configs["configs.devices"].LOCAL_SERVER
        self.assertEqual(local.keys(), panel_config.LOCAL_SERVER_KEYS.keys())
        self.assertEqual(local["buttons"][0].keys(), panel_config.LOCAL_SERVER_KEYS["buttons"][0].keys())


class HistoryTests(unittest.TestCase):
    """Regression: one timestamp per event, and one way to show local and remote events."""

    def setUp(self):
        self.panel = load_panel()
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for field in ("PANEL_HISTORY_FILE", "PANEL_RUNTIME_FILE", "PANEL_JOBS_FILE"):
            setattr(self.panel, field, str(Path(temp.name) / field))

    def test_stored_and_shown_events_have_only_current_fields(self):
        self.panel.record_device_event("example_server", category="mqtt", event_type="test", message="local",
                                       timestamp="2026-01-02T10:00:00", severity="error")
        self.panel.record_panel_action("example_server", "shutdown_delay", True, "sent", "Web", 1, "2026-01-02T11:00:00")
        for event in self.panel.get_panel_history("example_server"):
            self.assertNotIn("archived_at", event)
        device = self.panel.REMOTE_DEVICES["example_server"]
        remote = [{"timestamp": "2026-01-02T10:30:00", "command": "reboot_delay", "result": "failure",
                   "message": "remote", "severity": "error"}, "not an event"]
        self.panel.MQTT_RUNTIME.set_state(device["status"]["history_topic"], json.dumps(remote), True, 1)
        shown = self.panel.get_device_history("example_server", device)
        self.assertEqual([entry["message"] for entry in shown], ["Web: sent", "remote", "local"])
        self.assertEqual([entry["source"] for entry in shown], ["Homelab Panel", "Remote enhed", "Homelab Panel"])
        self.assertEqual([entry["severity"] for entry in shown], ["info", "error", "error"])
        self.assertEqual([entry["result"] for entry in shown], ["Afsendt", "Fejl", "Ukendt"])
        self.assertTrue(all("archived_at" not in entry for entry in shown))

    def test_broken_remote_history_still_shows_local_events(self):
        device = self.panel.REMOTE_DEVICES["example_server"]
        self.panel.record_device_event("example_server", category="mqtt", event_type="test", message="local")
        for payload in ("broken", "{}", "null", ""):
            self.panel.MQTT_RUNTIME.set_state(device["status"]["history_topic"], payload, True, 1)
            self.assertEqual([e["message"] for e in self.panel.get_device_history("example_server", device)], ["local"])

    def test_merged_jobs_keep_only_what_the_agent_sent(self):
        job = {"job_id": "one", "status": "success", "updated_at": "2026-01-02T10:00:00"}
        merged = self.panel.JOBS_CACHE.merge("example_server", [], json.dumps([job]), 10)
        self.assertEqual(merged, [job])


class AgentTests(unittest.TestCase):
    """Regression: the agent explains commands it cannot run and stores only current fields."""

    def test_a_command_without_a_script_is_reported_at_start(self):
        good = {"script": "backup.sh"}
        listener = load_agent("homelab_control_command_listener", commands={"old_form": "old.sh", "backup": good})
        with patch.object(listener, "MqttClient") as client, contextlib.redirect_stdout(io.StringIO()) as output:
            listener.main()
        client.return_value.start.assert_called_once_with(mode="forever")
        self.assertIn("Configuration error: command old_form cannot run", output.getvalue())
        self.assertNotIn("command backup", output.getvalue())
        with patch.object(listener.threading, "Thread") as thread, contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(listener.queue_command("old_form", "job-1", "test"))
            thread.assert_not_called()
            self.assertEqual(listener.queue_command("backup", "job-2", "test"), "job-2")
            thread.assert_called_once()

    def test_a_new_boot_is_recorded_once_with_current_fields(self):
        indicator = load_agent("homelab_control_status_indicator")
        for boot, events in (("boot-1", 0), ("boot-1", 0), ("boot-2", 1), ("boot-2", 1)):
            with patch.object(indicator, "get_current_boot_id", return_value=boot):
                indicator.initialize_boot_state()
            self.assertEqual(len(indicator.load_history()), events)
        event, = indicator.load_history()
        self.assertEqual((event["event_type"], event["boot_id"]), ("boot", "boot-2"))
        self.assertNotIn("archived_at", event)
        self.assertEqual(indicator.read_action(), "idle")


class ServiceTests(unittest.TestCase):
    """Regression: the example services start files that exist in the current folder layout."""

    def test_service_paths_exist_in_the_project(self):
        units = sorted(ROOT.glob("homelab-*/*.service"))
        self.assertEqual(len(units), 3)
        for unit in units:
            with self.subTest(unit=unit.name):
                text = unit.read_text()
                program = re.search(r"^ExecStart=/usr/bin/python3 /opt/homelab-panel/(.+)$", text, re.M)
                folder = re.search(r"^WorkingDirectory=/opt/homelab-panel/(.+)$", text, re.M)
                self.assertTrue(program and folder, "not the current layout")
                self.assertTrue((ROOT / program[1]).is_file())
                self.assertTrue((ROOT / folder[1]).is_dir())


class ReleaseTests(unittest.TestCase):
    """Safety: documents, executables and version numbers belong together."""

    VERSION = (ROOT / "VERSION").read_text().strip()

    def test_version_is_the_same_everywhere(self):
        self.assertIn(f"Current packaged version: **{self.VERSION}**", (ROOT / "README.md").read_text())
        self.assertIn(f"Version **{self.VERSION}** provides", (ROOT / "BUILDING.md").read_text())
        newest = re.search(r"^#+ .*?(\d+\.\d+\.\d+)", (ROOT / "VERSIONING.md").read_text(), re.M)
        self.assertEqual(newest[1], self.VERSION)

    def test_executables_were_built_for_this_version(self):
        folder = ROOT / "executables/linux-x86_64"
        self.assertEqual(json.loads((folder / "build-info.json").read_text())["version"], self.VERSION)
        lines = (folder / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(lines), 2)
        for line in lines:
            checksum, name = line.split("  ")
            self.assertEqual(hashlib.sha256((folder / name).read_bytes()).hexdigest(), checksum, name)

    def test_code_map_names_every_function(self):
        text = (ROOT / "commented_code_map.md").read_text()
        missing = []
        for path in sorted(ROOT.rglob("*")):
            if ".work" in path.relative_to(ROOT).parts or path.suffix not in (".py", ".sh"):
                continue
            source = path.read_text(encoding="utf-8")
            if path.suffix == ".py":
                names = [node.name for node in ast.walk(ast.parse(source))
                         if isinstance(node, (ast.FunctionDef, ast.ClassDef))]
            else:
                names = re.findall(r"^(\w+)\(\)", source, re.M)
            missing += [f"{path.relative_to(ROOT)}: {name}" for name in names
                        if not re.search(rf"(?<!\w){re.escape(name)}(?!\w)", text)]
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
