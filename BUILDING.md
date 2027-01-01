# Build and run the executables

Version **0.0.31** provides `homelab-panel-server` and `homelab-control-client`.
The client has two service modes: `listener` and `status`. Run them as separate
processes, just like the Python services.

## Target platform

The checked-in files in `executables/linux-x86_64/` were built and tested on Linux
x86_64, CPython 3.14.4 and glibc 2.43. Use that architecture and glibc 2.43 or newer;
other distributions have not been verified. See `build-info.json` and `SHA256SUMS`
beside the binaries. A successful build on this host does not verify a Pi deployment.

For Raspberry Pi Zero W (ARMv6), ARM64, or older Linux distributions, rebuild on
the target architecture and a compatible distribution. Prefer the oldest Linux
version you intend to support. PyInstaller does not cross-compile and does not
bundle glibc. The x86_64 executables cannot run on a Pi Zero W. Native ARMv6 builds
and memory requirements have not been tested; keep the Python installation option
in README available on that device.

References: [PyInstaller supported platforms](https://pyinstaller.org/en/stable/)
and [Linux compatibility](https://pyinstaller.org/en/stable/usage.html#making-gnu-linux-apps-forward-compatible).

## Python 3 venv and build dependencies

Use Python 3.10 or newer on Linux. On Debian/Ubuntu, install the build tools:

```bash
sudo apt update
sudo apt install python3 python3-venv python3-dev build-essential binutils zlib1g-dev
```

From the project root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r dependencies.txt
.venv/bin/python -m pip check
.venv/bin/python packaging/build.py
```

`dependencies.txt` pins the tested Python runtime libraries, PyInstaller and its
build dependencies. `requirements.txt` remains the runtime-only option for source
installations. The OS packages above are build prerequisites, not pip packages.

The builder stages an explicit list of source modules and public web assets in a
temporary `homelab-build-*` directory, builds both executables, checks their versions,
and copies successful outputs to `executables/linux-ARCH/`. It removes its temporary
source, caches and build intermediates on exit. Private configs, logs, state, `.git`,
venvs and previous executables never enter the staged input. `--output DIRECTORY`
selects another final destination; `--help` and `--version` are supported.

`.venv/`, `venv/`, `.build-venv/`, `build/`, `dist/` and `.pyinstaller/` are ignored.
Only final reviewed executables, checksums and generic build metadata are committed.
The dependency pins make rebuild inputs explicit; byte-identical output is not
promised across hosts or toolchains.

## Verify a build

```bash
HOMELAB_REAL_LIBRARIES=yes HOMELAB_BINARY_DIR="$PWD/executables/linux-$(uname -m)" \
  .venv/bin/python -m unittest discover -s tests/vm -v
cd "executables/linux-$(uname -m)"
sha256sum -c SHA256SUMS
```

The executable tests use temporary configs, localhost HTTP/MQTT peers and no power
actions. They check both client services, server web assets/authentication, helper
routing and bounded MQTT publishing including failed acknowledgements. Without
`HOMELAB_BINARY_DIR` they are skipped. `tests/vm/vm.sh run` builds and tests the
executables in a virtual machine instead; see `tests/vm/README.md`. These checks do not replace
testing your actual broker, devices, sudo policy or systemd installation.

## Configure and run

Keep the project layout with `scripts/`, the component config directories and
`homelab-control/modules/homelab_control_lib.sh`. Keep `VERSION` for shell help.
The full project ZIP or a checkout provides these files. Each binary embeds Python
and its Python dependencies; the venv is only needed to build/test. Linux runtime
commands such as Bash, `shutdown`, `sudo`, `ping`, `wakeonlan`, `date` and `mkdir`
remain OS dependencies. Install `wakeonlan` and `iputils-ping` on the panel host.
Any custom allow-listed scripts retain their own dependencies.

Create and edit the active configs using the README installation steps. Do not
start with the example device addresses or placeholder login secrets. Configs,
state and logs are external and remain in the existing component directories.
The server bundles its templates/static files. Rebuild to change bundled code/assets;
edit the external configs and restart to change configuration.

From the project root on Linux x86_64:

```bash
./executables/linux-x86_64/homelab-panel-server --help
./executables/linux-x86_64/homelab-panel-server --version
./executables/linux-x86_64/homelab-panel-server --root "$PWD"
```

On an agent host, run the following in separate terminals, with the same installation
root for both. The existing services use root for power operations:

```bash
sudo ./executables/linux-x86_64/homelab-control-client --root "$PWD" listener
sudo ./executables/linux-x86_64/homelab-control-client --root "$PWD" status
```

`--root DIRECTORY` is the project installation root, **not** the configs directory.
It defaults to the executable's directory, so pass it explicitly while binaries are
inside `executables/linux-ARCH/`. Configs must be trusted, especially when running as
root: the panel's Python config files execute Python code, as in source installations.
Run exactly one server and one of each selected client service per installation.

Both executables also expose `mqtt --help` and `control-helper --help`. MQTT keeps
credentials in config/stdin, and its worker has a hard timeout and
does not retry. Services automatically set `HOMELAB_HELPER_EXECUTABLE` for their
child shell scripts. For manual shell actions without system Python, export that
variable as the absolute path to the executable **in the environment running the
action** (sudo may discard it). Source-only shell callers still use system `python3`.

## systemd

Keep the supplied unit names and lifecycle settings. Edit their `User`, `Group` and
`WorkingDirectory` for the installation, then replace each `ExecStart` appropriately.
For an installation under `/opt/homelab-panel`:

```ini
# Panel unit
ExecStart=/opt/homelab-panel/executables/linux-x86_64/homelab-panel-server --root /opt/homelab-panel
# Command-listener unit (separate service)
ExecStart=/opt/homelab-panel/executables/linux-x86_64/homelab-control-client --root /opt/homelab-panel listener
# Status-indicator unit (separate service)
ExecStart=/opt/homelab-panel/executables/linux-x86_64/homelab-control-client --root /opt/homelab-panel status
```

Use only the matching line in each unit. Keep the root/non-root execution
choices and restricted sudo policy described in README. Run `sudo systemctl daemon-reload`
after editing units, then restart the services used on that host. One-file binaries
unpack libraries into temporary storage on startup; provide writable, executable
temporary storage with enough free space. Do not make a privileged installation,
its configs or its scripts writable by untrusted users.
