#!/bin/sh
# Boot the built image in a VM, on a host that can run one.
#
# It boots a guest in CI on every push (see .github/workflows/build-image.yml),
# and it has to work on a machine that cannot: everything it needs is checked
# before starting, so a host without KVM says so in one line instead of
# half-booting.
#
#   tools/run-vm.sh --image mkosi.output/zient_26.04.raw
#   tools/run-vm.sh --image ... --screenshot 1-desktop.png
#   tools/run-vm.sh --image ... --headless      no window, no VNC, for CI
#   tools/run-vm.sh --image ... --allow-tcg     run without KVM (about 10x slower)
#
# A guest wants 4 GB: GNOME Shell with the overview open is not happy below it.
# The disk needs 60 GB free on the host, half of it for the image and half for
# the guest's own writes.
set -eu

IMAGE=""
MEMORY=4096
CPUS=2
DISPLAY_BACKEND=gtk
HEADLESS=0
ALLOW_TCG=0
SCREENSHOT=""
MONITOR=""
QMP=""
CONSOLE=""
CONSOLE_SOCKET=""
SHARE=""
CAPTURE=0

say() { printf 'zient: %s\n' "$*"; }
die() { printf 'zient: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --image) IMAGE=$2; shift 2 ;;
        --memory) MEMORY=$2; shift 2 ;;
        --cpus) CPUS=$2; shift 2 ;;
        --display) DISPLAY_BACKEND=$2; shift 2 ;;
        --headless) HEADLESS=1; DISPLAY_BACKEND=none; shift ;;
        --allow-tcg) ALLOW_TCG=1; shift ;;
        --screenshot) SCREENSHOT=$2; shift 2 ;;
        --monitor) MONITOR=$2; shift 2 ;;
        --qmp) QMP=$2; shift 2 ;;
        --console) CONSOLE=$2; shift 2 ;;
        --console-socket) CONSOLE_SOCKET=$2; shift 2 ;;
        --share) SHARE=$2; shift 2 ;;
        --capture) CAPTURE=1; shift ;;
        -h|--help) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ -n "$IMAGE" ] || die "pass --image mkosi.output/<name>.raw"
[ -f "$IMAGE" ] || die "no such image: $IMAGE (run tools/build-image.sh first)"

command -v qemu-system-x86_64 >/dev/null 2>&1 \
    || die "qemu is not installed: apt install qemu-system-x86 qemu-utils"

ACCEL="-enable-kvm"
if [ ! -e /dev/kvm ]; then
    if [ "$ALLOW_TCG" -eq 1 ]; then
        say "WARNING: no /dev/kvm, so the guest runs emulated and about ten times slower"
        ACCEL="-accel tcg"
    else
        die "no /dev/kvm: this host cannot run a guest with KVM. On Windows, WSL2 needs nested virtualisation on (wslconfig: [wsl2] nestedVirtualization=true) and Windows 11. Pass --allow-tcg to run emulated."
    fi
else
    [ -r /dev/kvm ] && [ -w /dev/kvm ] || die "/dev/kvm is not readable and writable by $(id -un): add yourself to the kvm group"
fi

available_mb=$(awk '/^MemAvailable:/ {printf "%d", $2/1024}' /proc/meminfo)
need_mb=$((MEMORY + 1024))
[ "$available_mb" -ge "$need_mb" ] \
    || die "need ${need_mb} MB available (${MEMORY} for the guest plus 1 GB for the host), this has ${available_mb} MB"

free_gb=$(df -Pk "$(dirname "$IMAGE")" | awk 'NR==2 {printf "%d", $4/1024/1024}')
[ "$free_gb" -ge 20 ] || die "need 20 GB free next to the image for the guest's writes, this has ${free_gb} GB"

# The image boots through shim and grub, so it is UEFI and it is Secure Boot
# capable. Without OVMF there is no firmware to boot it with.
OVMF_CODE=""
for candidate in /usr/share/OVMF/OVMF_CODE_4M.secboot.fd \
                 /usr/share/OVMF/OVMF_CODE.secboot.fd \
                 /usr/share/edk2/ovmf/OVMF_CODE.fd \
                 /usr/share/qemu/OVMF.fd; do
    [ -f "$candidate" ] && { OVMF_CODE=$candidate; break; }
done
[ -n "$OVMF_CODE" ] || die "no OVMF firmware found: apt install ovmf"

VARS=$(mktemp /tmp/zient-vars.XXXXXX.fd)
cp "$(dirname "$OVMF_CODE")/OVMF_VARS_4M.fd" "$VARS" 2>/dev/null \
    || cp "$(dirname "$OVMF_CODE")/OVMF_VARS.fd" "$VARS" 2>/dev/null \
    || die "no OVMF vars template next to $OVMF_CODE"

[ -n "$MONITOR" ] || MONITOR=$(mktemp -u /tmp/zient-monitor.XXXXXX.sock)

say "booting $IMAGE with ${MEMORY} MB, ${CPUS} cpus, $OVMF_CODE"
say "monitor socket: $MONITOR"
say "screenshot of the running guest: tools/vm-screenshot.sh $MONITOR out.png"

if [ "$HEADLESS" -eq 1 ]; then
    # No GL, no window. The picture has to come out of the monitor's screendump,
    # and a virtio-gpu scanout comes back blank through it, which looks exactly
    # like a guest that never booted. Standard VGA (bochs) is the device
    # screendump is written against, so headless uses that and keeps the
    # resolution up with vgamem.
    GRAPHICS="-vga std -display none -vnc none"
    CPU_MODEL=max
else
    GRAPHICS="-vga none -device virtio-vga-gl -display $DISPLAY_BACKEND"
    CPU_MODEL=host
fi

# The guest's ttyS0. A plain file is write-only, which is enough to read a
# boot log and useless for running anything; a socket is both, because a
# chardev can log to a file and be connected to at the same time. That is what
# tools/vm-console.py talks to.
SERIAL=""
if [ -n "$CONSOLE_SOCKET" ] && [ -n "$CONSOLE" ]; then
    SERIAL="-chardev socket,id=console0,path=$CONSOLE_SOCKET,server=on,wait=off,logfile=$CONSOLE -serial chardev:console0"
elif [ -n "$CONSOLE_SOCKET" ]; then
    SERIAL="-chardev socket,id=console0,path=$CONSOLE_SOCKET,server=on,wait=off -serial chardev:console0"
elif [ -n "$CONSOLE" ]; then
    SERIAL="-serial file:$CONSOLE"
fi

# A directory the guest can write and the host can read. This is how the
# screenshots, the clip and the stage markers come out of the guest: the guest
# writes them into the share, and they are on the host the moment they are
# written. No login, no typed command, nothing that can silently fail to start.
SHARED=""
if [ -n "$SHARE" ]; then
    mkdir -p "$SHARE"
    chmod 0777 "$SHARE"
    SHARE=$(cd "$SHARE" && pwd)
    SHARED="-virtfs local,path=$SHARE,mount_tag=zientshare,security_model=none,multidevs=remap"
    say "shared directory: $SHARE (mount_tag zientshare)"
fi

# The image carries two autostart entries that open the store and a file manager
# so a photograph always has something on screen. They check this marker and do
# nothing without it, so a machine someone is using never sees them.
CAPTURE_FLAG=""
if [ "$CAPTURE" -eq 1 ]; then
    CAPTURE_FLAG="-fw_cfg name=opt/zient/capture,string=1 -smbios type=1,serial=ZIENT-CAPTURE"
    say "this boot is a capture: the guest's autostart entries will open windows"
fi

# The control socket, separate from the monitor. The monitor is where commands
# are typed; this is where a program asks questions, and the one that matters
# here is `query-mice`: the pointer's absolute position, which is how the
# capture proves a move landed before it clicks. The monitor cannot answer that.
QMP_ARG=""
if [ -n "$QMP" ]; then
    QMP_ARG="-qmp unix:$QMP,server=on,wait=off"
    say "qmp socket: $QMP"
fi

say "graphics: $GRAPHICS"
if [ -n "$CONSOLE" ]; then
    say "guest console log: $CONSOLE"
fi
if [ -n "$CONSOLE_SOCKET" ]; then
    say "guest console socket: $CONSOLE_SOCKET"
fi

# shellcheck disable=SC2086
set -- $ACCEL -machine q35 -cpu "$CPU_MODEL" -smp "$CPUS" -m "$MEMORY" \
       -drive "if=pflash,format=raw,readonly=on,file=$OVMF_CODE" \
       -drive "if=pflash,format=raw,file=$VARS" \
       -drive "file=$IMAGE,format=raw,if=virtio,cache=writeback" \
       -netdev user,id=net0 -device virtio-net-pci,netdev=net0 \
       $GRAPHICS \
       $SERIAL \
       $SHARED \
       $CAPTURE_FLAG \
       -monitor "unix:$MONITOR,server,nowait" \
       $QMP_ARG

if [ -n "$SCREENSHOT" ]; then
    # Boot, give the desktop time to come up, take one picture, stay running.
    ( sleep 90; "$(dirname "$0")/vm-screenshot.sh" --wait 20 --retry 12 "$MONITOR" "$SCREENSHOT" ) &
fi

exec qemu-system-x86_64 "$@"
