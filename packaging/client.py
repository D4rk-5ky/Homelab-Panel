"""PyInstaller client entry point; listener/status retain separate lifecycles."""
from shared_modules.packaged import main

if __name__ == '__main__':
    raise SystemExit(main('client'))
