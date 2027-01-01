"""Simulated tests of tests/vm/vm.sh: which virtual machines it makes, keeps and deletes.

The real vm.sh runs in a small copy of the project, with stand-ins for QEMU, bwrap and the
download programs on PATH. No virtual machine is started and nothing is downloaded.
"""

import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

WORK = Path(__file__).resolve().parent / ".work"
VM_FILES = Path(__file__).resolve().parent / "vm"
CACHED = ("image.qcow2", "manifest", "image.ok", "packages.ok", "downloads.ok", "debs/example.deb", "downloads/example.whl")
STAND_INS = {
    "uname": "echo x86_64",
    # qemu-img create ... FILE SIZE
    "qemu-img": 'for word; do file=$last; last=$word; done; : >"$file"',
    "cloud-localds": ': >"$2"',
    # Plays the running virtual machine: notes how it was started, waits if told to, reports.
    "bwrap": """kept=new
while [ "$1" != -- ]; do
    case "$1" in
        --bind) run=$2; shift 2 ;;
        --ro-bind) if [ "$3" = /kept ]; then kept=kept; [ -e "$2/system.qcow2" ] || exit 9; fi; shift 2 ;;
    esac
    shift
done
mode=$(grep -o 'SANDBOX_MODE=[a-z]*' "$run/user-data" | cut -d= -f2)
echo "$mode $kept" >>"$SIMULATED/started"
echo $$ >"$SIMULATED/pid"
while [ -e "$SIMULATED/wait" ]; do sleep 0.05; done
: >"$run/console.log"
( cd "$SIMULATED" && touch SHA256SUMS build-info.json homelab-control-client homelab-panel-server unexpected
  [ "$mode" != run ] || tar -cf "$run/export.img" SHA256SUMS build-info.json homelab-control-client homelab-panel-server unexpected )
result=0; [ ! -e "$SIMULATED/fail-$mode" ] || result=1
echo "SANDBOX-EXIT:$result" >"$run/results.log\"""",
    **dict.fromkeys(("qemu-system-x86_64", "curl", "gpgv", "apt-get", "dpkg-deb"), "echo unexpected call >&2; exit 9"),
}


def tearDownModule():
    """Remove the work folder if no other test run is using it."""
    try:
        WORK.rmdir()
    except OSError:
        pass


def wait_until(condition, timeout=20):
    """Poll a condition; return whether it became true in time."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


@unittest.skipUnless(all(map(shutil.which, ("bash", "flock", "setpriv", "timeout", "tar"))), "needs bash and util-linux")
class VmScriptTests(unittest.TestCase):
    """Runs vm.sh as different chats and looks at what is started and what is left."""

    def setUp(self):
        WORK.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(prefix="vm test ", dir=WORK)
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.simulated = self.tmp / "simulated"
        # The folder name must not confuse the search for kept virtual machines.
        self.project = self.tmp / "kept" / "3 - example folder"
        self.state = self.project / ".work" / "vm"
        shutil.copytree(VM_FILES, self.project / "tests" / "vm")
        self.script = self.project / "tests" / "vm" / "vm.sh"
        self.simulated.mkdir()
        device = self.simulated / "kvm"
        device.touch()
        text = self.script.read_text()
        self.script.write_text(text.replace("KVM=/dev/kvm", f"KVM='{device}'"))
        programs = self.simulated / "bin"
        programs.mkdir()
        for name, body in STAND_INS.items():
            (programs / name).write_text(f"#!/bin/sh\n{body}\n")
            (programs / name).chmod(0o755)
        for name in CACHED:
            path = self.state / "cache" / "resolute" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        (self.state / "created-by-vm.sh").touch()

    def start(self, *arguments, chat="chat-a"):
        """Start vm.sh for a chat without waiting for it."""
        env = {"PATH": f"{self.simulated / 'bin'}{os.pathsep}{os.environ['PATH']}", "SIMULATED": str(self.simulated)}
        if chat is not None:
            env["VM_CHAT"] = chat
        process = subprocess.Popen(["bash", str(self.script), *arguments], env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        self.addCleanup(process.communicate)
        self.addCleanup(lambda: process.poll() is not None or process.kill())
        self.addCleanup((self.simulated / "wait").unlink, missing_ok=True)
        return process

    def vm(self, *arguments, chat="chat-a", code=0):
        """Run vm.sh to its end, check the exit code and return the output."""
        process = self.start(*arguments, chat=chat)
        output = process.communicate(timeout=60)[0]
        self.assertEqual(process.returncode, code, output)
        return output

    def start_waiting(self, *arguments, **options):
        """Start vm.sh and return once its virtual machine is running, with the machine's process."""
        (self.simulated / "pid").unlink(missing_ok=True)
        (self.simulated / "wait").touch()
        process = self.start(*arguments, **options)
        self.assertTrue(wait_until(lambda: (self.simulated / "pid").exists() and (self.simulated / "pid").read_text()))
        return process, Path("/proc") / (self.simulated / "pid").read_text().strip()

    def started(self):
        """How each virtual machine was started so far: its task, and from a new or kept disk."""
        path = self.simulated / "started"
        return path.read_text().splitlines() if path.exists() else []

    def machines(self, kind):
        """The folders of kept ('kept/*') or active ('run.*') virtual machines."""
        return sorted(self.state.glob(kind))

    def test_run_without_reuse_is_always_new_and_leaves_nothing(self):
        for _ in range(2):
            self.vm("run")
        self.assertEqual(self.started(), ["run new", "run new"])
        self.assertEqual({path.name for path in (self.state / "results/executables").iterdir()},
                         {"SHA256SUMS", "build-info.json", "homelab-control-client", "homelab-panel-server"})
        self.assertEqual(self.machines("run.*") + self.machines("kept/*"), [])

    def test_a_chat_reuses_its_own_prepared_machine(self):
        self.vm("run", "--reuse")
        kept, = self.machines("kept/*")
        disk = (kept / "system.qcow2").stat()
        self.assertEqual(sorted(path.name for path in kept.iterdir()), ["owner", "system.qcow2"])
        self.assertEqual(disk.st_mode & 0o222, 0, "the kept disk must not be writable")
        self.assertIn("Using this chat's prepared VM", self.vm("run", "--reuse", "resolute"))
        self.assertEqual(self.started(), ["prepare new", "run kept", "run kept"])
        self.assertEqual((kept / "system.qcow2").stat().st_mtime_ns, disk.st_mtime_ns)
        self.assertEqual(self.machines("run.*"), [])

    def test_chats_never_use_or_delete_each_others_machines(self):
        self.vm("run", "--reuse", chat="chat-a")
        first = self.machines("kept/*")
        self.vm("run", "--reuse", chat="chat-b")
        self.assertEqual(self.started()[2:], ["prepare new", "run kept"])
        self.assertEqual(len(self.machines("kept/*")), 2)
        self.vm("delete", chat="chat-b")
        self.assertEqual(self.machines("kept/*"), first)
        for chat in ("chat-b", None):
            self.assertIn("Not made by this chat", self.vm("clean", chat=chat, code=1))
        self.assertEqual(self.machines("kept/*"), first)
        self.vm("clean", chat="chat-a")
        self.assertFalse(self.state.exists())

    def test_reuse_needs_a_known_chat(self):
        self.assertIn("Set VM_CHAT", self.vm("run", "--reuse", chat=None, code=1))
        self.vm("run", "--reuse", chat="two\nlines", code=1)
        self.assertEqual(self.started(), [])

    def test_a_machine_prepared_differently_is_replaced(self):
        self.vm("run", "--reuse")
        old = (self.machines("kept/*")[0] / "system.qcow2").stat().st_ino
        with open(self.project / "tests" / "vm" / "guest.sh", "a") as guest:
            guest.write("# changed\n")
        held = open(self.machines("kept/*")[0] / "system.qcow2", "rb")  # Keeps the old number in use.
        self.addCleanup(held.close)
        self.vm("run", "--reuse")
        self.assertEqual(self.started(), ["prepare new", "run kept"] * 2)
        kept, = self.machines("kept/*")
        self.assertNotEqual((kept / "system.qcow2").stat().st_ino, old)

    def test_clean_refuses_while_a_machine_is_running(self):
        for arguments in (("run",), ("run", "--reuse")):
            with self.subTest(arguments=arguments):
                process, machine = self.start_waiting(*arguments)
                for chat in ("chat-a", "chat-b", None):
                    self.assertIn("still running", self.vm("clean", chat=chat, code=1))
                self.assertIn("in use", self.vm("delete", code=1))
                self.vm("delete", chat="chat-b")
                self.assertTrue(machine.exists())
                self.assertEqual(len(self.machines("run.*")), 1)
                (self.simulated / "wait").unlink()
                self.assertEqual(process.communicate(timeout=60)[0].count("All tests in the VM passed"), 1)
                self.assertEqual(process.returncode, 0)
        self.vm("clean")
        self.assertFalse(self.state.exists())

    def test_clean_refuses_a_folder_without_an_owner(self):
        (self.state / "run.older").mkdir()
        self.assertIn("Not made by this chat", self.vm("clean", code=1))
        self.vm("delete")
        self.assertTrue((self.state / "run.older").exists())

    def test_stopping_the_script_stops_only_its_own_machine_at_once(self):
        other, other_machine = self.start_waiting("run", chat="chat-b")
        for signum, code in ((signal.SIGINT, 130), (signal.SIGTERM, 143), (signal.SIGHUP, 129)):
            with self.subTest(signal=signum):
                process, machine = self.start_waiting("run")
                os.killpg(process.pid, signum)  # As a terminal does for Ctrl+C.
                process.communicate(timeout=10)
                self.assertEqual(process.returncode, code)
                self.assertFalse(machine.exists())
                self.assertTrue(other_machine.exists())
                self.assertEqual(len(self.machines("run.*")), 1)
        (self.simulated / "wait").unlink()
        other.communicate(timeout=60)
        self.assertEqual(other.returncode, 0)

    def test_after_a_forced_kill_only_the_same_chat_can_delete_the_rest(self):
        process, machine = self.start_waiting("run")
        process.kill()
        process.wait(timeout=10)
        self.assertTrue(wait_until(lambda: not machine.exists()), "the machine must not run on")
        self.assertEqual(len(self.machines("run.*")), 1)
        self.vm("delete", chat="chat-b")
        self.vm("clean", chat="chat-b", code=1)
        self.assertEqual(len(self.machines("run.*")), 1)
        self.assertTrue(wait_until(lambda: self.start("delete").wait() == 0))
        self.assertEqual(self.machines("run.*"), [])

    def test_failures_are_reported_and_a_failed_preparation_is_not_kept(self):
        (self.simulated / "fail-prepare").touch()
        self.assertIn("FAILED", self.vm("run", "--reuse", code=1))
        self.assertEqual(self.machines("run.*") + self.machines("kept/*"), [])
        (self.simulated / "fail-prepare").unlink()
        (self.simulated / "fail-run").touch()
        self.assertIn("FAILED", self.vm("run", "--reuse", code=1))
        self.assertEqual((self.machines("run.*"), len(self.machines("kept/*"))), ([], 1))


if __name__ == "__main__":
    unittest.main()
