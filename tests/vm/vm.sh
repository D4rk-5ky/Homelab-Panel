#!/usr/bin/env bash
# Runs this project's tests in a KVM virtual machine. Optional, and separate from
# the simulated tests in tests/. Everything it creates is in .work/vm/.
# See README.md in this folder.
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
PROJECT=$(cd -- "$HERE/../.." && pwd -P)
STATE="$PROJECT/.work/vm"
MARKER="$STATE/created-by-vm.sh"

# Packages installed inside the VM only. The libraries after binutils are for Chromium.
VM_PACKAGES=(shellcheck binutils fonts-dejavu-core libnss3 libnspr4 libasound2t64 libgbm1
    libxkbcommon0 libatk1.0-0t64 libatk-bridge2.0-0t64 libcups2t64 libxcomposite1 libxdamage1
    libxfixes3 libxrandr2 libpango-1.0-0 libcairo2)
# Not from Ubuntu: SHA-256 and address of the official files. Same versions as
# dependencies.txt, the oldest supported Flask and Paho, and a browser for the web page.
PYPI=https://files.pythonhosted.org/packages
CHROME=https://storage.googleapis.com/chrome-for-testing-public
VM_DOWNLOADS=(
    "f3a22400bce1b0c701683820ac4f3b159cd301acab067c51c653e06961600597 $PYPI/a9/ba/000a1996d4308bc65120167c21241a3b205464a2e0b58deda26ae8ac21d1/altgraph-0.17.5-py2.py3-none-any.whl"
    "ba0efaa9080b619ff2f3459d1d500c57bddea4a6b424b60a91141db6fd2f08bc $PYPI/10/cb/f2ad4230dc2eb1a74edf38f1a38b9b52277f75bef262d8908e60d957e13c/blinker-1.9.0-py3-none-any.whl"
    "8bb5376d2006950386f8c6427613334a2acadc5f559cb80e638d00b4df957e37 $PYPI/31/7d/164b7ffc8624fe9efb4221bf9af485d5c1e41b9ae118045d2b6dc5457d8b/click-8.5.1-py3-none-any.whl"
    "f4bcbefc124291925f1a26446da31a5178f9483862233b23c0c96a20701f670c $PYPI/7f/9c/34f6962f9b9e9c71f6e5ed806e0d0ff03c9d1b0b2340088a0cf4bce09b18/flask-3.1.3-py3-none-any.whl"
    "c6242fc49e35958c8b15141343aa660db5fc54d4f13a1db01a3f5891b98700ef $PYPI/04/96/92447566d16df59b2a776c0fb82dbc4d9e07cd95062562af01e408583fc4/itsdangerous-2.2.0-py3-none-any.whl"
    "85ece4451f492d0c13c5dd7c13a64681a86afae63a5f347908daf103ce6d2f67 $PYPI/62/a1/3d680cbfd5f4b8f15abc1d571870c5fc3e594bb582bc3b64ea099db13e56/jinja2-3.1.6-py3-none-any.whl"
    "a8e9f292fcda89b324f2f5c91d13f1424a153e40fc2756f38ee23b15835ff300 $PYPI/8f/db/d7282caf7ab03af44d5d6fdbaa019b35c7d7f1c90588b839c07cba640d6a/markupsafe-3.0.4-cp314-cp314-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl"
    "81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2 $PYPI/ba/7b/5504f91c9c2733f693d7759e50ede5d27119d4da7e5836c46d3b5ff81d56/packaging-26.4-py3-none-any.whl"
    "6db9ba9b34ed5bc6b6e3812718c7e06e2fd7444540df2455d2c51bd58808feee $PYPI/c4/cb/00451c3cf31790287768bb12c6bec834f5d292eaf3022afc88e14b8afc94/paho_mqtt-2.1.0-py3-none-any.whl"
    "b07ac9fd1d661ae4d0af6752c3941e4e5576a16cfe7e2d6504a32d57e17d0acc $PYPI/ea/aa/3733a6f590075c8a6678072480ee22f7b0237f7952b2c1521d5aafa15514/pyinstaller-6.22.0-py3-none-manylinux2014_x86_64.whl"
    "dfc3cde20a7ce6c92e803016e66eed4b7050467e2c5f886a3745d89b258c6d6d $PYPI/08/10/4a6d13adaa93d0bbcfea082a78965e970cae7a8bfa82ac1557a1dc8f1cba/pyinstaller_hooks_contrib-2026.10-py3-none-any.whl"
    "ca140b45d5325a9478f880e351484f62fef15f336462e449ca0c03c873d589c2 $PYPI/ef/55/6dc6d6bb953bdfc52519a0059592c52b6e3b8ad51cf8256dffceb55b0610/setuptools-84.2.1-py3-none-any.whl"
    "c56d67fd6e87c2ee598b76abdd4e96cfad1f24cacdea5078d382b1f9d7b5ed2e $PYPI/8d/57/a27182528c90ef38d82b636a11f606b0cbb0e17588ed205435f8affe3368/waitress-3.0.2-py3-none-any.whl"
    "6392e50c78460ba618e5b21f08a71f59c99ce99cdc6cf6e3dd7e6ccca8754fab $PYPI/a1/38/df03f564f43cec2684823f3cccae1a652ee7face1cbaa76fb223096e64d7/werkzeug-3.1.9-py3-none-any.whl"
    "e7914239af3b60589b8f6c19ee6fb04a9d65ee094d1be30e7e839f5e71440aa7 $PYPI/0b/55/27d1c79fe0f0b9d4049fa74913ae5f27cf5ffddb71d2416b17f532aed987/playwright-1.66.1-py3-none-manylinux1_x86_64.whl"
    "2a8291c81623aec00372b5a85558a372c747cbca8e9934dfe218638b8eefc26f $PYPI/f8/dd/4b75dcba025f8647bc9862ac17299e0d7d12d3beadbf026d8c8d74215c12/paho-mqtt-1.6.1.tar.gz"
    "21128f47e4e3b9d597a3e8521a329bf56909b690fcc3fa3e477725aa81367638 $PYPI/36/42/015c23096649b908c809c69388a805a571a3bea44362fe87e33fc3afa01f/flask-3.0.0-py3-none-any.whl"
    "5a72bbd73f9031eaca95a604d8e0c2a88286bf35109f2036928ca28c0152a430 $CHROME/161.0.8219.4/linux64/chrome-headless-shell-linux64.zip"
)
# The executables that the VM builds are copied to .work/vm/results/executables/.
EXPORTS=(SHA256SUMS build-info.json homelab-control-client homelab-panel-server)
VM_MEMORY_MB=2048
VM_CPUS=2
VM_TIMEOUT_SECONDS=1800
ARCHIVE_KEYS=/usr/share/keyrings/ubuntu-archive-keyring.gpg
IMAGE_KEYS=/usr/share/keyrings/ubuntu-cloudimage-keyring.gpg

# The chat that is asking. Claude Code sets its session ID; anything else can set VM_CHAT.
CHAT=${VM_CHAT:-${CLAUDE_CODE_SESSION_ID:-}}
KVM=/dev/kvm

# The virtual machine that is running now: its folder and the process that holds it.
RUN=''
VM_PID=''

usage() {
    cat <<'TEXT'
Usage: tests/vm/vm.sh COMMAND

  run [--reuse] [RELEASE]
                 Run all tests in a KVM virtual machine without a network card.
  delete         Delete the virtual machines that this chat kept.
  clean          Delete .work/vm (images, packages, results). Refuses while a virtual
                 machine is running, or when another chat keeps one there.
  help           Show this help.

RELEASE is an Ubuntu name. The downloaded files fit only resolute (default).
Without --reuse the virtual machine is new and is deleted afterwards. With --reuse this
chat keeps a prepared one, and each run starts from a clean copy of it.

The simulated tests do not need this: python3 -m unittest discover -s tests
TEXT
}

fail() { printf 'vm: %s\n' "$*" >&2; exit 1; }

need() {
    local tool
    for tool in "$@"; do
        command -v "$tool" >/dev/null || fail "'$tool' is not installed. Nothing was run."
    done
}

make_state() {
    if [[ -e "$STATE" && ! -f "$MARKER" ]]; then
        fail "$STATE exists but was not created by this script. Nothing was changed."
    fi
    # Programs started here put their temporary files in the project as well.
    export TMPDIR="$STATE/tmp"
    mkdir -p "$TMPDIR"
    lock_state --shared || fail "'vm.sh clean' is deleting .work/vm. Try again."
}

# Lock .work/vm: shared by every run, exclusive for clean. The programs started here
# inherit the lock, so it lasts as long as a virtual machine, even if this script is killed.
lock_state() {
    local fd
    exec {fd}>>"$MARKER"
    flock "$1" --nonblock "$fd" && [[ "$MARKER" -ef "/proc/self/fd/$fd" ]]
}

# Each virtual machine has its own folder, with an 'owner' file that names the chat that
# made it. The file is locked while the folder is in use.
list_vms() {
    local vm
    for vm in "$STATE"/run.* "$STATE"/kept/*; do
        [[ ! -d "$vm" ]] || printf '%s\0' "$vm"
    done
}

is_ours() { [[ -f "$1/owner" ]] && grep -qxF -- "chat=$CHAT" "$1/owner"; }

# Delete one virtual machine of this chat. Fails if a run is using it.
remove_vm() {
    local fd status=0
    is_ours "$1" || return 1
    exec {fd}<"$1/owner"
    if flock --exclusive --nonblock "$fd"; then rm -rf -- "$1"; else status=1; fi
    exec {fd}<&-
    return "$status"
}

new_run() {
    local fd
    RUN=$(mktemp -d "$STATE/run.XXXXXX")
    exec {fd}>>"$RUN/owner"
    flock --shared "$fd"
    printf 'chat=%s\n' "$CHAT" >>"$RUN/owner"
}

# Stop this script's own virtual machine, if it still runs, and delete its folder.
# VM_PID is a child that was not waited for yet, so the number cannot be someone else's.
end_run() {
    if [[ -n "$VM_PID" ]]; then
        kill "$VM_PID" 2>/dev/null || true
        wait "$VM_PID" 2>/dev/null || true
        VM_PID=''
    fi
    [[ -z "$RUN" ]] || rm -rf -- "$RUN"
    RUN=''
}

# Download the VM image and check Ubuntu's signature and checksum.
fetch_image() {
    local release=$1 cache=$2 name url
    name="$release-server-cloudimg-amd64"
    url="https://cloud-images.ubuntu.com/$release/current"
    [[ -f "$cache/image.ok" ]] && return
    printf 'Downloading the Ubuntu %s image (once, up to about 1 GB)...\n' "$release"
    local file
    for file in SHA256SUMS SHA256SUMS.gpg "$name.manifest" "$name.img"; do
        curl --fail --silent --show-error --location --output "$cache/$file" "$url/$file"
    done
    gpgv --quiet --keyring "$IMAGE_KEYS" "$cache/SHA256SUMS.gpg" "$cache/SHA256SUMS" 2>/dev/null \
        || fail "The image checksum list has no valid Ubuntu signature."
    (cd "$cache" && grep -E " \*?$name\.(img|manifest)\$" SHA256SUMS | sha256sum --check --strict --quiet) \
        || fail "The image checksum does not match."
    mv "$cache/$name.img" "$cache/image.qcow2"
    mv "$cache/$name.manifest" "$cache/manifest"
    : >"$cache/image.ok"
}

# Download signed packages with a private apt folder; the system's apt is not used.
fetch_packages() {
    local release=$1 cache=$2 apt="$2/apt"
    [[ -f "$cache/packages.ok" ]] && return
    printf 'Downloading packages for the VM (once)...\n'
    mkdir -p "$apt/etc/preferences.d" "$apt/etc/apt.conf.d" "$apt/state/lists/partial" \
        "$apt/cache/archives/partial" "$cache/debs"
    : >"$apt/status"
    local suite
    for suite in "$release" "$release-updates" "$release-security"; do
        printf 'deb [arch=amd64 signed-by=%s] http://archive.ubuntu.com/ubuntu %s main universe\n' \
            "$ARCHIVE_KEYS" "$suite"
    done >"$apt/sources.list"
    cat >"$apt/apt.conf" <<EOF
Dir::Etc "$apt/etc";
Dir::Etc::sourcelist "$apt/sources.list";
Dir::Etc::sourceparts "-";
Dir::State "$apt/state";
Dir::State::status "$apt/status";
Dir::Cache "$apt/cache";
APT::Architecture "amd64";
APT::Architectures { "amd64"; };
EOF
    export APT_CONFIG="$apt/apt.conf"
    apt-get -qq update
    # Everything the packages need, except what the image already contains.
    local needed
    needed=$(apt-cache depends --recurse --no-recommends --no-suggests --no-conflicts \
        --no-breaks --no-replaces --no-enhances "${VM_PACKAGES[@]}" \
        | grep -E '^[a-z0-9]' | cut -d: -f1 | sort -u \
        | grep -vxF -f <(cut -f1 "$cache/manifest" | cut -d: -f1))
    (cd "$cache/debs" && xargs apt-get -qq download <<<"$needed")
    unset APT_CONFIG
    : >"$cache/packages.ok"
}

# Download the files that Ubuntu does not have, and check them.
fetch_downloads() {
    local cache=$1 entry sum url
    [[ -f "$cache/downloads.ok" ]] && return
    mkdir -p "$cache/downloads"
    for entry in "${VM_DOWNLOADS[@]}"; do
        read -r sum url <<<"$entry"
        curl --fail --silent --show-error --output "$cache/downloads/${url##*/}" "$url"
        sha256sum --check --strict --quiet <<<"$sum  $cache/downloads/${url##*/}" \
            || fail "The checksum of ${url##*/} does not match."
    done
    : >"$cache/downloads.ok"
}

# Start a virtual machine in the folder $RUN and wait until it has turned itself off.
# With a fourth argument it starts from a copy of that kept virtual machine.
boot() {
    local mode=$1 release=$2 cache=$3 kept=${4:-} base=/cache/image.qcow2 mounts=()
    if [[ -n "$kept" ]]; then
        base=/kept/system.qcow2
        mounts=(--ro-bind "$kept" /kept)
    fi
    # Only changes are written here; the disk it starts from is never changed.
    qemu-img create -q -f qcow2 -b "$base" -F qcow2 -u "$RUN/system.qcow2" 12G
    local disk disks=()
    for disk in sandbox1 sandbox2; do
        qemu-img create -q -f qcow2 "$RUN/$disk.qcow2" 3G
        disks+=(-drive "file=/run-vm/$disk.qcow2,if=none,id=$disk,format=qcow2"
            -device "virtio-blk-pci,drive=$disk,serial=$disk")
    done
    # The VM writes the executables it built here, as a tar archive.
    truncate --size=300M "$RUN/export.img"
    tar -cf "$RUN/payload.tar" --owner=0 --group=0 \
        --exclude=.work --exclude=./.git --exclude=__pycache__ \
        --transform 's,^\.,project,' -C "$PROJECT" .
    [[ -n "$kept" ]] || tar -rf "$RUN/payload.tar" --owner=0 --group=0 -C "$cache" debs downloads
    # A new ID makes a kept system run the commands below again.
    printf 'instance-id: sandbox-%s\nlocal-hostname: sandbox-vm\n' "${RUN##*.}" >"$RUN/meta-data"
    printf 'config: disabled\n' >"$RUN/network-config"
    cat >"$RUN/user-data" <<EOF
#cloud-config
runcmd:
  - mkdir -p /work
  - tar -xf /dev/disk/by-id/virtio-payload -C /work
  - "SANDBOX_GUEST=yes SANDBOX_MODE=$mode bash /work/project/tests/vm/guest.sh >/dev/virtio-ports/results 2>&1; echo SANDBOX-EXIT:\$? >/dev/virtio-ports/results"
  - poweroff
EOF
    cloud-localds --network-config="$RUN/network-config" "$RUN/seed.img" "$RUN/user-data" "$RUN/meta-data"

    # There is no network by design, so do not wait two minutes for one.
    # Needs systemd 256 or newer in the VM; older releases just start slower.
    local no_wait
    no_wait=$(printf '[Service]\nExecStart=\nExecStart=/usr/bin/true\n' | base64 -w0)

    printf 'Starting the VM (Ubuntu %s, no network card)...\n' "$release"
    : >"$RUN/results.log"
    local status=0
    # In the background, so that Ctrl+C or a stop request ends it at once. If this script
    # is killed, --pdeathsig stops the virtual machine too.
    setpriv --pdeathsig TERM timeout --kill-after=10 "$VM_TIMEOUT_SECONDS" \
        bwrap --unshare-all --die-with-parent --clearenv --setenv PATH /usr/bin \
        --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
        --proc /proc --dev /dev --dev-bind "$KVM" /dev/kvm --tmpfs /tmp --tmpfs /var/tmp \
        --ro-bind "$cache" /cache --bind "$RUN" /run-vm "${mounts[@]}" -- \
        qemu-system-x86_64 -nodefaults -no-user-config -no-reboot -display none \
        -machine q35,accel=kvm -cpu host -smp "$VM_CPUS" -m "$VM_MEMORY_MB" \
        -nic none -sandbox on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny \
        -smbios "type=11,value=io.systemd.credential.binary:systemd.unit-dropin.systemd-networkd-wait-online.service=$no_wait" \
        -device virtio-rng-pci \
        -drive file=/run-vm/system.qcow2,if=none,id=system,format=qcow2 \
        -device virtio-blk-pci,drive=system,bootindex=0 \
        -drive file=/run-vm/seed.img,if=virtio,format=raw,readonly=on \
        -drive file=/run-vm/payload.tar,if=none,id=payload,format=raw,readonly=on \
        -device virtio-blk-pci,drive=payload,serial=payload \
        -drive file=/run-vm/export.img,if=none,id=export,format=raw \
        -device virtio-blk-pci,drive=export,serial=export \
        "${disks[@]}" \
        -serial file:/run-vm/console.log \
        -device virtio-serial-pci -chardev file,id=results,path=/run-vm/results.log \
        -device virtserialport,chardev=results,name=results &
    VM_PID=$!
    printf 'pid=%s\n' "$VM_PID" >>"$RUN/owner"
    wait "$VM_PID" || status=$?
    VM_PID=''

    tr -d '\r' <"$RUN/results.log" >"$RUN/result"
    cp "$RUN/console.log" "$STATE/results/$release-console.log" 2>/dev/null || true
    cp "$RUN/result" "$STATE/results/$release.log"
    cat "$RUN/result"
    [[ "$mode" != run ]] || save_executables
    ((status == 0)) || fail "The VM did not finish normally (status $status). See .work/vm/results/."
    grep -qx 'SANDBOX-EXIT:0' "$RUN/result" || fail "Tests in the VM FAILED."
}

# Copy the executables out of the VM. Only the expected names are taken from the archive.
save_executables() {
    local target="$STATE/results/executables"
    rm -rf -- "$target"
    mkdir -p "$target"
    tar -xf "$RUN/export.img" --no-same-owner -C "$target" "${EXPORTS[@]}" 2>/dev/null \
        || printf 'The VM did not deliver executables.\n'
}

# Find this chat's prepared virtual machine, or make it. Sets KEPT.
# It is a turned-off disk with all packages installed and without project files.
prepare_kept() {
    local release=$1 cache=$2 signature fd
    [[ -n "$CHAT" ]] \
        || fail "--reuse needs to know which chat this is. Set VM_CHAT to a unique name for it."
    KEPT="$STATE/kept/$release-$(printf '%s' "$CHAT" | sha256sum | cut -c1-16)"
    # Made again when the packages, the image or guest.sh changed.
    signature=$({
        cat "$HERE/guest.sh"
        cd "$cache" && find image.qcow2 debs downloads -printf '%p %s %T@\n' | sort
    } | sha256sum | cut -d' ' -f1)
    if [[ -e "$KEPT" ]]; then
        is_ours "$KEPT" || fail "$KEPT has no record that it belongs to this chat. Nothing was changed."
        exec {fd}<"$KEPT/owner"
        flock --shared --nonblock "$fd" && [[ "$KEPT/owner" -ef "/proc/self/fd/$fd" ]] \
            || fail "This chat's kept VM is being deleted. Try again."
        if grep -qxF -- "signature=$signature" "$KEPT/owner"; then
            printf "Using this chat's prepared VM.\n"
            return
        fi
        exec {fd}<&-
        remove_vm "$KEPT" || fail "This chat's kept VM is outdated, but another run is using it. Try again later."
    fi
    printf 'Preparing a VM that this chat can use again...\n'
    new_run
    boot prepare "$release" "$cache"
    printf 'signature=%s\n' "$signature" >>"$RUN/owner"
    find "$RUN" -mindepth 1 ! -name owner ! -name system.qcow2 -delete
    chmod a-w "$RUN/system.qcow2"
    mkdir -p "$STATE/kept"
    # Fails if another run of this chat was faster. The lock moves along with the folder.
    mv -T -- "$RUN" "$KEPT" || fail "Another run of this chat prepared the same VM. Try again."
    RUN=''
}

run_vm() {
    local reuse=no
    if [[ "${1:-}" == --reuse ]]; then
        reuse=yes
        shift
    fi
    local release=${1:-resolute}
    [[ "$release" =~ ^[a-z]+$ ]] || fail "Invalid release name."
    [[ "$(uname -m)" == x86_64 ]] || fail "The VM test supports x86_64 only."
    need qemu-system-x86_64 qemu-img cloud-localds bwrap curl gpgv apt-get tar timeout flock setpriv
    [[ -r "$KVM" && -w "$KVM" ]] || fail "No access to $KVM. Nothing was run."
    make_state
    local cache="$STATE/cache/$release" KEPT=''
    mkdir -p "$cache" "$STATE/results"
    fetch_image "$release" "$cache"
    fetch_packages "$release" "$cache"
    fetch_downloads "$cache"
    [[ "$reuse" == no ]] || prepare_kept "$release" "$cache"

    # Everything the VM writes goes to this folder, which is deleted afterwards.
    new_run
    boot run "$release" "$cache" "$KEPT"
    end_run
    if [[ "$reuse" == yes ]]; then
        printf "All tests in the VM passed. This chat's prepared VM is kept; 'vm.sh delete' removes it.\n"
    else
        printf 'All tests in the VM passed. The VM has been deleted.\n'
    fi
}

delete_kept() {
    [[ -f "$MARKER" ]] || { printf 'Nothing to delete.\n'; return; }
    local vm status=0
    while IFS= read -r -d '' vm; do
        is_ours "$vm" || continue
        if remove_vm "$vm"; then
            printf 'Deleted %s\n' "$vm"
        else
            printf 'vm: %s is in use and was not deleted.\n' "$vm" >&2
            status=1
        fi
    done < <(list_vms)
    ((status == 0)) || exit 1
    printf 'This chat keeps no virtual machine here now.\n'
}

clean() {
    [[ -e "$STATE" ]] || { printf 'Nothing to clean.\n'; return; }
    [[ -f "$MARKER" && ! -L "$STATE" ]] || fail "$STATE was not created by this script. Nothing was deleted."
    lock_state --exclusive || fail "A test VM from .work/vm is still running or being prepared. Nothing was deleted."
    local vm others=()
    while IFS= read -r -d '' vm; do
        is_ours "$vm" || others+=("$vm")
    done < <(list_vms)
    if ((${#others[@]})); then
        printf 'vm: Not made by this chat: %s\n' "${others[@]}" >&2
        fail "Nothing was deleted. If those chats are finished, you can delete these folders yourself."
    fi
    rm -rf -- "$STATE"
    printf 'Deleted %s\n' "$STATE"
}

# Once this script is ending, a second Ctrl+C must not interrupt the clean-up.
trap "trap '' INT TERM HUP; end_run" EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

[[ "$CHAT" =~ ^[A-Za-z0-9._-]*$ ]] || fail "The chat name may contain only letters, digits, dots, - and _."

command=${1:-help}
(($# == 0)) || shift
case "$command" in
    run) run_vm "$@" ;;
    delete) delete_kept ;;
    clean) clean ;;
    help | -h | --help) usage ;;
    *) usage >&2; exit 2 ;;
esac
