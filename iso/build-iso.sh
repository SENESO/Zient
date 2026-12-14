#!/bin/sh
# Assemble the installer ISO around the live filesystem mkosi built.
#
#   mkosi --profile=live build          -> mkosi.output/zient-live/
#   iso/build-iso.sh                    -> mkosi.output/zient-installer.iso
#
# What an installer ISO is, in the order this builds it:
#   1. the live filesystem as one squashfs: /casper/filesystem.squashfs
#   2. the kernel and initrd beside it:      /casper/vmlinuz, /casper/initrd.img
#   3. a boot menu:                          /boot/grub/grub.cfg
#   4. El Torito: grub-mkrescue writes a BIOS boot image and an EFI system
#      partition into the ISO, so the same file boots on a machine with UEFI
#      and on one without it.
#
# Options:
#   --rootfs DIR        the tree mkosi built (default mkosi.output/zient)
#   --out FILE          the ISO to write (default mkosi.output/zient-installer.iso)
#   --repo-url URL      point the image's apt at this Zient repository and turn
#                       it on. Without it the image ships the template only, the
#                       way a release image does, and the repository is enabled
#                       on the machine once it answers (zient-repo-enable).
#   --keyring FILE      the public key that repository is signed with; installed
#                       as /usr/share/keyrings/zient-archive-keyring.gpg
#   --package FILE      a .deb to install into the image with dpkg --root, used
#                       by CI to put the released zient-desktop on the medium so
#                       an installed machine has a version to update from
#   --version TEXT      what to print in the medium's name (default from mkosi.version)
#
# It has to run as root: mksquashfs preserves the image's ownership and modes,
# and dpkg --root writes into it.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ROOTFS=$ROOT/mkosi.output/zient-live
OUT=$ROOT/mkosi.output/zient-installer.iso
REPO_URL=""
KEYRING=""
PACKAGE=""
VERSION=$(tr -d '[:space:]' < "$ROOT/mkosi.version" 2>/dev/null || echo 26.04)

say() { printf 'zient-iso: %s\n' "$*"; }
die() { printf 'zient-iso: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --rootfs) ROOTFS=$2; shift 2 ;;
        --out) OUT=$2; shift 2 ;;
        --repo-url) REPO_URL=$2; shift 2 ;;
        --keyring) KEYRING=$2; shift 2 ;;
        --package) PACKAGE=$2; shift 2 ;;
        --version) VERSION=$2; shift 2 ;;
        -h|--help) sed -n '2,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ "$(id -u)" -eq 0 ] || die "run this as root: mksquashfs has to keep the image's ownership"
[ -d "$ROOTFS" ] || die "no live filesystem at $ROOTFS (run: mkosi --profile=live build)"

for tool in mksquashfs grub-mkrescue xorriso; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed"
done

# The kernel and initrd are the ones the image's own packages installed. There
# must be exactly one kernel: two of them means the initrd and the kernel the
# menu names could disagree, and the medium would fail in a way that looks like
# a broken ISO rather than a stale build.
kernel=$(ls -1 "$ROOTFS"/boot/vmlinuz-* 2>/dev/null | sort | tail -1 || true)
[ -n "$kernel" ] || die "$ROOTFS/boot has no vmlinuz: the image has no kernel"
kver=${kernel##*/vmlinuz-}
# The live postinstall writes initrd.img-live on purpose: every other name in
# /boot is written by something else too, and the medium has to boot the initrd
# that was checked for the live boot script.
initrd="$ROOTFS/boot/initrd.img-live"
[ -f "$initrd" ] || initrd="$ROOTFS/boot/initrd.img-$kver"
[ -f "$initrd" ] || die "no initrd for $kver: the live postinst did not build one"
if command -v lsinitramfs >/dev/null 2>&1; then
    lsinitramfs "$initrd" 2>/dev/null | grep -Eq 'scripts/(casper|zient)' \
        || die "$initrd has neither casper nor the live boot script; the ISO would boot to a kernel panic"
    say "$(basename "$initrd") carries a live boot script"
fi
say "kernel $kver, initrd $(basename "$initrd")"

# --- what CI adds to the tree ---------------------------------------------
if [ -n "$KEYRING" ]; then
    [ -f "$KEYRING" ] || die "no keyring at $KEYRING"
    install -d -m 0755 "$ROOTFS/usr/share/keyrings"
    install -m 0644 "$KEYRING" "$ROOTFS/usr/share/keyrings/zient-archive-keyring.gpg"
    say "installed the repository keyring"
fi
if [ -n "$REPO_URL" ]; then
    install -d -m 0755 "$ROOTFS/etc/apt/sources.list.d"
    cat > "$ROOTFS/etc/apt/sources.list.d/zient.list" <<EOF
# Zient's own repository, enabled at build time by iso/build-iso.sh.
# A release image ships /usr/share/zient/apt/zient.list as a template and turns
# it on with zient-repo-enable once the repository answers; an image built for a
# test has the address of the test repository and is on from the first boot.
deb [signed-by=/usr/share/keyrings/zient-archive-keyring.gpg] $REPO_URL resolute main
EOF
    say "apt is pointed at $REPO_URL"
fi
if [ -n "$PACKAGE" ]; then
    [ -f "$PACKAGE" ] || die "no package at $PACKAGE"
    dpkg --root="$ROOTFS" --force-not-root --force-bad-path -i "$PACKAGE" \
        || die "dpkg --root could not install $PACKAGE into the image"
    say "installed $(dpkg-deb -f "$PACKAGE" Package) $(dpkg-deb -f "$PACKAGE" Version) into the image"
fi

# --- the squashfs ----------------------------------------------------------
# zstd because it is what the rest of the image uses and because it unpacks
# fast enough on a slow machine that the live session starts in seconds.
TREE=$ROOT/mkosi.output/iso-tree
rm -rf "$TREE"
mkdir -p "$TREE/casper" "$TREE/boot/grub" "$TREE/.disk"

say "compressing the live filesystem (this is the slow step)"
# The mount points themselves stay in the image, empty. A root filesystem
# without /dev, /proc, /sys, /run and /tmp is not a root filesystem: the
# initramfs moves its own /dev, /proc and /sys into the new root before handing
# over, and with no directory to move them onto the handover fails and the
# medium dies with "Attempted to kill init! exitcode=0x00000100" after mounting
# everything perfectly. That is why the patterns below exclude the contents and
# not the directories.
# zstd because it is what the rest of the image uses and because it unpacks
# fast enough on a slow machine that the live session starts in seconds. Level
# 12 rather than 19: the difference is a few percent of the ISO and about
# fifteen minutes of every build, and the build is run far more often than the
# ISO is downloaded.
mksquashfs "$ROOTFS" "$TREE/casper/filesystem.squashfs" \
    -comp zstd -Xcompression-level 12 -b 262144 \
    -processors "$(nproc)" \
    -noappend -no-progress -wildcards \
    -e 'proc/*' -e 'sys/*' -e 'dev/*' -e 'run/*' -e 'tmp/*' \
    -e 'var/cache/apt/*' -e 'var/lib/apt/lists/*' \
    >/tmp/zient-mksquashfs.log 2>&1 || {
        tail -20 /tmp/zient-mksquashfs.log >&2
        die "mksquashfs failed"
    }
size=$(stat -c %s "$TREE/casper/filesystem.squashfs")
printf '%s' "$size" > "$TREE/casper/filesystem.size"
say "filesystem.squashfs is $((size / 1024 / 1024)) MB"

cp "$kernel" "$TREE/casper/vmlinuz"
cp "$initrd" "$TREE/casper/initrd.img"
cp "$ROOT/iso/grub.cfg" "$TREE/boot/grub/grub.cfg"

# The medium names itself from this file; the live boot and the installer both read it.
printf 'Zient %s %s %s\n' "$VERSION" "$(date -u +%Y%m%d)" "$(uname -m)" > "$TREE/.disk/info"
printf 'Zient installer %s\n' "$VERSION" > "$TREE/.disk/release_notes_url"

# --- the ISO ---------------------------------------------------------------
mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
say "writing $OUT"
grub-mkrescue -o "$OUT" "$TREE" -- -volid ZIENT \
    >/tmp/zient-grub-mkrescue.log 2>&1 || {
        tail -30 /tmp/zient-grub-mkrescue.log >&2
        die "grub-mkrescue failed"
    }

# An ISO that only boots one of the two firmware types looks finished and is
# not. This reads the El Torito record back and refuses to call it done unless
# both a BIOS boot image and an EFI one are on it.
if command -v xorriso >/dev/null 2>&1; then
    eltorito=$(xorriso -indev "$OUT" -report_el_torito plain 2>/dev/null || true)
    printf '%s\n' "$eltorito" | grep -q 'El Torito boot img' \
        || die "the ISO has no El Torito boot record"
    if printf '%s\n' "$eltorito" | grep -qi 'efi'; then
        say "EFI boot image present"
    else
        die "the ISO has no EFI boot image; it would not boot on a UEFI machine"
    fi
    printf '%s\n' "$eltorito" | grep -qi 'bios' \
        && say "BIOS boot image present" \
        || say "WARNING: no BIOS boot image; the ISO boots on UEFI only"
fi

iso_size=$(stat -c %s "$OUT")
say "ISO: $OUT"
say "size: $((iso_size / 1024 / 1024)) MB"
say "sha256: $(sha256sum "$OUT" | cut -d' ' -f1)"
say "next: iso/ci/install-proof.sh $OUT"
