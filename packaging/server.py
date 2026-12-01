"""PyInstaller server entry point (no configuration or workers during inspection)."""
from shared_modules.packaged import main

if __name__ == '__main__':
    raise SystemExit(main('server'))
