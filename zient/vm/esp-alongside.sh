#!/bin/bash
# What the installer does to an EFI system partition that already has another
# operating system's boot files on it.
#
#   sudo zient/vm/esp-alongside.sh <path to our ISO>
#
# Why: if the installer formats an existing ESP, a person installing Zient beside
# Windows loses Windows' boot files, and every other dual-boot statement we make
# is decoration. Nothing we own has ever observed the installer partitioning
# anything - every installed disk we have booted was laid down by script from the
# ISO's squashfs - so this asks the installer itself.
#
# The experiment: a test disk with a GPT, a 512M ESP carrying a fake
# \EFI\Microsoft\Boot\bootmgfw.efi and a marker file, and the rest unallocated.
# The medium is booted with that disk attached, and distinst's own --test runs
# the partitioning stage - reuse the existing ESP, create a root - and stops
# before unsquashing. The ESP's filesystem UUID, its listing and the sha256 of
# both files are recorded before and after, side by side.
#
# It does not drive the GUI. If the medium carries no distinst CLI, this says so
# and stops: that is a fact about the image, not a failure of the experiment.
set -uo pipefail

iso=${1:-}
[ -n "$iso" ] || { echo "usage: esp-alongside.sh <path to our ISO>"; exit 2; }
[ -f "$iso" ] || { echo "esp-alongside: no such ISO: $iso" >&2; exit 2; }
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
work=${WORK:-$PWD/work-esp}
share=$work/share
out=$work/status.txt
mkdir -p "$work" "$share"
: > "$out"

say() { echo "== $*"; echo "== $*" >> "$out"; }
note() { echo "   $*"; echo "   $*" >> "$out"; }
fail() { echo "esp-alongside: $*"; echo "esp-alongside: $*" >> "$out"; exit 1; }

say "the medium"
note "$(basename "$iso"), $(stat -c%s "$iso") bytes"
mkdir -p "$work/iso" "$work/root"
mount -o loop,ro "$iso" "$work/iso" || fail "the ISO did not mount"
squash=""
for candidate in "$work/iso/casper/filesystem.squashfs" "$work/iso/live/filesystem.squashfs"; do
  if [ -f "$candidate" ]; then squash=$candidate; break; fi
done
[ -n "$squash" ] || { umount "$work/iso" || true; fail "no filesystem.squashfs on the medium"; }
mount -o loop,ro "$squash" "$work/root" || { umount "$work/iso" || fail "the squashfs did not mount"; }
kernel=""; initrd=""
for folder in casper live; do
  [ -d "$work/iso/$folder" ] || continue
  for candidate in "$work/iso/$folder"/vmlinuz*; do [ -f "$candidate" ] && { kernel=$candidate; break; }; done
  for candidate in "$work/iso/$folder"/initrd*; do [ -f "$candidate" ] && { initrd=$candidate; break; }; done
done
[ -n "$kernel" ] && [ -n "$initrd" ] || { umount "$work/root" || true; umount "$work/iso" || true; fail "the medium carries no kernel or initrd to boot"; }
cp "$kernel" "$work/vmlinuz" && cp "$initrd" "$work/initrd" || fail "the kernel or initrd did not copy out of the mount"
kernel=$work/vmlinuz; initrd=$work/initrd
boot_cfg=""
while IFS= read -r candidate; do
  [ -n "$candidate" ] || continue
  if grep -q '^[[:space:]]*linux[[:space:]]' "$candidate" 2>/dev/null; then boot_cfg=$candidate; break; fi
done <<BOOTCFG
$(find "$work/iso" -type f \( -name grub.cfg -o -name loopback.cfg \) 2>/dev/null || true)
BOOTCFG
[ -n "$boot_cfg" ] || { umount "$work/root" || true; umount "$work/iso" || true; fail "the medium carries no boot config with a kernel line"; }
extra_masks=""
for unit in \
  "$work/root"/etc/systemd/system/zient-*.service "$work/root"/etc/systemd/system/zient-*.timer "$work/root"/etc/systemd/system/zient-*.path \
  "$work/root"/usr/lib/systemd/system/zient-*.service "$work/root"/usr/lib/systemd/system/zient-*.timer "$work/root"/usr/lib/systemd/system/zient-*.path; do
  [ -e "$unit" ] || continue
  extra_masks="$extra_masks systemd.mask=$(basename "$unit")"
done
extra_masks=$(printf '%s\n' $extra_masks | sort -u | tr '\n' ' ')
if ! append=$(EXTRA_MASKS="$extra_masks" sh "$here/live-cmdline.sh" "$boot_cfg"); then
  umount "$work/root" || true; umount "$work/iso" || true
  fail "the medium's command line could not be read from $boot_cfg"
fi
note "command line $append"
umount "$work/root" || true
umount "$work/iso" || true

say "the test disk, and what is on its ESP before anything runs"
raw=$work/esp-test.raw
disk=$work/esp-test.qcow2
rm -f "$raw" "$disk"
truncate -s 12G "$raw" || fail "the test disk image could not be made"
sgdisk --clear --new=1:2048:+512M --typecode=1:ef00 --change-name=1:EFI "$raw" >> "$out" 2>&1 \
  || fail "the test disk's partition table could not be written; sgdisk's own words are above"
loop=$(losetup -Pf --show "$raw") || fail "the test disk could not be attached as a loop device"
sleep 1
mkfs.vfat -F32 -n ZIENTTEST "$loop"p1 >> "$out" 2>&1 || { losetup -d "$loop"; fail "the ESP could not be formatted as vfat"; }
mkdir -p "$work/esp"
mount "$loop"p1 "$work/esp" || { losetup -d "$loop"; fail "the ESP could not be mounted"; }
mkdir -p "$work/esp/EFI/Microsoft/Boot" "$work/esp/EFI/BOOT"
printf 'this stands in for Windows Boot Manager\n' > "$work/esp/EFI/Microsoft/Boot/bootmgfw.efi"
printf 'the harness put this here before the installer ran\n' > "$work/esp/EFI/BOOT/zient-marker.txt"
sync
umount "$work/esp"
esp_uuid_before=$(blkid -s UUID -o value "$loop"p1 2>/dev/null || echo "no-uuid")
part_before=$(sha256sum "$loop"p1 | cut -d' ' -f1)
losetup -d "$loop"
qemu-img convert -O qcow2 "$raw" "$disk" || fail "the test disk could not be converted to qcow2"
{
  echo "## before: the ESP on the test disk"
  echo "   filesystem UUID: $esp_uuid_before"
  echo "   sha256 of the whole ESP partition: $part_before"
  echo "   files the harness put on it:"
  echo "      /EFI/Microsoft/Boot/bootmgfw.efi  ($(printf 'this stands in for Windows Boot Manager\n' | wc -c) bytes)"
  echo "      /EFI/BOOT/zient-marker.txt"
  sgdisk -p "$raw" 2>&1 | sed 's/^/   /'
} >> "$out" 2>&1
note "the ESP's UUID before the installer runs: $esp_uuid_before"

say "boot the medium with the test disk attached"
cp "$here/esp-in-guest.sh" "$share/esp-in-guest.sh"
chmod 755 "$share/esp-in-guest.sh"
: > "$share/esp.log"
boot="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 -vga std \
  -kernel $kernel -initrd $initrd \
  -append \"$append\" \
  -drive file=$iso,media=cdrom,if=none,id=cd0 -device ide-cd,drive=cd0,bus=ide.0 \
  -drive file=$disk,if=none,id=test0,format=qcow2 -device virtio-blk-pci,drive=test0,serial=zientesptest \
  -fsdev local,id=zient,path=$share,security_model=none \
  -device virtio-9p-pci,fsdev=zient,mount_tag=zient \
  -nic user,model=virtio-net-pci \
  -serial unix:$work/serial.sock,server=on,wait=off -pidfile $work/qemu.pid"
printf '%s\n' "$boot" | tr -s ' ' > "$work/qemu-line.txt"
sh -c "$boot" > "$work/qemu.log" 2>&1 &
sleep 3
[ -s "$work/qemu.pid" ] && kill -0 "$(cat "$work/qemu.pid")" 2>/dev/null \
  || { cat "$work/qemu.log" >> "$out" 2>&1; fail "qemu exited before the medium started"; }
note "qemu pid $(cat "$work/qemu.pid")"
rc=0
python3 "$here/console.py" --socket "$work/serial.sock" --log "$work/serial.log" \
  --share-tag zient --script esp-in-guest.sh --boot-timeout 1800 --run-timeout 1800 || rc=$?
kill "$(cat "$work/qemu.pid")" 2>/dev/null || true
sleep 3
note "the console driver returned $rc; its own log is serial.log"
if [ -s "$share/esp.log" ]; then
  echo "   -- what the guest said, in its own words" >> "$out"
  sed 's/^/   | /' "$share/esp.log" >> "$out"
fi

say "the ESP after the installer ran"
loop=$(losetup -Pf --show "$raw") || fail "the test disk could not be attached again"
sleep 1
esp_uuid_after=$(blkid -s UUID -o value "$loop"p1 2>/dev/null || echo "no-uuid")
part_after=$(sha256sum "$loop"p1 | cut -d' ' -f1)
{
  echo "## after: the ESP on the test disk"
  echo "   filesystem UUID: $esp_uuid_after"
  echo "   sha256 of the whole ESP partition: $part_after"
  echo "   the partition table now:"
  sgdisk -p "$raw" 2>&1 | sed 's/^/   /'
} >> "$out" 2>&1
mkdir -p "$work/esp-after"
if mount -o ro "$loop"p1 "$work/esp-after" 2>/dev/null; then
  {
    echo "   files on the ESP now:"
    find "$work/esp-after" -maxdepth 4 2>/dev/null | sed "s#^$work/esp-after##" | sed 's/^/   /' | head -60
    echo "   the two files the harness put there:"
    sha256sum "$work/esp-after/EFI/Microsoft/Boot/bootmgfw.efi" 2>&1 | sed "s#$work/esp-after##" | sed 's/^/   /'
    sha256sum "$work/esp-after/EFI/BOOT/zient-marker.txt" 2>&1 | sed "s#$work/esp-after##" | sed 's/^/   /'
  } >> "$out" 2>&1
  umount "$work/esp-after" || true
else
  echo "   the ESP could not be mounted as vfat after the attempt, which means it is no longer the filesystem it was" >> "$out"
fi
losetup -d "$loop" 2>/dev/null || true

say "before and after, side by side"
{
  echo "   ESP filesystem UUID   before: $esp_uuid_before"
  echo "   ESP filesystem UUID   after:  $esp_uuid_after"
  echo "   ESP partition sha256  before: $part_before"
  echo "   ESP partition sha256  after:  $part_after"
} >> "$out"
# Whether the installer's partitioning stage actually ran decides what an
# unchanged ESP means. Run 188 reported "the installer did not write to it" over
# an ESP that was identical because distinst had refused for want of arguments
# and the guest had never even found the disk. The guest writes this line; the
# verdict reads it before it says anything about the installer's behaviour.
ran=$(sed -n 's/^   DISTINST-RAN //p' "$share/esp.log" 2>/dev/null | tail -1)
ran_reason=${ran#no }
if [ "$esp_uuid_before" = "$esp_uuid_after" ] && [ "$part_before" = "$part_after" ]; then
  case "$ran" in
    yes*)
      note "the ESP is byte for byte what it was, and the installer's partitioning stage ran to completion: it did not write to it"
      exit 0 ;;
    *)
      note "the ESP is byte for byte what it was because the installer's partitioning stage did not run (${ran_reason:-the guest reported no run}); nothing is proved here about what the installer does to an existing ESP"
      exit 2 ;;
  esac
fi
if [ "$esp_uuid_before" != "$esp_uuid_after" ]; then
  note "the ESP's filesystem UUID changed: the partition was formatted, and anything on it was destroyed"
  exit 1
fi
note "the ESP's UUID is the same but its bytes changed: files were added or removed, and the listing above says which"
exit 0
