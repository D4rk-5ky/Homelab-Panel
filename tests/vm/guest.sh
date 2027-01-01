#!/usr/bin/env bash
# Runs INSIDE the virtual machine, as root, started by vm.sh.
# It installs packages, so it refuses to run anywhere else.
set -euo pipefail

refuse() { printf 'guest: refusing to run: %s\n' "$*" >&2; exit 1; }

[[ "${SANDBOX_GUEST:-}" == yes ]] || refuse "not started by vm.sh"
[[ "$(id -u)" == 0 ]] || refuse "not root in the VM"
[[ "$(systemd-detect-virt)" == kvm ]] || refuse "this is not a KVM virtual machine"
[[ "$(hostname)" == sandbox-vm ]] || refuse "this is not the sandbox VM"
for disk in sandbox1 sandbox2 export; do
    [[ -b "/dev/disk/by-id/virtio-$disk" ]] || refuse "sandbox disk $disk is missing"
done

cd /work/project
export DEBIAN_FRONTEND=noninteractive PYTHONDONTWRITEBYTECODE=1

# A Python environment with the given packages. There is no pip and no network in the VM.
environment() {
    local folder=$1 packages wheel
    shift
    python3 -m venv --without-pip "$folder"
    packages=$("$folder/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
    for wheel in "$@"; do
        python3 -m zipfile --extract "$wheel" "$packages"
    done
}

# Everything that does not depend on the project's own files. Done once per VM: a VM that
# is kept for reuse already has it, and gets only new project files.
prepare() {
    printf '== Preparing the VM\n'
    dpkg --install /work/debs/*.deb >/tmp/install.log 2>&1 \
        || { cat /tmp/install.log; exit 1; }
    local files=/work/downloads common
    common=("$files"/{blinker,click,itsdangerous,jinja2,markupsafe,waitress,werkzeug}-*.whl)
    environment /work/newest "${common[@]}" "$files"/{flask-3.1.3,paho_mqtt,pyinstaller,altgraph,packaging,setuptools}*.whl
    environment /work/oldest "${common[@]}" "$files"/flask-3.0.0-*.whl
    tar -xf "$files"/paho-mqtt-1.6.1.tar.gz -C /work
    cp -r /work/paho-mqtt-1.6.1/src/paho "$(/work/oldest/bin/python -c 'import sysconfig; print(sysconfig.get_path("purelib"))')/"
    # The Playwright package for Python contains Node.js and Playwright for JavaScript.
    python3 -m zipfile --extract "$files"/playwright-*.whl /work/browser
    python3 -m zipfile --extract "$files"/chrome-headless-shell-linux64.zip /work/browser
    mkdir -p /work/browser/node_modules
    ln -s ../playwright/driver/package /work/browser/node_modules/playwright
    chmod -R a+rX /work/browser
    chmod a+x /work/browser/playwright/driver/node /work/browser/chrome-headless-shell-linux64/*
}
[[ -e /work/prepared ]] || prepare
if [[ "${SANDBOX_MODE:-run}" == prepare ]]; then
    cd /
    rm -rf /work/project /work/debs /work/downloads
    touch /work/prepared
    sync
    exit 0
fi
printf 'Kernel %s, %s\n' "$(uname -r)" "$(python3 --version)"
printf 'Network interfaces: %s\n' "$(find /sys/class/net -mindepth 1 -printf '%f ')"

status=0
run() {
    printf '\n== %s\n' "$1"
    shift
    "$@" || { status=1; printf 'FAILED\n'; }
}

# shellcheck disable=SC2329  # Called through run.
as_user() { setpriv --reuid=nobody --regid=nogroup --clear-groups env HOME=/tmp "$@"; }

# Builds in a folder with a space in its name and hands the result to the host.
# shellcheck disable=SC2329  # Called through run.
build() {
    mkdir -p "/work/build folder"
    cp -r . "/work/build folder/project"
    (cd "/work/build folder/project" && /work/newest/bin/python packaging/build.py --output "/work/built files") \
        >/tmp/build.log 2>&1 || { tail -n 40 /tmp/build.log; return 1; }
    tail -n 1 /tmp/build.log
    grep -iE 'deprecat|error:' /tmp/build.log || true
    tar -cf /dev/disk/by-id/virtio-export -C "/work/built files" \
        SHA256SUMS build-info.json homelab-control-client homelab-panel-server
}

# shellcheck disable=SC2329  # Called through run.
browser() {
    as_user env HOMELAB_REAL_LIBRARIES=yes PYTHON="$1/bin/python" NODE_PATH=/work/browser/node_modules \
        CHROMIUM_EXECUTABLE_PATH=/work/browser/chrome-headless-shell-linux64/chrome-headless-shell \
        /work/browser/playwright/driver/node tests/vm/dashboard_browser.cjs
}

mapfile -t scripts < <(find . -name '*.sh' -not -path './.work/*')
run "ShellCheck" shellcheck "${scripts[@]}"
# The tests write only in tests/.work, so its folder must be writable.
chown -R nobody:nogroup /work/project
run "Simulated tests" as_user python3 -m unittest discover -s tests
for libraries in newest oldest; do
    "/work/$libraries/bin/python" - <<'PYTHON'
from importlib.metadata import version
import paho.mqtt
print("\nFlask", version("flask"), "- Paho", paho.mqtt.__version__, "- Waitress", version("waitress"))
PYTHON
    run "The same tests with the $libraries real libraries" \
        as_user env HOMELAB_REAL_LIBRARIES=yes "/work/$libraries/bin/python" -m unittest discover -s tests
done
run "The web page in a real browser" browser /work/newest
run "Build of the executables" build
for folder in "/work/built files" "/work/project/executables/linux-x86_64"; do
    run "Executables in ${folder##*/}" as_user env HOMELAB_BINARY_DIR="$folder" \
        HOMELAB_REAL_LIBRARIES=yes /work/newest/bin/python -m unittest discover -v -s tests/vm
done
exit "$status"
