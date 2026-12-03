"""Resolve writable installation paths separately from frozen, read-only assets."""
import os
from pathlib import Path
import sys


def project_root(source_file):
    """Keep source-relative paths; frozen launchers set an explicit install root."""
    if getattr(sys, 'frozen', False):
        return Path(os.environ.get('HOMELAB_ROOT', Path(sys.executable).resolve().parent))
    return Path(source_file).resolve().parents[1]


def resource_root(source_file):
    """Locate packaged templates/VERSION without writing into the extraction dir."""
    return Path(sys._MEIPASS) if getattr(sys, 'frozen', False) else project_root(source_file)
