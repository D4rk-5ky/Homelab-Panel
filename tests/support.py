"""Shared set-up: the libraries, a guard for the computer, and the panel itself.

HOMELAB_REAL_LIBRARIES=yes uses the installed Flask, Waitress and Paho MQTT. The virtual
machine tests set it. HOMELAB_SOURCE tests another copy of the source code.
"""

import atexit
import contextlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path
from unittest.mock import patch

TESTS = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("HOMELAB_SOURCE", TESTS.parent)).resolve()
WORK = TESTS / ".work"
REAL = os.environ.get("HOMELAB_REAL_LIBRARIES") == "yes"

sys.dont_write_bytecode = True
for directory in (ROOT / "homelab-panel", ROOT):
    sys.path.insert(0, str(directory))
if not REAL:
    import simulated

    simulated.install()

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND
# Which arguments are changed paths, and which one is the folder they start from.
CHANGES = {
    "os.mkdir": ((0,), 2), "os.remove": ((0,), 1), "os.rmdir": ((0,), 1), "os.chmod": ((0,), 2),
    "os.chown": ((0,), 3), "os.utime": ((0,), 3), "os.truncate": ((0,), None), "os.symlink": ((1,), 2),
    "os.rename": ((0, 1), 2), "os.link": ((0, 1), 2), "shutil.rmtree": ((0,), 1),
    "shutil.move": ((0, 1), None), "shutil.copyfile": ((1,), None),
}
# These change the named entry itself, also when it is a link.
ENTRIES = {"os.mkdir", "os.remove", "os.rmdir", "os.symlink", "os.rename", "os.link", "shutil.rmtree", "shutil.move"}
PROGRAMS = {"os.system", "os.exec", "os.fork"}
# The tests give Bash and Python stand-ins for every other program.
allowed_programs = {"bash", sys.executable}
NETWORK = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}


class GuardError(BaseException):
    """The code under test tried to reach something outside tests/.work."""


def guard(event, args):
    """Stop writes outside tests/.work, unexpected programs, and the network.

    With the real libraries, connections inside this computer are allowed too.
    """
    if not guard.active:
        return
    if event in ("subprocess.Popen", "os.posix_spawn"):
        if os.fspath(args[0]) not in allowed_programs:
            raise GuardError(f"starting {args[0]} is not allowed in these tests")
        return
    if event in PROGRAMS:
        raise GuardError(f"{event} is not allowed in these tests")
    if event in NETWORK:
        address = args[0] if event == "socket.getaddrinfo" else args[1]
        host = address[0] if isinstance(address, tuple) else address
        if not REAL or host not in ("127.0.0.1", "localhost"):
            raise GuardError(f"{event} is not allowed in these tests")
        return
    start = ""
    if event == "open":
        paths = [args[0]] if isinstance(args[2], int) and args[2] & WRITE_FLAGS else []
    elif event in CHANGES:
        numbers, folder = CHANGES[event]
        paths = [args[number] for number in numbers]
        if folder is not None and isinstance(args[folder], int) and args[folder] >= 0:
            start = f"/proc/self/fd/{args[folder]}"
    else:
        return
    for path in paths:
        if isinstance(path, int) or os.fspath(path) in ("/dev/null", b"/dev/null"):
            continue
        name = os.path.join(start, os.fsdecode(path))
        folder, last = os.path.split(name.rstrip("/")) if event in ENTRIES else (name, "")
        real = Path(os.path.realpath(folder or "."), last)
        if real != WORK and WORK not in real.parents:
            raise GuardError(f"{event} outside tests/.work: {real}")


def remove_temporary_files():
    """Delete this run's files, and the work folder if no other run uses it."""
    shutil.rmtree(tempfile.tempdir, ignore_errors=True)
    with contextlib.suppress(OSError):
        WORK.rmdir()


WORK.mkdir(exist_ok=True)
tempfile.tempdir = tempfile.mkdtemp(prefix="tests with space ", dir=WORK)
atexit.register(remove_temporary_files)
guard.active = True
sys.addaudithook(guard)


def get_when_ready(connection, path, attempts=50):
    """Ask a server that may still be starting for a page, and return its response."""
    for _ in range(attempts):
        try:
            connection.request("GET", path)
            return connection.getresponse()
        except OSError:
            # http.client refuses a new request after a failed one until it is closed.
            connection.close()
            time.sleep(.1)
    raise AssertionError("the server did not start")


def example_configs():
    """The example settings as the modules configs.config and configs.devices."""
    package = types.ModuleType("configs")
    package.__path__ = []
    modules = {"configs": package}
    for name, filename in (("config", "config.example.py"), ("devices", "devices.example.py")):
        module = types.ModuleType(f"configs.{name}")
        path = ROOT / "homelab-panel/configs" / filename
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
        setattr(package, name, module)
        modules[module.__name__] = module
    return modules


def load_agent(name, **changes):
    """Load one agent program from its own temporary installation with the example settings."""
    root = Path(tempfile.mkdtemp())
    for folder in ("homelab-control", "shared_modules", "scripts"):
        shutil.copytree(ROOT / folder, root / folder, ignore=shutil.ignore_patterns("state", "logs", "config.json"))
    configs = root / "homelab-control/configs"
    settings = {**json.loads((configs / "config.example.json").read_text()), **changes}
    (configs / "config.json").write_text(json.dumps(settings))
    spec = importlib.util.spec_from_file_location(name, root / f"homelab-control/{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_panel(configs=None):
    """Load the real entry point with example settings and no background work."""
    # Keep the modules after patch.dict restores sys.modules: tests patch their contents.
    for name in ("modules.panel_actions", "modules.panel_mqtt", "modules.panel_home_assistant"):
        importlib.import_module(name)
    spec = importlib.util.spec_from_file_location("homelab_panel_test", ROOT / "homelab-panel/app.py")
    panel = importlib.util.module_from_spec(spec)
    modules = {**(configs or example_configs()), spec.name: panel}
    with patch.dict(sys.modules, modules), patch("threading.Thread.start"), \
         patch("paho.mqtt.client.Client"), contextlib.redirect_stdout(io.StringIO()):
        spec.loader.exec_module(panel)
    return panel
