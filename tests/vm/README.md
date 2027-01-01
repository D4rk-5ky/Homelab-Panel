# Virtual machine tests

An optional second check with the real packages. The simulated tests in `tests/` do not need it.

| Command | What it does |
|---|---|
| `tests/vm/vm.sh run` | All tests in a new Ubuntu 26.04 (`resolute`) virtual machine |
| `tests/vm/vm.sh run --reuse` | The same tests, in a clean copy of a prepared virtual machine that this chat keeps |
| `tests/vm/vm.sh delete` | Deletes the virtual machines that this chat kept |
| `tests/vm/vm.sh clean` | Deletes `.work/vm/`, unless a virtual machine is in use or another chat keeps one there |

It does not need root and installs nothing on your computer. If a required program is missing, it says so and stops.

## What is covered

- ShellCheck on every shell script.
- The simulated tests.
- The same tests with the real packages: Flask 3.1.3 and Paho MQTT 2.1.0, and the oldest supported Flask 3.0.0 with Paho MQTT 1.6.1.
- `dashboard_browser.cjs`: the web page with Waitress in Chromium.
- A build of both executables. They are copied to `.work/vm/results/executables/`.
- `test_executables.py`: the new executables and the ones in `executables/`.

After a change in the program, run the tests, copy the four new files to `executables/linux-x86_64/`, and run the tests again. The last check fails until the executables belong to the current version.

## Limits

- There is no real broker, Home Assistant, device or power action. A small test broker inside the virtual machine answers.
- systemd does not start the example services; a simulated test checks only their paths.
- Only x86_64 is built and tested, not the Raspberry Pi.

## Isolation

- The virtual machine has no network card.
- It gets a copy of the project and cannot write to the original.
- Its disks are image files. They are deleted after every run, also after Ctrl+C.
- The QEMU process can see only the virtual machine's own files, the system's programs (read-only) and `/dev/kvm`. This uses `bwrap`; no container service is used.

## Who may use and delete what

A kept virtual machine belongs to the chat that made it. Claude Code identifies the chat by itself; elsewhere, set `VM_CHAT` to a unique name. A chat only uses and deletes its own virtual machines, and nothing outside this project's `.work/vm/` is ever looked at, stopped or changed.

After a forced kill (`kill -9`) of the script its virtual machine stops too, but its folder `run.*` remains until the same chat uses `delete` or `clean`.

## What is created

Everything is in `.work/vm/` in the project folder, which Git ignores and release archives must leave out: `cache/` (the Ubuntu image and packages, more than 1 GB), `results/`, `kept/`, `tmp/` and `run.*/`.

The only network use is the download on the first run, from `cloud-images.ubuntu.com`, `archive.ubuntu.com`, `files.pythonhosted.org` and `storage.googleapis.com`. Signatures and checksums are verified.

## Requirements

`qemu-system-x86_64`, `qemu-img`, `cloud-localds`, `bwrap`, `curl`, `gpgv` and `apt-get`, read and write access to `/dev/kvm`, an x86_64 Ubuntu computer, 2 GB of free memory and about 6 GB of disk space.
