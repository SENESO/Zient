#!/bin/sh
# What kernel a disk carries and what its boot loader will boot.
#
#   zient/ci/kernel-facts.sh /mnt/installed
#
# Reads a mounted root, not a package list: the module trees, the dpkg entries for
# the kernels we care about, and every systemd-boot entry with its linux line. A
# package list says what apt was asked for; this says what is on the disk.
#
# zient/ci/check-the-checks.sh feeds it a disk that carries Pop's kernel and one
# that carries Canonical's, and asserts it says so in each case.
root=${1:?usage: kernel-facts.sh <mounted root>}
echo "-- the kernels on this disk --"
ls -1 "$root/boot" 2>/dev/null | sed 's/^/   \/boot: /'
ls -1 "$root/usr/lib/modules" 2>/dev/null | sed 's/^/   modules: /'
# A dpkg stanza is Package, Status, Priority, Section, ... Version: - never
# adjacent, so this reads to the end of the stanza instead of counting lines.
awk '
  /^Package: / { pkg = $2; next }
  /^Version: / {
    if (pkg == "linux-system76" || pkg == "zient-kernel-hwe" ||
        pkg == "linux-generic-hwe-26.04" || pkg ~ /^linux-image-[0-9]/)
      printf "   package: %s %s\n", pkg, $2
    next
  }
  /^$/ { pkg = "" }
' "$root/var/lib/dpkg/status" 2>/dev/null
for entry in "$root"/boot/efi/loader/entries/*.conf; do
  [ -e "$entry" ] || continue
  echo "   loader entry $(basename "$entry"): $(grep -E '^(title|linux|options)' "$entry" 2>/dev/null | tr '\n' ' ')"
done
# DKMS, as the disk recorded it. Pop's kernel modules (system76-io, -acpi, -dkms)
# are built against whatever kernel the chroot ended up with, and "the build
# finished" says nothing about whether they built. Run 163 could not answer this
# from its record at all, so the answer is read off the disk from now on: what
# dkms says it has, and which .ko files are in the module tree under updates/dkms.
echo "-- dkms, as the disk recorded it --"
for d in "$root"/var/lib/dkms/*/*; do
  [ -d "$d" ] || continue
  echo "   dkms: ${d#"$root"/var/lib/dkms/}"
done
for m in "$root"/lib/modules/*; do
  [ -d "$m" ] || continue
  echo "   modules $(basename "$m")"
  find "$m/updates/dkms" -name '*.ko*' -type f -printf '      %f\n' 2>/dev/null
done
