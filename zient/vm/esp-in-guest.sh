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
# with --test, and its argument formats are not what they look like. From its
# source, cli/src/configure/reuse.rs wants block:part:fs[:mount=...] with three
# to five fields, and configure/new.rs wants block:kind:start:end:fs[:mount=...]
# with five to seven. Run 190 passed "-u /dev/vda:1" and "-n /dev/vda:8G:...",
# and distinst answered "invalid number of arguments supplied to --use" after it
# had already configured the table and the removed partitions.
#
# No --new-table this time. A new table is the erase-everything path; the
# question is the alongside one, which reuses the existing ESP and puts a root in
# the free space beside it.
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
  # The free space starts where the ESP ends. Read from sysfs rather than
  # assumed: the test disk's ESP is partition 1, and its start and size in
  # 512-byte sectors are the only two numbers the new partition needs.
  base=$(basename "$test_disk")
  esp_start=$(cat "/sys/class/block/${base}1/start" 2>/dev/null || echo "")
  esp_size=$(cat "/sys/class/block/${base}1/size" 2>/dev/null || echo "")
  case $esp_start$esp_size in
    ''|*[!0-9]*) new_start=1050624; new_end=17827839
                 note "the partition's own sectors could not be read from sysfs, so the new partition gets sectors 1050624 to 17827839, which is 8 GiB starting where a 512 MiB ESP ends" ;;
    *) new_start=$((esp_start + esp_size))
       new_end=$((new_start + 16777216 - 1))
       note "the ESP is partition 1 at sector $esp_start for $esp_size sectors, so the new root goes at sectors $new_start to $new_end" ;;
  esac
  # distinst compares the disk's udev serial when it configures with the one it
  # reads when it writes, and run 200 and run 204 both failed with "an I/O error
  # occurred: serial model does not match" after the disk was given
  # serial=zientesptest on the qemu line. Which serial udev actually reports here
  # has never been written down, so it is now, before the attempt and after it.
  serial_now() {
    if command -v udevadm > /dev/null 2>&1; then
      udevadm info --query=all --name="$1" 2>&1 | grep -E '^E: (ID_SERIAL|ID_MODEL)=' | tr '\n' ' '
    else
      echo "no udevadm on this medium"
    fi
  }
  note "the serial and model udev reports for $test_disk before the attempt: $(serial_now "$test_disk")"
  set -- --test -b "$test_disk" \
         -u "$test_disk:1:reuse:mount=/boot/efi" \
         -n "$test_disk:primary:$new_start:$new_end:ext4:mount=/" \
         --hostname zient --remove /dev/null --squashfs "$squashfs"
  note "distinst $*"
  timeout 900 distinst "$@" > /mnt/distinst.out 2>&1
  distinst_rc=$?
  tail -40 /mnt/distinst.out | sed 's/^/   | /' | tee -a /mnt/esp.log
  note "distinst returned $distinst_rc"
  note "the serial and model udev reports for $test_disk after the attempt: $(serial_now "$test_disk")"
  note "what the kernel calls the disk: $(cat "/sys/class/block/$base/device/serial" 2>/dev/null || echo 'no serial attribute in sysfs') $(cat "/sys/class/block/$base/device/model" 2>/dev/null || echo 'no model attribute in sysfs')"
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
