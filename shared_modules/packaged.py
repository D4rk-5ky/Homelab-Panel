"""Thin executable dispatchers; existing services remain the implementation."""
import argparse
import os
from pathlib import Path
import runpy
import sys

from shared_modules.cli import add_version_argument


def main(role):
    """Inspect CLI before I/O, then dispatch a service or its bounded MQTT worker."""
    if len(sys.argv) > 1 and sys.argv[1] in ('mqtt', 'control-helper'):
        command = sys.argv.pop(1)
        if command == 'mqtt':
            from shared_modules.mqtt import cli_main
        else:
            from shared_modules.control_helpers import cli_main
        return cli_main()

    parser = argparse.ArgumentParser(
        description=f'Run the Homelab {role} executable using external configuration.',
        epilog='Client services run as separate processes. MQTT helper: mqtt --help. '
               'Shell status helper: control-helper --help.', allow_abbrev=False)
    add_version_argument(parser)
    parser.add_argument('--root', type=Path, default=Path(sys.executable).resolve().parent,
                        help='installation root containing configs and scripts (default: executable directory)')
    if role == 'client':
        parser.add_argument('service', choices=('listener', 'status'), help='which existing agent service to run')
    args = parser.parse_args()
    root = args.root.resolve()
    component = root / ('homelab-panel' if role == 'server' else 'homelab-control')
    required = ('config.py', 'devices.py') if role == 'server' else ('config.json',)
    for name in required:
        if not (component / 'configs' / name).is_file():
            parser.error(f'missing configuration: {component / "configs" / name}; copy and edit the examples first')
    os.environ['HOMELAB_ROOT'] = str(root)
    os.environ['HOMELAB_HELPER_EXECUTABLE'] = sys.executable
    # PyInstaller's private libraries must not override system command libraries.
    if 'LD_LIBRARY_PATH_ORIG' in os.environ:
        os.environ['LD_LIBRARY_PATH'] = os.environ['LD_LIBRARY_PATH_ORIG']
    else:
        os.environ.pop('LD_LIBRARY_PATH', None)
    sys.path.insert(0, str(component))
    sys.argv = [sys.argv[0]]
    module = 'app' if role == 'server' else 'homelab_control_' + (
        'command_listener' if args.service == 'listener' else 'status_indicator')
    runpy.run_module(module, run_name='__main__')
    return 0
