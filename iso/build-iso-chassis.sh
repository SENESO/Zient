#!/bin/sh
# Assemble the installer ISO on Ubuntu's own live-boot chassis.
#
#   mkosi --profile=live build          -> mkosi.output/zient-live/
#   iso/build-iso-chassis.sh            -> mkosi.output/zient-installer.iso
#
# This is the other way to build the medium, and it exists because the first way
# did not work. iso/build-iso.sh builds the whole boot chain itself: grub, an
# initrd of our own, and a mountroot script that mounts the squashfs. That chain
# is the part of an installer nobody sees and everybody depends on, and it cost
# three runs to a kernel panic and a fourth to a hang before the medium reached
# the installer at all.
#
# Ubuntu ships that chain already built and tested on millions of machines: a
# casper initrd, a vmlinuz, an El Torito layout and a menu. Here the ISO is
# Ubuntu's, byte for byte, except for four files:
#
#   /casper/filesystem.squashfs   ours - the Zient live filesystem
#   /casper/filesystem.size       ours - its size, so casper knows what to read
#   /boot/grub/grub.cfg           ours - the menu says Zient and keeps a serial console
#   /.disk/info                   ours - the medium names itself Zient
#
# So the only thing this project builds here is the filesystem, which is the
# thing that is actually ours.
#
# Which Ubuntu image is the chassis matters, and it is Kubuntu 26.04.1 rather
# than the Ubuntu desktop image of the same release. 26.04's own desktop, server
# and Xubuntu images no longer carry a /casper/filesystem.squashfs: they carry
# /casper/install-sources.yaml and a stack of layered squashfs files that the
# installer assembles, so there is no single file to put our filesystem in.
# Kubuntu 26.04.1 is built from the same 26.04 archive and the same kernel, and
# still ships the classic single /casper/filesystem.squashfs with casper's own
# initrd - and it ships Calamares, the installer this medium runs.
#
# Options:
#   --rootfs DIR        the tree mkosi built (default mkosi.output/zient-live)
#   --out FILE          the ISO to write (default mkosi.output/zient-installer.iso)
#   --chassis FILE      use this Ubuntu ISO instead of downloading one
#   --chassis-url URL   where to get it (default the 26.04.1 desktop image)
#   --work DIR          where the download and the squashfs go (default: the
#                       writable directory with the most free space)
#   --repo-url URL      point the image's apt at this Zient repository and turn
#                       it on (same meaning as in iso/build-iso.sh)
#   --keyring FILE      the public key that repository is signed with
#   --package FILE      a .deb to install into the image
#   --version TEXT      what the medium calls itself (default from mkosi.version)
#
# It has to run as root, for the same reason iso/build-iso.sh does.
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ROOTFS=$ROOT/mkosi.output/zient-live
OUT=$ROOT/mkosi.output/zient-installer.iso
CHASSIS=""
CHASSIS_URL="https://cdimage.ubuntu.com/kubuntu/releases/26.04/release/kubuntu-26.04.1-desktop-amd64.iso"
WORK=""
REPO_URL=""
KEYRING=""
PACKAGE=""
VERSION=$(tr -d '[:space:]' < "$ROOT/mkosi.version" 2>/dev/null || echo 26.04)

say() { printf 'zient-chassis: %s\n' "$*"; }
die() { printf 'zient-chassis: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
    case $1 in
        --rootfs) ROOTFS=$2; shift 2 ;;
        --out) OUT=$2; shift 2 ;;
        --chassis) CHASSIS=$2; shift 2 ;;
        --chassis-url) CHASSIS_URL=$2; shift 2 ;;
        --work) WORK=$2; shift 2 ;;
        --repo-url) REPO_URL=$2; shift 2 ;;
        --keyring) KEYRING=$2; shift 2 ;;
        --package) PACKAGE=$2; shift 2 ;;
        --version) VERSION=$2; shift 2 ;;
        -h|--help) sed -n '2,40p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ "$(id -u)" -eq 0 ] || die "run this as root: mksquashfs has to keep the image's ownership"
[ -d "$ROOTFS" ] || die "no live filesystem at $ROOTFS (run: mkosi --profile=live build)"

# The package list the live tree was built from, with every name resolved, before
# anything else is written: a name the archive does not have is a message here
# instead of "E: Unable to locate package" ten minutes into the image build.
"$ROOT/tools/package-list.py" --profile live \
    || die "the live tree's package list names something the archive does not have, or is empty"
for tool in mksquashfs xorriso curl sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || die "$tool is not installed"
done

# --- where to work ---------------------------------------------------------
# The chassis is a 6 GB download and the ISO written from it is another 6 GB,
# and a full disk fails in the middle of writing the output, which looks like a
# broken ISO. So the work goes wherever there is room, and the room is checked
# before anything starts.
if [ -z "$WORK" ]; then
    WORK=""
    best=0
    for d in /mnt /var/tmp /tmp "$ROOT/mkosi.output"; do
        [ -d "$d" ] && [ -w "$d" ] || continue
        avail=$(df -Pm "$d" | awk 'NR==2 {print $4}')
        if [ "${avail:-0}" -gt "$best" ]; then best=$avail; WORK=$d; fi
    done
    [ -n "$WORK" ] || die "no writable directory to work in"
fi
mkdir -p "$WORK"
avail=$(df -Pm "$WORK" | awk 'NR==2 {print $4}')
say "working in $WORK ($((avail / 1024)) GB free)"
[ "${avail:-0}" -ge 16000 ] || die "not enough room in $WORK: need 16 GB for the chassis and the ISO, have $((avail / 1024)) GB"

# --- the chassis -----------------------------------------------------------
if [ -z "$CHASSIS" ]; then
    CHASSIS=$WORK/$(basename "$CHASSIS_URL")
    if [ ! -f "$CHASSIS" ]; then
        say "downloading $(basename "$CHASSIS_URL")"
        curl -fL --retry 3 --retry-delay 5 --progress-bar -o "$CHASSIS.part" "$CHASSIS_URL" \
            || die "could not download $CHASSIS_URL"
        mv "$CHASSIS.part" "$CHASSIS"
    else
        say "using the chassis already at $CHASSIS"
    fi
fi
[ -f "$CHASSIS" ] || die "no chassis at $CHASSIS"

# An ISO that downloads short and boots half way is the worst kind of failure to
# diagnose, so it is compared against the checksum Ubuntu publishes beside it.
sums=$(dirname "$CHASSIS_URL")/SHA256SUMS
want=$(curl -fsL --retry 2 "$sums" 2>/dev/null | awk -v f="$(basename "$CHASSIS")" '$2 == f || $2 == "*"f {print $1}' | head -1 || true)
if [ -n "$want" ]; then
    got=$(sha256sum "$CHASSIS" | cut -d' ' -f1)
    [ "$got" = "$want" ] || die "the chassis does not match Ubuntu's checksum: want $want, have $got"
    say "chassis matches Ubuntu's SHA256"
else
    say "WARNING: no checksum to compare the chassis against"
fi

# What the chassis carries, so a missing /casper is a message and not a puzzle.
xorriso -indev "$CHASSIS" -find /casper -maxdepth 1 -exec lsdl -- 2>/dev/null | sed 's/^/zient-chassis:   /' || true
xorriso -indev "$CHASSIS" -find /casper/filesystem.squashfs -exec report_lba -- 2>/dev/null >/dev/null \
    || die "$CHASSIS has no /casper/filesystem.squashfs; it is not a casper medium and cannot carry ours"
# The live session runs the chassis's kernel, not the one in our tree, so the
# modules in our tree have to be the ones for that kernel - otherwise the
# session boots and cannot load a driver. The versions are printed and compared
# here rather than discovered from a black screen later.
# The extract used to end in `|| true` and the whole comparison below sat inside
# `if [ -f ... ]`, so an extract that failed skipped the check and the build
# passed. That is the same fault as the grep that printed "chassis kernel:
# unknown" for a day: a check that cannot read its input must stop the build.
xorriso -osirrox on -indev "$CHASSIS" -extract /casper/vmlinuz "$WORK/chassis-vmlinuz" 2>/dev/null \
    || die "cannot extract /casper/vmlinuz from $CHASSIS, so the kernel the medium boots cannot be read and the module check would compare nothing"
[ -f "$WORK/chassis-vmlinuz" ] \
    || die "xorriso reported success but $WORK/chassis-vmlinuz is not there; the module check would compare nothing"
if [ -f "$WORK/chassis-vmlinuz" ]; then
    # `file` reads the version out of the kernel's own boot header. The grep
    # below reads the same string out of the compressed image, and on the pinned
    # chassis it finds nothing, so every run printed "chassis kernel: unknown"
    # and this check compared nothing at all. The medium then booted a kernel
    # whose modules were not in our filesystem: the live session could not load
    # nls_iso8859-1 to mount a vfat EFI partition, or 9p for the capture share,
    # and both looked like unrelated faults for a day. A version that cannot be
    # read is now a failed build, not a warning nobody sees.
    cver=$(file -b "$WORK/chassis-vmlinuz" 2>/dev/null | sed -n 's/.*version \([^ ]*\).*/\1/p')
    [ -n "$cver" ] || cver=$(grep -a -o 'Linux version [^ ]*' "$WORK/chassis-vmlinuz" | head -1 | sed 's/^Linux version //')
    say "chassis kernel: ${cver:-unknown}"
    say "modules in the tree: $(ls -1 "$ROOTFS/lib/modules" 2>/dev/null | tr '\n' ' ')"
    [ -n "$cver" ] || die "cannot read the chassis kernel's version, so the tree's modules cannot be checked against it"
    if [ -d "$ROOTFS/lib/modules/$cver" ]; then
        say "the tree carries modules for $cver"
    else
        die "the tree has no /lib/modules/$cver: the medium would boot the chassis kernel and could not load a single module from our filesystem. Add linux-modules-$cver to mkosi.conf.d/10-packages-base.conf."
    fi
fi

say "chassis menu, as Ubuntu ships it:"
xorriso -osirrox on -indev "$CHASSIS" -extract /boot/grub/grub.cfg "$WORK/chassis-grub.cfg" 2>/dev/null \
    && sed -n '1,40p' "$WORK/chassis-grub.cfg" | sed 's/^/zient-chassis:   /' || true

# --- what CI adds to the tree ---------------------------------------------
# The same three steps as iso/build-iso.sh, and deliberately a copy of them: the
# two builders have to agree about what a Zient image contains, and a shared
# function would hide the moment they stop agreeing.
if [ -n "$KEYRING" ]; then
    [ -f "$KEYRING" ] || die "no keyring at $KEYRING"
    install -d -m 0755 "$ROOTFS/usr/share/keyrings"
    install -m 0644 "$KEYRING" "$ROOTFS/usr/share/keyrings/zient-archive-keyring.gpg"
    say "installed the repository keyring"
fi
if [ -n "$REPO_URL" ]; then
    install -d -m 0755 "$ROOTFS/etc/apt/sources.list.d"
    cat > "$ROOTFS/etc/apt/sources.list.d/zient.list" <<EOF
# Zient's own repository, enabled at build time by iso/build-iso-chassis.sh.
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

# --- the filesystem --------------------------------------------------------
SQ=$WORK/filesystem.squashfs
rm -f "$SQ"
# The mount points themselves stay in the image, empty. A root filesystem
# without /dev, /proc, /sys, /run and /tmp is not a root filesystem: the
# initramfs moves its own /dev, /proc and /sys into the new root before handing
# over, and with no directory to move them onto the handover fails and the
# medium dies with "Attempted to kill init! exitcode=0x00000100" after mounting
# everything perfectly. That is why the patterns below exclude the contents and
# not the directories.
say "compressing the live filesystem (this is the slow step)"
mksquashfs "$ROOTFS" "$SQ" \
    -comp zstd -Xcompression-level 12 -b 262144 \
    -processors "$(nproc)" \
    -noappend -no-progress -wildcards \
    -e 'proc/*' -e 'sys/*' -e 'dev/*' -e 'run/*' -e 'tmp/*' \
    -e 'var/cache/apt/*' -e 'var/lib/apt/lists/*' \
    >"$WORK/mksquashfs.log" 2>&1 || {
        tail -20 "$WORK/mksquashfs.log" >&2
        die "mksquashfs failed"
    }
size=$(stat -c %s "$SQ")
printf '%s' "$size" > "$WORK/filesystem.size"
say "filesystem.squashfs is $((size / 1024 / 1024)) MB"

# The menu and the name, ours, over Ubuntu's.
printf 'Zient %s %s %s\n' "$VERSION" "$(date -u +%Y%m%d)" "$(uname -m)" > "$WORK/info"

# --- the ISO ---------------------------------------------------------------
# -boot_image any replay copies the chassis's own El Torito setup, so the medium
# boots the way Ubuntu's does on BIOS and on UEFI without this script knowing
# how that works.
mkdir -p "$(dirname "$OUT")"
rm -f "$OUT"
say "writing $OUT"
xorriso -indev "$CHASSIS" -outdev "$OUT" \
    -boot_image any replay \
    -map "$SQ" /casper/filesystem.squashfs \
    -map "$WORK/filesystem.size" /casper/filesystem.size \
    -map "$ROOT/iso/grub-chassis.cfg" /boot/grub/grub.cfg \
    -map "$WORK/info" /.disk/info \
    -commit \
    >"$WORK/xorriso.log" 2>&1 || {
        tail -30 "$WORK/xorriso.log" >&2
        die "xorriso could not write the ISO"
    }

eltorito=$(xorriso -indev "$OUT" -report_el_torito plain 2>/dev/null || true)
printf '%s\n' "$eltorito" | grep -q 'El Torito boot img' || die "the ISO has no El Torito boot record"
printf '%s\n' "$eltorito" | grep -qi 'efi' && say "EFI boot image present" || die "the ISO has no EFI boot image"
printf '%s\n' "$eltorito" | grep -qi 'bios' && say "BIOS boot image present" || say "WARNING: no BIOS boot image"

iso_size=$(stat -c %s "$OUT")
say "ISO: $OUT"
say "size: $((iso_size / 1024 / 1024)) MB"
say "sha256: $(sha256sum "$OUT" | cut -d' ' -f1)"
say "next: iso/ci/install-proof.sh $OUT"
