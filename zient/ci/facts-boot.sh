#!/bin/sh
# One boot of a copy of the installed disk, to read the facts the installed
# system can only answer while it is running. Usage: facts-boot.sh <work dir>
#
# Why a copy and a job of its own: the installed disk in this run is the disk the
# greeter, Secure Boot and desktop frames were taken from, and a unit written into
# it would make every one of those frames evidence about a system we modified.
# So this makes work/disk-facts.qcow2, puts two files on that copy that the
# shipped image does not carry, boots it once, and reads the answer back. The
# record says all of that in work/facts-unit.txt, and no frame is ever taken from
# this copy.
#
# What it is for: whether AppArmor loads on an installed Zient decides whether a
# green frame from the live guest is about the product or about the harness. The
# job has no console session inside the installed system to type four commands
# into, and a disk may keep no persistent journal, so the copy writes its own
# answer down at boot and powers itself off.
#
# It runs as root. It writes work/facts-unit.txt, work/installed-facts.txt and
# work/serial-facts.log, and changes nothing outside work/.
set -u

work=${1:-work}
here=$(cd "$(dirname "$0")" && pwd)
root_mnt=/mnt/instfacts
disk=$work/disk.qcow2
copy=$work/disk-facts.qcow2

: > "$work/facts-unit.txt"
: > "$work/installed-facts.txt"
say() { printf '%s\n' "$*" >> "$work/facts-unit.txt"; }

if [ ! -s "$disk" ]; then
  say "no installed disk was carried over, so nothing was booted and no facts were read"
  exit 0
fi

say "## this boot does not measure the disk the frames came from"
say "It runs on ${copy#*/}, a copy made here from the installed disk."
say "That copy carries two files the shipped image does not:"
say "  /usr/local/sbin/zient-vm-facts.sh"
say "  /etc/systemd/system/zient-vm-facts.service, enabled in multi-user.target.wants"
say "They write /var/log/zient-vm-facts.txt at boot, sync, and power the copy off."
say "They change nothing else. No greeter, Secure Boot, desktop or game frame is"
say "taken from this copy, and no other boot in this job reuses it."

cp "$disk" "$copy" || { say "the copy could not be made, so nothing was booted"; exit 0; }

attach() { modprobe nbd max_part=8 > /dev/null 2>&1 || true; qemu-nbd -c /dev/nbd0 "$1" >> "$work/facts-unit.txt" 2>&1 || true; sleep 3; }
detach() { qemu-nbd -d /dev/nbd0 >> "$work/facts-unit.txt" 2>&1 || true; }

mount_root() { # mount_root <part> <rw|ro>  -> 0 if a root filesystem is there
  mkdir -p "$root_mnt"
  mount -o "$2" "$1" "$root_mnt" 2>/dev/null || return 1
  # Pop installs btrfs with subvolumes on some layouts, so the root may be one
  # level down. If /etc is not at the top, ask for subvol=@.
  if [ ! -d "$root_mnt/etc" ] && [ -d "$root_mnt/@/etc" ]; then
    umount "$root_mnt" || true
    mount -o "$2,subvol=@" "$1" "$root_mnt" 2>/dev/null || true
  fi
  [ -d "$root_mnt/etc" ] && return 0
  umount "$root_mnt" || true
  return 1
}

attach "$copy"
facts_part=""
for part in /dev/nbd0p1 /dev/nbd0p2 /dev/nbd0p3 /dev/nbd0p4; do
  [ -e "$part" ] || continue
  if mount_root "$part" rw; then facts_part=$part; break; fi
done

if [ -z "$facts_part" ]; then
  say "the copy has no root filesystem this job could mount, so the facts unit was not put on it and nothing was measured"
  detach
  exit 0
fi
say "root filesystem on $facts_part, mounted read-write to put the two files on it"
# The Secure Boot question is a different one and it is asked here too, while the
# disk is attached: which EFI image the firmware refused. Run 176's Secure Boot
# boot shows the same device loading fine without Secure Boot and "Access Denied"
# with it, so the answer is on the EFI system partition - which is its own
# partition, so /boot/efi is empty inside the root mount and has to be mounted
# separately.
: > "$work/esp-facts.txt"
esp=""
for part in /dev/nbd0p1 /dev/nbd0p2 /dev/nbd0p3 /dev/nbd0p4; do
  [ -e "$part" ] || continue
  mkdir -p /mnt/esp
  if mount -o ro "$part" /mnt/esp 2>/dev/null; then
    if [ -d /mnt/esp/EFI ]; then esp=$part; break; fi
    umount /mnt/esp || true
  fi
done
if [ -n "$esp" ]; then
  {
    echo "## the EFI system partition on $esp"
    echo "## every EFI image on it"
    find /mnt/esp -maxdepth 3 -iname '*.efi' -printf '%p %s bytes\n' 2>/dev/null | sed 's#^/mnt/esp##'
    echo "## what each of them is, and who signed it, as far as its own bytes say"
    for f in $(find /mnt/esp -maxdepth 3 -iname '*.efi' 2>/dev/null); do
      echo "-- ${f#/mnt/esp}"
      file -b "$f" 2>/dev/null | sed 's/^/   /'
      sha256sum "$f" 2>/dev/null | sed 's/^/   /'
      # sbverify reads the signature table out of the PE file and names the
      # signers. That is the fact; the strings below it are a second witness.
      if command -v sbverify > /dev/null 2>&1; then
        sbverify --list "$f" 2>&1 | head -12 | sed 's/^/   /'
      else
        echo "   sbverify is not on this runner, so the signature table was not read"
      fi
      strings "$f" 2>/dev/null | grep -m4 -iE 'canonical|microsoft|shim|grub|systemd-boot' | sed 's/^/   /' \
        || echo "   no vendor or product string in its first bytes"
    done
    echo "## what the firmware would have looked for"
    ls -1 /mnt/esp/EFI 2>/dev/null | sed 's/^/   EFI\//'
    echo "## the removable-media fallback path, which is what a firmware with no"
    echo "## NVRAM entry of its own boots: EFI/BOOT/BOOTX64.EFI"
    ls -l /mnt/esp/EFI/BOOT 2>&1 | sed 's/^/   /'
  } >> "$work/esp-facts.txt" 2>&1
  umount /mnt/esp || true
else
  echo "no EFI system partition with an /EFI directory was found on this disk, so there is no boot path for the firmware to refuse" >> "$work/esp-facts.txt"
fi
mkdir -p "$root_mnt/usr/local/sbin" "$root_mnt/etc/systemd/system/multi-user.target.wants"
cp "$here/../vm/vm-facts.sh" "$root_mnt/usr/local/sbin/zient-vm-facts.sh"
cp "$here/../vm/zient-vm-facts.service" "$root_mnt/etc/systemd/system/zient-vm-facts.service"
ln -sf /etc/systemd/system/zient-vm-facts.service "$root_mnt/etc/systemd/system/multi-user.target.wants/zient-vm-facts.service"
ls -l "$root_mnt/usr/local/sbin/zient-vm-facts.sh" "$root_mnt/etc/systemd/system/zient-vm-facts.service" \
      "$root_mnt/etc/systemd/system/multi-user.target.wants/zient-vm-facts.service" >> "$work/facts-unit.txt" 2>&1 || true
umount "$root_mnt" || true
detach

code=$(ls /usr/share/OVMF/OVMF_CODE_4M.fd 2>/dev/null || ls /usr/share/OVMF/OVMF_CODE.fd)
cp "$(ls /usr/share/OVMF/OVMF_VARS_4M.fd 2>/dev/null || ls /usr/share/OVMF/OVMF_VARS.fd)" "$work/OVMF_VARS-facts.fd"
facts_cmd="qemu-system-x86_64 -machine q35 -accel tcg -cpu max -smp 2 -m 4096 \
  -display none -device qemu-xhci,id=xhci -device usb-tablet,bus=xhci.0 \
  -vga none -device virtio-gpu-pci \
  -drive if=pflash,format=raw,readonly=on,file=$code \
  -drive if=pflash,format=raw,file=$work/OVMF_VARS-facts.fd \
  -drive file=$copy,if=none,id=disk0,format=qcow2 -device virtio-blk-pci,drive=disk0 \
  -boot order=c -serial file:$work/serial-facts.log -pidfile $work/qemu-facts.pid"
printf '%s\n' "$facts_cmd" | tr -s ' ' > "$work/facts-line.txt"
sh -c "$facts_cmd" > "$work/qemu-facts.log" 2>&1 &
sleep 5
if [ ! -s "$work/qemu-facts.pid" ] || ! kill -0 "$(cat "$work/qemu-facts.pid")" 2>/dev/null; then
  say "qemu exited before the facts boot started, so nothing was measured:"
  cat "$work/qemu-facts.log" >> "$work/facts-unit.txt" 2>/dev/null || true
  exit 0
fi
say "booting the copy; it is expected to write its facts and power itself off"
# The unit syncs and powers off, so the file is on the disk when the machine
# stops. Wait for that, and stop waiting only after fifteen minutes.
for _ in $(seq 1 180); do
  kill -0 "$(cat "$work/qemu-facts.pid")" 2>/dev/null || break
  sleep 5
done
if kill -0 "$(cat "$work/qemu-facts.pid")" 2>/dev/null; then
  say "the copy was still running after fifteen minutes, so it was stopped: the facts may be incomplete and the serial log says where it got to"
  kill "$(cat "$work/qemu-facts.pid")" 2>/dev/null || true
fi
sleep 5
sync

attach "$copy"
facts_part=""
for part in /dev/nbd0p1 /dev/nbd0p2 /dev/nbd0p3 /dev/nbd0p4; do
  [ -e "$part" ] || continue
  if mount_root "$part" ro; then facts_part=$part; break; fi
done
if [ -z "$facts_part" ]; then
  say "the copy could not be mounted again afterwards, so the facts it wrote could not be read"
  detach
  exit 0
fi
sh "$here/installed-facts.sh" "$root_mnt" > "$work/installed-facts.txt" 2>&1 || true
umount "$root_mnt" || true
detach
say "the facts read back are in installed-facts.txt"
exit 0
