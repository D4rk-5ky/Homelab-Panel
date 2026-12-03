"""File/status helpers shared by source shell scripts and frozen executables."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys

# Direct-file invocation remains available to the original shell callers.
if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shared_modules.cli import add_version_argument

def json_get(config_path, key):
    """Print one dotted configuration key for the shell status bridge."""
    key_path = key.split(".")
    with open(config_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for part in key_path:
        data = data[part]
    print(data)


def append_history(history_file, lock_file, max_entries, command, result, message, timestamp):
    """Append and cap command history under the existing exclusive file lock."""
    max_entries = max(1, int(max_entries))

    os.makedirs(os.path.dirname(history_file), exist_ok=True)
    with open(lock_file, "a+", encoding="utf-8") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            with open(history_file, "r", encoding="utf-8") as f:
                history = json.load(f)
        except (FileNotFoundError, OSError, json.JSONDecodeError, TypeError):
            history = []

        if not isinstance(history, list):
            history = []

        command_lower = command.lower()
        if "shutdown" in command_lower or "reboot" in command_lower:
            category = "power"
        elif "backup" in command_lower or "sync" in command_lower:
            category = "backup"
        elif "watchtower" in command_lower or "update" in command_lower:
            category = "maintenance"
        else:
            category = "command"

        history.append({
            "timestamp": timestamp,
            "archived_at": timestamp,
            "command": command,
            "result": result,
            "message": message,
            "source": "Remote enhed",
            "category": category,
            "event_type": "command_status",
            "severity": "error" if result.lower() == "failure" else "info",
        })
        history = history[-max_entries:]

        tmp = history_file + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, history_file)


def history_payload(path):
    """Print compact history JSON, retaining the existing corrupt/missing fallback."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, OSError, json.JSONDecodeError, TypeError):
        data = []
    if not isinstance(data, list):
        data = []
    print(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


def cli_main():
    """Parse the three shell helper operations without starting any services."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_version_argument(parser)
    commands = parser.add_subparsers(dest='operation', required=True)
    getter = commands.add_parser('json-get', help='read one dotted JSON config key')
    getter.add_argument('config_path')
    getter.add_argument('key')
    history = commands.add_parser('append-history', help='append one bounded, locked history event')
    for name in ('history_file', 'lock_file', 'max_entries', 'command', 'result', 'message', 'timestamp'):
        history.add_argument(name)
    payload = commands.add_parser('history-payload', help='print compact JSON history')
    payload.add_argument('path')
    args = vars(parser.parse_args())
    operation = args.pop('operation')
    {'json-get': json_get, 'append-history': append_history, 'history-payload': history_payload}[operation](**args)
    return 0


if __name__ == '__main__':
    raise SystemExit(cli_main())
