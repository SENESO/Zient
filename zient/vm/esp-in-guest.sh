#!/bin/bash
# Run inside the live medium, as root, with the harness's test disk attached.
#
# The question: what does the installer do to an EFI system partition that already
# has another operating system's boot files on it? If it formats it, a person
# installing Zient beside Windows loses Windows' boot files, and every other
# dual-boot statement we make is decoration.
#
# So this asks the installer itself, with its own partitioning stage and nothing
# else: distinst's --test runs the partitioning step and stops before the
# filesystem is extracted. Whatever it prints is the answer's own words, and the
# host compares the ESP before and after.
set -uo pipefail
say() { echo "== $*"; echo "== $*" >> /mnt/esp.log; }
note() { echo "   $*"; echo "   $*" >> /mnt/esp.log; }

say "what this medium carries for installing"
for binary in distinst pop-installer installer; do
  if command -v "$binary" > /dev/null 2>&1; then
    note "$binary: $(command -v "$binary") ($(stat -c%s "$(command -v "$binary")") bytes)"
  else
    note "$binary: not on PATH"
  fi
done
ls -l /usr/bin/distinst /usr/sbin/distinst /usr/lib/pop-installer /usr/lib/installer 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
for pkg in pop-installer distinst installer; do
  line=$(dpkg-query -W -f='${Package} ${Version}\n' "$pkg" 2>/dev/null || true)
  [ -n "$line" ] && note "package: $line"
done

say "the test disk the harness attached"
ls -l /dev/vdb /dev/vdb1 /dev/vdb2 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
if command -v sgdisk > /dev/null 2>&1; then
  sgdisk -p /dev/vdb 2>&1 | head -20 | sed 's/^/   /' | tee -a /mnt/esp.log
else
  note "sgdisk is not on this medium, so the partition table is read by the host instead"
fi

if ! command -v distinst > /dev/null 2>&1; then
  say "there is no distinst CLI on this medium, so the partitioning stage cannot be run from here"
  note "the installer on this image is the GUI, and its partitioning can only be exercised by driving it"
  echo "ESP-ALONGSIDE-END" >> /mnt/esp.log
  exit 0
fi

say "what the installer's own command line offers"
timeout 60 distinst --version 2>&1 | head -3 | sed 's/^/   /' | tee -a /mnt/esp.log
timeout 60 distinst --help 2>&1 | head -80 | sed 's/^/   /' | tee -a /mnt/esp.log

say "the alongside attempt, partitioning stage only"
# Reuse the existing ESP, add a root, and stop before unsquashing. The flags are
# the ones the installer's own help names; if this is wrong, its error is the
# record and the next attempt starts from what it said.
{
  echo "   distinst --test -b /dev/vdb -t /dev/vdb:gpt -u /dev/vdb:1 -n /dev/vdb:8G:ext4:zient"
  timeout 900 distinst --test -b /dev/vdb -t /dev/vdb:gpt -u /dev/vdb:1 -n /dev/vdb:8G:ext4:zient 2>&1 | tail -40
  echo "   distinst returned $?"
} | tee -a /mnt/esp.log

say "the ESP as it stands after the attempt, read from inside"
if command -v blkid > /dev/null 2>&1; then
  blkid /dev/vdb1 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
fi
mkdir -p /mnt/espcheck
if mount -o ro /dev/vdb1 /mnt/espcheck 2>/dev/null; then
  find /mnt/espcheck -maxdepth 4 2>/dev/null | head -40 | sed 's/^/   /' | tee -a /mnt/esp.log
  sha256sum /mnt/espcheck/EFI/Microsoft/Boot/bootmgfw.efi 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
  sha256sum /mnt/espcheck/EFI/BOOT/zient-marker.txt 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
  umount /mnt/espcheck || true
else
  note "the ESP could not be mounted after the attempt, which is itself the answer if it was reformatted with something other than vfat"
fi
echo "ESP-ALONGSIDE-END" >> /mnt/esp.log
