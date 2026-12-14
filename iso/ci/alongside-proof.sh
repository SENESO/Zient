#!/bin/sh
# Install Zient next to a disk that already has Windows on it, and prove the
# Windows partitions came out the other side untouched.
#
#   iso/ci/alongside-proof.sh --iso mkosi.output/zient-installer.iso
#
# The disk this starts with is built by iso/ci/make-windows-disk.sh: an EFI
# system partition, Microsoft's reserved partition, an NTFS volume with Windows'
# files on it, and unallocated space after them. The installer is driven to the
# third path on the partition screen - install alongside what is already there -
# and the proof is what the installed system can still see afterwards:
#
#   * the NTFS volume still has its files, including a marker file written
#     before the install, read back from inside the installed system
#   * the partition table still has the Windows partitions at the same places
#   * the boot menu still offers Windows
#
# A photo of each of those, taken on the installed machine, is the evidence.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
VMCTL="python3 $HERE/vmctl.py"

ISO=""
OUT=$ROOT/screenshots
DISK=""
FULLNAME="Zient User"
USERNAME="zientuser"
PASSWORD="zient2026"

say() { printf '\n=== %s  %s\n' "$(date -u +%H:%M:%S)" "$*"; }
die() { printf '\n!!! %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --iso) ISO=$2; shift 2 ;;
        --out) OUT=$2; shift 2 ;;
        --disk) DISK=$2; shift 2 ;;
        -h|--help) sed -n '2,22p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done
[ -n "$ISO" ] || die "pass --iso"
[ -f "$ISO" ] || die "no ISO at $ISO"
mkdir -p "$OUT"
# Absolute from here on: the HTTP server and the guests run from other
# directories, and a relative path stops meaning the same place after a cd.
OUT=$(cd "$OUT" && pwd)
DISK=${DISK:-$ROOT/mkosi.output/alongside.img}

say "building the disk that already has Windows on it"
"$HERE/make-windows-disk.sh" "$DISK" | tee "$OUT/alongside-disk.txt"

parted -s "$DISK" unit MiB print > "$OUT/alongside-partitions-before.txt"
cat "$OUT/alongside-partitions-before.txt"

QMP=$OUT/qmp-alongside.sock
shot() { $VMCTL shot --qmp "$QMP" --out "$OUT/$1" --retry 3 --wait 3 || say "WARNING: $1 did not draw"; }
cleanup() { [ -S "$QMP" ] && $VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true; }
trap cleanup EXIT INT TERM

say "booting the installer against the Windows disk"
$VMCTL start --iso "$ISO" --disk "$DISK" --qmp "$QMP" --serial "$OUT/serial-alongside.log" \
    --memory 4096 --cpus 2 --log "$OUT/qemu-alongside.log"
sleep 20
$VMCTL wait-text --qmp "$QMP" --text "Next" --timeout 1500 --wait 10 \
    || { $VMCTL ocr --qmp "$QMP" > "$OUT/failed-alongside-welcome.txt" 2>&1 || true; die "no installer"; }
shot 20-alongside-welcome.png

say "through the first three screens"
for step in locale keyboard; do
    $VMCTL clicktext --qmp "$QMP" --text "Next" --retry 24 --wait 5 || die "stuck before the disk screen"
    sleep 2
    shot "21-alongside-$step.png"
done

say "the disk screen: install alongside Windows"
$VMCTL clicktext --qmp "$QMP" --text "Next" --retry 24 --wait 5 || die "stuck before the disk screen"
sleep 3
shot 22-alongside-disk-screen.png
# The third path. If the installer does not offer it, this is where the run
# stops and says so, with the screen it was looking at attached.
$VMCTL clicktext --qmp "$QMP" --text "alongside" --retry 6 --wait 3 || {
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-alongside-choice.txt" 2>&1 || true
    die "the installer did not offer 'install alongside'; see failed-alongside-choice.txt"
}
sleep 3
shot 23-alongside-selected.png

say "next through the alongside page and the account"
$VMCTL clicktext --qmp "$QMP" --text "Next" --retry 24 --wait 5 || die "stuck on the alongside page"
sleep 3
shot 24-alongside-space.png

fill() {
    label=$1
    text=$2
    for dx in 220 120 320 40; do
        $VMCTL clicktext --qmp "$QMP" --text "$label" --dx "$dx" --retry 3 --wait 2 >/dev/null 2>&1 || continue
        $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
        $VMCTL type --qmp "$QMP" --text "$text"
        sleep 1
        if $VMCTL ocr --qmp "$QMP" 2>/dev/null | grep -qi -- "$text"; then
            FIELD_DX=$dx
            return 0
        fi
    done
    die "could not type into '$label'"
}

FIELD_DX=""
fill_secret() {
    label=$1
    text=$2
    for dx in ${FIELD_DX:-220} 220 120 320 40; do
        $VMCTL clicktext --qmp "$QMP" --text "$label" --dx "$dx" --retry 3 --wait 2 >/dev/null 2>&1 || continue
        $VMCTL key --qmp "$QMP" --keys ctrl,a >/dev/null 2>&1 || true
        $VMCTL type --qmp "$QMP" --text "$text"
        sleep 1
        return 0
    done
    die "could not find the field for '$label'"
}
fill "name" "$FULLNAME"
fill_secret "Password" "$PASSWORD"
fill_secret "Confirm" "$PASSWORD"
shot 25-alongside-account.png

$VMCTL clicktext --qmp "$QMP" --text "Next" --retry 24 --wait 5 || die "stuck on the account page"
sleep 3
shot 26-alongside-summary.png

say "installing"
$VMCTL clicktext --qmp "$QMP" --text "Install" --retry 24 --wait 5 || die "no Install button"
sleep 3
$VMCTL clicktext --qmp "$QMP" --text "Install" --retry 3 --wait 3 >/dev/null 2>&1 || true
sleep 5
shot 27-alongside-installing.png

$VMCTL wait-text --qmp "$QMP" --text "Done" --timeout 2400 --wait 15 || {
    $VMCTL ocr --qmp "$QMP" > "$OUT/failed-alongside-finished.txt" 2>&1 || true
    die "the alongside install never finished"
}
shot 28-alongside-finished.png
$VMCTL clicktext --qmp "$QMP" --text "Done" --retry 6 --wait 4 >/dev/null 2>&1 || true
sleep 20
$VMCTL quit --qmp "$QMP" >/dev/null 2>&1 || true
sleep 5

# --- what the disk looks like now -----------------------------------------
parted -s "$DISK" unit MiB print > "$OUT/alongside-partitions-after.txt"
say "partition table after the install"
cat "$OUT/alongside-partitions-after.txt"

# --- and what the installed system can see --------------------------------
say "booting the installed system next to Windows"
QMP2=$OUT/qmp-alongside-installed.sock
$VMCTL start --disk "$DISK" --qmp "$QMP2" --serial "$OUT/serial-alongside-installed.log" \
    --memory 4096 --cpus 2 --log "$OUT/qemu-alongside-installed.log"
QMP=$QMP2
trap cleanup EXIT INT TERM

waited=0
until [ "$waited" -ge 600 ]; do
    if $VMCTL shot --qmp "$QMP" --out "$OUT/29-alongside-booting.png" --retry 1 --wait 0 --min-colours 400 >/dev/null 2>&1; then break; fi
    sleep 15
    waited=$((waited + 15))
done
[ "$waited" -lt 600 ] || die "the installed system never drew a desktop"
sleep 20
$VMCTL ocr --qmp "$QMP" > "$OUT/29-alongside-session-check.txt" 2>&1 || true
if grep -qi "sign in\|password\|log in" "$OUT/29-alongside-session-check.txt"; then
    say "a login screen is up; signing in"
    $VMCTL type --qmp "$QMP" --text "$PASSWORD"
    sleep 1
    $VMCTL key --qmp "$QMP" --keys ret
    sleep 15
fi
shot 29-alongside-desktop.png

say "the disk, and Windows' files, read from inside the installed system"
$VMCTL key --qmp "$QMP" --keys esc >/dev/null 2>&1 || true
sleep 1
$VMCTL key --qmp "$QMP" --keys meta_l
sleep 3
$VMCTL type --qmp "$QMP" --text "terminal"
sleep 2
$VMCTL key --qmp "$QMP" --keys ret
sleep 8

run() { $VMCTL type --qmp "$QMP" --text "$1"; sleep 1; $VMCTL key --qmp "$QMP" --keys ret; sleep "$2"; }

run "lsblk -o NAME,SIZE,FSTYPE,LABEL" 3
shot 30-alongside-partitions-in-guest.png

run "sudo -n true 2>/dev/null && echo root-ok" 2
run "udisksctl mount -b /dev/vda3" 4
run "cat /run/media/*/ZIENT-WINDOWS-MARKER.txt" 3
shot 31-alongside-windows-files.png

run "grep -i -A2 windows /boot/grub/grub.cfg | head -8" 3
shot 32-alongside-grub-windows-entry.png

say "done"
