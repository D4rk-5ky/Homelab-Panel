#!/usr/bin/env python3
"""Build two Linux executables from an allow-listed, secret-free source stage."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared_modules.cli import add_version_argument


def main():
    """Stage public inputs, build in temporary storage, smoke-check, then export."""
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    add_version_argument(parser)
    parser.add_argument('--output', type=Path, default=ROOT / 'executables' / ('linux-' + platform.machine()),
                        help='final binary directory (default: executables/linux-ARCH)')
    args = parser.parse_args()
    if sys.platform != 'linux':
        parser.error('the shipped services and power scripts require Linux; build on Linux')
    if sys.prefix == sys.base_prefix:
        parser.error('run with the Python from your build venv; see BUILDING.md')
    # No active configuration, state, logs, git data, venv or prior binaries enter Analysis.
    paths = [ROOT / 'VERSION']
    for pattern in ('packaging/*.py', 'packaging/*.spec', 'shared_modules/*.py',
                    'homelab-panel/app.py', 'homelab-panel/modules/*.py',
                    'homelab-panel/templates/*.html', 'homelab-panel/static/*.js',
                    'homelab-control/*.py'):
        paths.extend(sorted(ROOT.glob(pattern)))
    with tempfile.TemporaryDirectory(prefix='homelab-build-') as temporary:
        stage = Path(temporary) / 'source'
        for path in paths:
            target = stage / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        output = Path(temporary) / 'dist'
        subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                        '--workpath', str(Path(temporary) / 'build'), '--distpath', str(output),
                        str(stage / 'packaging/homelab.spec')], cwd=stage, check=True,
                       env={**os.environ, 'PYINSTALLER_CONFIG_DIR': str(Path(temporary) / 'cache')})
        version = (ROOT / 'VERSION').read_text().strip()
        binaries = sorted(output.iterdir())
        for binary in binaries:
            result = subprocess.run([str(binary), '--version'], cwd=temporary, text=True,
                                    capture_output=True, timeout=30, check=True)
            if not result.stdout.strip().endswith(' ' + version):
                raise RuntimeError('built executable version does not match VERSION')
        destination = args.output.resolve()
        destination.mkdir(parents=True, exist_ok=True)
        sums = []
        for binary in binaries:
            shutil.copy2(binary, destination / binary.name)
            sums.append(hashlib.sha256(binary.read_bytes()).hexdigest() + '  ' + binary.name)
        (destination / 'SHA256SUMS').write_text('\n'.join(sums) + '\n')
        metadata = {'version': version, 'system': platform.system(), 'architecture': platform.machine(),
                    'python': platform.python_version(), 'libc': platform.libc_ver(),
                    'pyinstaller': importlib.metadata.version('pyinstaller')}
        (destination / 'build-info.json').write_text(json.dumps(metadata, indent=2) + '\n')
        print(f'Built and version-checked both executables in {destination}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
