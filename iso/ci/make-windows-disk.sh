#!/bin/sh
# Build a disk that already has Windows on it, for the installer to install
# next to.
#
#   iso/ci/make-windows-disk.sh mkosi.output/windows.img
#
# The layout is what a real Windows 11 machine has: an EFI system partition,
# Microsoft's reserved partition, and an NTFS volume with Windows' own files on
# it. The rest of the disk is left unallocated, which is the space the installer
# has to find and use without touching anything before it.
#
# The files are a stand-in, not a Windows installation: there is no Windows
# kernel here to boot. What this proves is the part Zient is responsible for -
# that the installer does not reformat, move or overwrite the Windows partitions
# and that it leaves the Windows boot entry alone - and that is decided by the
# partition table and the files on the NTFS volume, both of which are real.
set -eu

IMAGE=${1:?pass the image to write}
SIZE=${SIZE:-30G}
MARKER="ZIENT-WINDOWS-MARKER"
CONTENT="windows partition untouched"

say() { printf 'zient-windows-disk: %s\n' "$*"; }
die() { printf 'zient-windows-disk: %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run as root: this partitions and formats a disk"
command -v parted >/dev/null 2>&1 || die "parted is not installed"
command -v mkfs.vfat >/dev/null 2>&1 || die "mkfs.vfat is not installed (dosfstools)"
command -v mkntfs >/dev/null 2>&1 || die "mkntfs is not installed (ntfs-3g)"

rm -f "$IMAGE"
truncate -s "$SIZE" "$IMAGE"

# GPT with Windows' own partition types, and 12 GB of NTFS in the middle of a
# 30 GB disk: the installer then has about 17 GB of unallocated space to put
# Zient in, which is more than it asks for.
parted -s "$IMAGE" \
    mklabel gpt \
    mkpart ESP fat32 1MiB 101MiB \
    set 1 esp on \
    mkpart MSR 101MiB 117MiB \
    mkpart Windows ntfs 117MiB 12GiB

LOOP=$(losetup -Pf --show "$IMAGE")
trap 'losetup -d "$LOOP" 2>/dev/null || true' EXIT INT TERM
sleep 2

mkfs.vfat -F32 -n SYSTEM "${LOOP}p1" >/dev/null
# Microsoft reserved: no filesystem, that is the point of it.
mkntfs -f -F -L Windows "${LOOP}p3" >/dev/null 2>&1 || mkntfs -f -L Windows "${LOOP}p3" >/dev/null

# The EFI partition gets Windows' boot manager and BCD, which is what an
# installer or a boot-menu generator looks for when it decides whether there is
# another operating system on this disk.
ESP=$(mktemp -d)
mount "${LOOP}p1" "$ESP"
mkdir -p "$ESP/EFI/Microsoft/Boot" "$ESP/EFI/BOOT"
printf 'stand-in for Windows boot manager\n' > "$ESP/EFI/Microsoft/Boot/bootmgfw.efi"
printf 'stand-in for the Windows boot configuration database\n' > "$ESP/EFI/Microsoft/Boot/BCD"
umount "$ESP"
rmdir "$ESP"

# The NTFS volume, with the files a boot-menu generator checks for and one file
# that says whether anything ever wrote to this volume.
VOLUME=$(mktemp -d)
mounted=0
for fstype in ntfs3 ntfs-3g; do
    if mount -t "$fstype" "${LOOP}p3" "$VOLUME" 2>/dev/null; then
        mounted=1
        say "mounted the Windows volume with $fstype"
        break
    fi
done
[ "$mounted" = "1" ] || die "could not mount the NTFS volume to fill it"

mkdir -p "$VOLUME/Windows/System32/config" "$VOLUME/Windows/Boot/EFI" "$VOLUME/Users/Windows/Desktop"
printf 'stand-in for the Windows loader\n' > "$VOLUME/bootmgr"
printf 'stand-in for the Windows registry hive\n' > "$VOLUME/Windows/System32/config/SYSTEM"
printf '%s: %s\n' "$MARKER" "$CONTENT" > "$VOLUME/$MARKER.txt"
printf 'the Windows volume still has its files after Zient was installed next to it\n' \
    > "$VOLUME/Users/Windows/Desktop/readme.txt"
sync
umount "$VOLUME"
rmdir "$VOLUME"

losetup -d "$LOOP"
trap - EXIT INT TERM

say "disk: $IMAGE"
say "layout:"
parted -s "$IMAGE" unit MiB print
say "the marker the installer must leave alone: /$MARKER.txt on the NTFS volume"
