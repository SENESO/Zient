# The capture's autostart entries, which a release image does not have

Two entries that open the store at 20 seconds and a file manager at 30, so a
photograph always has something on screen. They live here rather than in
`mkosi.extra` because a window that opens by itself on someone's machine is
exactly the kind of bug that makes a system feel untrustworthy: the CI build
copies them in, a release build never sees them.

They also check the qemu marker (`-fw_cfg name=opt/zient/capture,string=1`, set
by `tools/run-vm.sh --capture`) and exit without it, so even a CI image only
opens them when the host asked for a capture.

`tests/test_capture_autostart.py` asserts both halves: that the image tree has
no such entry, and that the workflow installs them before building.
