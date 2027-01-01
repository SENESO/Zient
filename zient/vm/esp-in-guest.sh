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
# By serial, not by name. The medium boots from -kernel with the ISO on ide-cd,
# so the test disk is the only virtio-blk device in the guest and it enumerates
# as vda. Run 188 asked for /dev/vdb, found nothing, and its distinst call then
# failed for want of arguments - and the host read a byte-identical ESP as proof
# that the installer had left it alone. It had not run at all.
test_disk=""
for candidate in /dev/disk/by-id/virtio-zientesptest /dev/vda /dev/vdb; do
  [ -b "$candidate" ] || continue
  test_disk=$(readlink -f "$candidate")
  note "the test disk is $test_disk, found as $candidate"
  break
done
if [ -n "$test_disk" ]; then
  note "size: $(blockdev --getsize64 "$test_disk" 2>/dev/null || echo unreadable) bytes"
  if command -v sgdisk > /dev/null 2>&1; then
    sgdisk -p "$test_disk" 2>&1 | head -20 | sed 's/^/   /' | tee -a /mnt/esp.log
  else
    note "sgdisk is not on this medium, so the partition table is read by the host instead"
  fi
else
  note "no virtio test disk is visible in this guest; the block devices that are:"
  ls -l /dev/vd* /dev/sd* 2>&1 | head -10 | sed 's/^/   /' | tee -a /mnt/esp.log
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
# distinst's own usage line requires --hostname, --remove and --squashfs even
# with --test. Run 188 left them out, distinst answered "The following required
# arguments were not provided", and the partitioning stage was never reached.
# The arguments here are the ones its help names; whatever it says is the record.
squashfs=$(ls -1 /run/live/medium/*/filesystem.squashfs /cdrom/*/filesystem.squashfs 2>/dev/null | head -1)
[ -n "$squashfs" ] || squashfs=$(find / -maxdepth 4 -name 'filesystem.squashfs' 2>/dev/null | head -1)
if [ -n "$squashfs" ]; then
  note "the squashfs path given to distinst: $squashfs"
else
  squashfs=/dev/null
  note "no squashfs image was found from inside this guest, so --squashfs gets /dev/null: with --test the partitioning stage stops before any image is read, and if distinst disagrees its own words are below"
fi
note "the remove manifest given to distinst: /dev/null, which removes nothing"
if [ -z "$test_disk" ]; then
  note "DISTINST-RAN no: no test disk was visible, so the partitioning stage was not asked"
else
  set -- --test -b "$test_disk" -t "$test_disk:gpt" -u "$test_disk:1" \
         -n "$test_disk:8G:ext4:zient" --hostname zient --remove /dev/null --squashfs "$squashfs"
  note "distinst $*"
  timeout 900 distinst "$@" > /mnt/distinst.out 2>&1
  distinst_rc=$?
  tail -40 /mnt/distinst.out | sed 's/^/   | /' | tee -a /mnt/esp.log
  note "distinst returned $distinst_rc"
  if [ "$distinst_rc" -eq 0 ]; then
    note "DISTINST-RAN yes rc=0"
  else
    note "DISTINST-RAN no rc=$distinst_rc: the partitioning stage did not complete, so an unchanged ESP says nothing about what the installer would do"
  fi
fi

say "the ESP as it stands after the attempt, read from inside"
if [ -n "$test_disk" ] && command -v blkid > /dev/null 2>&1; then
  blkid "${test_disk}1" 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
fi
mkdir -p /mnt/espcheck
if [ -n "$test_disk" ] && mount -o ro "${test_disk}1" /mnt/espcheck 2>/dev/null; then
  find /mnt/espcheck -maxdepth 4 2>/dev/null | head -40 | sed 's/^/   /' | tee -a /mnt/esp.log
  sha256sum /mnt/espcheck/EFI/Microsoft/Boot/bootmgfw.efi 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
  sha256sum /mnt/espcheck/EFI/BOOT/zient-marker.txt 2>&1 | sed 's/^/   /' | tee -a /mnt/esp.log
  umount /mnt/espcheck || true
else
  note "the ESP could not be mounted after the attempt, which is itself the answer if it was reformatted with something other than vfat"
fi
echo "ESP-ALONGSIDE-END" >> /mnt/esp.log
