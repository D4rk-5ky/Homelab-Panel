"""Commands are never stored at the broker, and a stored command is reported instead of run.

Regression tests: they fail with the source code of 0.0.30, except where noted.
"""
import contextlib
from datetime import datetime
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from support import example_configs, load_agent, load_panel
from shared_modules import mqtt

TOPIC = "example-server/control/power"


def command(name, **fields):
    return json.dumps({"command": name, "job_id": "job-1", "source": "test", **fields})


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = load_agent("homelab_control_command_listener")
        for target, name in ((self.agent, "MQTT_CLIENT"), (self.agent.threading, "Thread")):
            patcher = patch.object(target, name)
            setattr(self, name.lower(), patcher.start())
            self.addCleanup(patcher.stop)

    def receive(self, payload, retain):
        """Deliver one message and return what the agent wrote in its log."""
        with contextlib.redirect_stdout(io.StringIO()) as log:
            self.agent.on_message(TOPIC, payload, retain, 1)
        return log.getvalue()

    def history(self):
        return self.agent.load_history(self.agent.HISTORY_FILE)

    def test_no_retained_command_runs(self):
        names = list(self.agent.COMMAND_MAP)
        self.assertLessEqual({"shutdown_delay", "shutdown_cancel", "reboot_delay", "reboot_cancel"}, set(names))
        for name in names:
            with self.subTest(command=name):
                log = self.receive(command(name, sent_at="2026-12-30T23:15:00+01:00"), True)
                self.thread.assert_not_called()
                for text in ("WARNING: Retained command was not run", TOPIC, f"Command: {name}", "Source: test",
                             "Job: job-1", "Sent: 2026-12-30T23:15:00+01:00"):
                    self.assertIn(text, log)
        self.assertEqual(self.agent.get_jobs_snapshot(), [])

    def test_live_commands_still_run(self):
        """Safety test: also right after a retained message with the same content."""
        for name in self.agent.COMMAND_MAP:
            self.receive(command(name), True)
            self.assertNotIn("WARNING", self.receive(command(name), False))
        self.assertEqual(self.thread.return_value.start.call_count, len(self.agent.COMMAND_MAP))

    def test_the_warning_is_stored_once_and_published_for_the_panel(self):
        for _ in range(3):
            self.assertIn("WARNING", self.receive(command("reboot_delay"), True))
        event, = self.history()
        self.assertEqual((event["command"], event["result"], event["severity"], event["event_type"], event["category"]),
                         ("reboot_delay", "rejected", "warning", "retained_command", "power"))
        self.assertIn("Sent: unknown", event["message"])
        topic, published = self.mqtt_client.publish.call_args.args
        self.assertEqual((topic, json.loads(published)), ("example-server/status/history", [event]))
        self.receive(command("shutdown_delay"), True)
        self.assertEqual(len(self.history()), 2)

    def test_an_earlier_live_delivery_shows_how_old_the_message_is(self):
        """Without sent_at, for example from another program, the stored jobs give the time."""
        self.receive(command("reboot_delay"), False)
        received_at = self.agent.get_jobs_snapshot()[0]["queued_at"]
        self.assertIn(f"already received here at {received_at}", self.receive(command("reboot_delay"), True))
        self.assertNotIn("already received", self.receive(command("reboot_delay", job_id="job-2"), True))

    def test_broken_and_hostile_messages_only_give_a_clean_warning(self):
        for payload in ("", "shutdown_delay", "[]", "null", "[" * 100000, '{"command": {"a": 1}, "sent_at": 5}',
                        command("x\nFAKE LOG LINE\x1b[31m" + "y" * 5000, sent_at="yesterday")):
            with self.subTest(payload=payload[:20]):
                log = self.receive(payload, True)
                self.assertEqual(log.count("\n"), 1)
                self.assertNotIn("\x1b", log)
                self.assertLess(len(log), 800)
                self.assertIn("Sent: unknown", log)
        self.thread.assert_not_called()

    def test_a_full_disk_does_not_stop_the_listener(self):
        with patch.object(self.agent, "append_history", side_effect=OSError("disk full")):
            log = self.receive(command("reboot_delay"), True)
        self.assertIn("WARNING", log)
        self.assertIn("Could not store the warning in the history: disk full", log)
        self.thread.assert_not_called()


class PanelTests(unittest.TestCase):
    def test_commands_are_sent_without_retain_and_with_the_time(self):
        panel = load_panel()
        panel.MQTT_CONFIG["retain"] = True  # Even if something puts the old setting back.
        actions = sys.modules[type(panel.ACTION_MANAGER).__module__]
        buttons = panel.REMOTE_DEVICES["example_server"]["mqtt_controls"]["buttons"]
        for button in buttons:
            with self.subTest(button=button["id"]), \
                 patch.object(actions, "publish_message", return_value=(True, "sent")) as publish:
                before = datetime.now().astimezone().replace(microsecond=0)
                panel.ACTION_MANAGER.execute_remote_action("example_server", button["id"], "job-1", source="test")
                self.assertIs(publish.call_args.kwargs["retain"], False)
                sent_at = datetime.fromisoformat(json.loads(publish.call_args.args[2])["sent_at"])
                self.assertTrue(before <= sent_at <= datetime.now().astimezone())

    def test_the_old_retain_setting_gives_a_clear_error(self):
        configs = example_configs()
        configs["configs.config"].MQTT_CONFIG["retain"] = False
        with self.assertRaises(ValueError) as caught:
            load_panel(configs)
        self.assertIn("config.py: MQTT_CONFIG['retain'] is not used by this version", str(caught.exception))

    def test_a_retained_panel_command_is_explained(self):
        panel = load_panel()
        payload = '{"target":"local","command":"shutdown_delay"}'
        with patch("threading.Thread") as thread, contextlib.redirect_stdout(io.StringIO()) as log:
            panel.MQTT_RUNTIME._message(panel.MQTT_CONFIG["panel_control_topic"], payload, True, 1)
        thread.assert_not_called()
        for text in ("WARNING: Retained command was not run", "Command: shutdown_delay", "Sent: unknown"):
            self.assertIn(text, log.getvalue())

    def test_the_history_page_shows_the_warning(self):
        panel = load_panel()
        device = panel.REMOTE_DEVICES["example_server"]
        event = {"timestamp": "2027-01-01T10:00:00", "command": "reboot_delay", "result": "rejected",
                 "message": "Retained command was not run", "severity": "warning", "event_type": "retained_command"}
        panel.MQTT_RUNTIME.set_state(device["status"]["history_topic"], json.dumps([event]), True, 1)
        page = panel.app.test_client().get("/history/example_server").get_data(as_text=True)
        self.assertIn('class="history-item warning"', page)
        self.assertIn("Retained command was not run", page)
        self.assertIn("Afvist", page)


class PublisherTests(unittest.TestCase):
    def publish(self, topic, payload, *options):
        """Run the command-line publisher with the agent's example settings."""
        agent = load_agent("homelab_control_command_listener")
        argv = ["mqtt.py", "--config", str(Path(agent.CONFIG_FILE)), "--topic", topic, *options]
        with patch.object(mqtt, "publish_message", return_value=(True, "sent")) as publish, \
             patch.object(sys, "argv", argv), patch.object(sys, "stdin", io.StringIO(payload)), \
             contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as errors:
            code = mqtt.cli_main()
        return code, publish.call_count, errors.getvalue()

    def test_retained_commands_are_refused(self):
        code, sent, errors = self.publish(TOPIC, command("reboot_delay"), "--retain")
        self.assertEqual((code, sent), (1, 0))
        self.assertIn("commands must not be retained", errors)

    def test_live_commands_status_and_clearing_still_work(self):
        """Safety test. An empty retained message is how MQTT clears a topic."""
        for arguments in ((TOPIC, command("reboot_delay")), ("example-server/status/power", "online", "--retain"),
                          (TOPIC, "", "--retain")):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.publish(*arguments), (0, 1, ""))


if __name__ == "__main__":
    unittest.main()
