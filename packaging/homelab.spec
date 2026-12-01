# Build only reviewed source and public assets staged by build.py.
from pathlib import Path
root = Path(SPECPATH).parent
for role, hidden in (
    ('server', ['app', 'waitress']),
    ('client', ['homelab_control_command_listener', 'homelab_control_status_indicator']),
):
    data = [(str(root / 'VERSION'), '.')]
    if role == 'server':
        data += [(str(root / 'homelab-panel/templates'), 'homelab-panel/templates'),
                 (str(root / 'homelab-panel/static'), 'homelab-panel/static')]
    analysis = Analysis(
        [str(root / 'packaging' / (role + '.py'))],
        pathex=[str(root), str(root / 'homelab-panel'), str(root / 'homelab-control')],
        binaries=[], datas=data, hiddenimports=hidden,
        excludes=['configs', 'tkinter', 'unittest'], noarchive=False,
    )
    pyz = PYZ(analysis.pure)
    EXE(pyz, analysis.scripts, analysis.binaries, analysis.datas, [],
        name='homelab-panel-server' if role == 'server' else 'homelab-control-client',
        debug=False, strip=False, upx=False, console=True)
